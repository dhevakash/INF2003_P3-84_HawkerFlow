import pytest
from sqlalchemy import select

from app.demo_data import CUSTOMER_NAMES, demo_customer_email
from app.models import Customer, User
from scripts.reconcile_demo_customer_emails import reconcile


def test_email_reconciliation_changes_linked_identity_only_and_is_idempotent(database):
    with database.begin() as session:
        customer = session.get(Customer, 1)
        customer.name = CUSTOMER_NAMES[0]
        customer.email = 'customer1@hawkerflow.local'
        account = session.scalar(select(User).where(User.customer_id == 1))
        account.email = customer.email
        session.get(Customer, 2).name = CUSTOMER_NAMES[1]
        session.get(Customer, 2).email = demo_customer_email(CUSTOMER_NAMES[1])
        session.scalar(select(User).where(User.customer_id == 2)).email = demo_customer_email(CUSTOMER_NAMES[1])
    with database() as session:
        account = session.scalar(select(User).where(User.customer_id == 1))
        before = (account.id, account.password_hash, account.active, account.role,
                  account.customer_id, account.session_version, session.get(Customer, 1).points)
    with database() as session:
        assert reconcile(session)['eligible_count'] == 1
    with database() as session:
        assert session.get(Customer, 1).email == 'customer1@hawkerflow.local'
    with database() as session:
        assert reconcile(session, apply=True)['eligible_count'] == 1
    with database() as session:
        customer = session.get(Customer, 1)
        account = session.scalar(select(User).where(User.customer_id == 1))
        assert customer.email == account.email == demo_customer_email(CUSTOMER_NAMES[0])
        assert (account.id, account.password_hash, account.active, account.role,
                account.customer_id, account.session_version, customer.points) == before[:5] + (before[5] + 1, before[6])
    with database() as session:
        assert reconcile(session, apply=True)['eligible_count'] == 0


def test_email_reconciliation_rejects_collisions_and_customised_rows(database):
    with database.begin() as session:
        customer = session.get(Customer, 1)
        customer.name = CUSTOMER_NAMES[0]
        customer.email = 'customer1@hawkerflow.local'
        session.scalar(select(User).where(User.customer_id == 1)).email = customer.email
        session.get(User, 1).email = demo_customer_email(CUSTOMER_NAMES[0])
        session.get(Customer, 2).name = CUSTOMER_NAMES[1]
        session.get(Customer, 2).email = demo_customer_email(CUSTOMER_NAMES[1])
        session.scalar(select(User).where(User.customer_id == 2)).email = demo_customer_email(CUSTOMER_NAMES[1])
    with database() as session:
        with pytest.raises(RuntimeError, match='already in use'):
            reconcile(session, apply=True)
    with database() as session:
        assert session.get(Customer, 1).email == 'customer1@hawkerflow.local'
    with database.begin() as session:
        session.get(User, 1).email = 'staff@example.test'
        session.get(Customer, 2).email = 'other@example.test'
    with database() as session:
        with pytest.raises(RuntimeError, match='recognised seed'):
            reconcile(session, apply=True)


def test_all_seed_names_have_unique_readable_emails():
    emails = [demo_customer_email(name) for name in CUSTOMER_NAMES]
    assert len(emails) == len(set(emails)) == 50
    assert all(email.endswith('@hawkerflow.local') and ' ' not in email for email in emails)
