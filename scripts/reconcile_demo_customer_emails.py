"""Preview or atomically update recognised fictional customer login emails."""
import argparse
import json

from sqlalchemy import func, select

from app.database import SessionLocal
from app.demo_data import CUSTOMER_NAMES, demo_customer_email
from app.models import Customer, User


def reconcile(session, apply=False):
    desired_emails = [demo_customer_email(name) for name in CUSTOMER_NAMES]
    if len(set(desired_emails)) != len(desired_emails):
        raise RuntimeError('Fictional names produce duplicate email identities.')
    with session.begin():
        customers = {row.id: row for row in session.scalars(
            select(Customer).where(Customer.id.in_(range(1, len(CUSTOMER_NAMES) + 1)))
            .order_by(Customer.id).with_for_update() if apply else
            select(Customer).where(Customer.id.in_(range(1, len(CUSTOMER_NAMES) + 1)))
            .order_by(Customer.id))}
        accounts = {row.customer_id: row for row in session.scalars(
            select(User).where(User.customer_id.in_(range(1, len(CUSTOMER_NAMES) + 1)))
            .order_by(User.customer_id).with_for_update() if apply else
            select(User).where(User.customer_id.in_(range(1, len(CUSTOMER_NAMES) + 1)))
            .order_by(User.customer_id))}
        eligible = []
        already_current = []
        skipped = []
        for customer_id, name in enumerate(CUSTOMER_NAMES, 1):
            customer = customers.get(customer_id)
            account = accounts.get(customer_id)
            desired = desired_emails[customer_id - 1]
            legacy = f'customer{customer_id}@hawkerflow.local'
            if customer is None and account is None:
                continue
            if not customer or not account or customer.name != name or account.role != 'customer':
                skipped.append(customer_id)
            elif customer.email == account.email == legacy:
                eligible.append(customer_id)
            elif customer.email == account.email == desired:
                already_current.append(customer_id)
            else:
                skipped.append(customer_id)
        # A mixed or customised seed is never partially rewritten.
        if apply and skipped:
            raise RuntimeError('Customer records differ from the recognised seed; no changes applied.')
        if eligible:
            collision = session.scalar(select(Customer.id).where(
                func.lower(Customer.email).in_(desired_emails),
                Customer.id.not_in(eligible + already_current)).limit(1))
            owned_account_ids = [accounts[customer_id].id for customer_id in eligible + already_current]
            collision_user = session.scalar(select(User.id).where(
                func.lower(User.email).in_(desired_emails),
                User.id.not_in(owned_account_ids)).limit(1))
            if collision or collision_user:
                raise RuntimeError('A proposed email identity is already in use; no changes applied.')
        if apply:
            for customer_id in eligible:
                desired = desired_emails[customer_id - 1]
                customers[customer_id].email = desired
                accounts[customer_id].email = desired
                # Match account_management.edit_details: a changed login revokes old sessions.
                accounts[customer_id].session_version += 1
    return {'eligible_count': len(eligible), 'already_current_count': len(already_current),
            'skipped_count': len(skipped), 'eligible_ids': eligible, 'applied': apply}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    with SessionLocal() as session:
        result = reconcile(session, apply=args.apply)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
