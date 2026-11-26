"""Preview or apply name-only upgrades for recognised fictional seed customers.

Default is read-only. --apply must be explicitly requested after reviewing a backup.
"""
import argparse
from sqlalchemy import select
from app.database import SessionLocal
from app.demo_data import CUSTOMER_NAMES
from app.models import Customer


def reconcile(session, apply=False):
    changed = []
    skipped = 0
    with session.begin():
        for customer_id, desired in enumerate(CUSTOMER_NAMES, 1):
            row = session.scalar(select(Customer).where(Customer.id == customer_id)
                                 .with_for_update() if apply else
                                 select(Customer).where(Customer.id == customer_id))
            if row and row.name == f'Customer {customer_id}' and row.email == f'customer{customer_id}@hawkerflow.local':
                changed.append(customer_id)
                if apply:
                    row.name = desired
            elif row and row.name != desired:
                skipped += 1
    return {'eligible_count': len(changed), 'skipped_non_seed_count': skipped,
            'applied': apply, 'eligible_ids': changed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Update recognised seed names only')
    args = parser.parse_args()
    with SessionLocal() as session:
        result = reconcile(session, apply=args.apply)
    print(result)


if __name__ == '__main__':
    main()
