from sqlalchemy import select

from app.demo_data import CUSTOMER_NAMES
from app.models import Customer, User
from scripts.reconcile_demo_customer_names import reconcile


def test_name_reconciliation_is_dry_run_by_default_and_idempotent(database):
    with database.begin() as session:
        session.get(Customer, 1).name = 'Customer 1'
        session.get(Customer, 1).email = 'customer1@hawkerflow.local'
        session.get(Customer, 2).name = 'Customer 2'  # Non-seed email: must be preserved.
        session.get(Customer, 2).points = 37
    with database() as session:
        before_user = [(u.id, u.email, u.customer_id, u.session_version)
                       for u in session.scalars(select(User).order_by(User.id))]
    with database() as session:
        assert reconcile(session) == {'eligible_count': 1, 'skipped_non_seed_count': 1,
                                      'applied': False, 'eligible_ids': [1]}
    with database() as session:
        assert session.get(Customer, 1).name == 'Customer 1'
    with database() as session:
        assert reconcile(session, apply=True)['eligible_count'] == 1
    with database() as session:
        assert session.get(Customer, 1).name == CUSTOMER_NAMES[0]
        assert session.get(Customer, 1).email == 'customer1@hawkerflow.local'
        assert session.get(Customer, 2).name == 'Customer 2'
        assert session.get(Customer, 2).points == 37
    with database() as session:
        assert reconcile(session, apply=True)['eligible_count'] == 0
    with database() as session:
        assert [(u.id, u.email, u.customer_id, u.session_version)
                for u in session.scalars(select(User).order_by(User.id))] == before_user
