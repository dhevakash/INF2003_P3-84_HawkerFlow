"""Real InnoDB checks using uniquely owned temporary records, cleaned after each test.

Opt-in only. Existing application rows, schema and MongoDB are never changed.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import os
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import sessionmaker

from app.database import make_engine
from app.models import (Branch, BranchStock, Customer, Ingredient, LoyaltyTransaction,
                        MenuItem, Order, OrderLine, RecipeComponent, StockMovement, StockReceipt, User)
from app.schemas import CheckoutInput, RestockInput
from app.services.checkout import checkout
from app.services.forecast import SINGAPORE, stock_forecast
from app.services.inventory import restock

pytestmark = pytest.mark.integration


@pytest.fixture
def stock_check():
    if os.getenv('RUN_STOCK_PLANNING_INTEGRATION') != '1':
        pytest.skip('Explicitly enable temporary-record stock checks; see docs/STOCK_MANAGEMENT.md.')
    engine = make_engine(os.environ['STOCK_CHECK_DATABASE_URL'])
    assert engine.dialect.name in {'mysql', 'mariadb'}
    assert engine.url.database == os.environ['STOCK_CHECK_DATABASE'], 'Select the exact intended SQL database.'
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    label = 'stock-check-'+uuid4().hex
    with factory.begin() as session:
        branch = Branch(name=label, address='Temporary automated stock check')
        ingredient = Ingredient(name=label, unit='g')
        item = MenuItem(name=label, price=Decimal('5.00'))
        customer = Customer(name=label, email=label+'@example.test', points=0)
        actor = User(email=label+'-staff@example.test', role='staff', password_hash='not-a-login-account')
        session.add_all([branch, ingredient, item, customer, actor]); session.flush()
        ids = {'branch': branch.id, 'ingredient': ingredient.id, 'item': item.id,
               'customer': customer.id, 'actor': actor.id, 'label': label}
        session.add_all([BranchStock(branch_id=branch.id, ingredient_id=ingredient.id, quantity=Decimal('10.000')),
            RecipeComponent(menu_item_id=item.id, ingredient_id=ingredient.id, quantity=Decimal('2.000'))])
    try:
        yield factory, ids
    finally:
        with factory.begin() as session:
            # Confirm ownership before removing only this run's fixture records.
            assert session.get(Branch, ids['branch']).name == label
            assert session.get(Ingredient, ids['ingredient']).name == label
            assert session.get(MenuItem, ids['item']).name == label
            assert session.get(Customer, ids['customer']).email == label+'@example.test'
            assert session.get(User, ids['actor']).email == label+'-staff@example.test'
            orders = list(session.scalars(select(Order).where(Order.branch_id == ids['branch'])))
            assert all(order.request_key.startswith(label) for order in orders)
            session.execute(delete(StockMovement).where(StockMovement.branch_id == ids['branch']))
            session.execute(delete(StockReceipt).where(StockReceipt.branch_id == ids['branch']))
            session.execute(delete(LoyaltyTransaction).where(LoyaltyTransaction.customer_id == ids['customer']))
            session.execute(delete(OrderLine).where(OrderLine.order_id.in_([order.id for order in orders])))
            session.execute(delete(Order).where(Order.branch_id == ids['branch']))
            session.execute(delete(RecipeComponent).where(RecipeComponent.menu_item_id == ids['item']))
            session.execute(delete(BranchStock).where(BranchStock.branch_id == ids['branch']))
            for model, key in [(MenuItem, 'item'), (Ingredient, 'ingredient'), (Customer, 'customer'), (User, 'actor'), (Branch, 'branch')]:
                session.execute(delete(model).where(model.id == ids[key]))
        engine.dispose()


def receipt(ids, suffix='delivery'):
    return RestockInput(request_key=ids['label']+suffix, branch_id=ids['branch'], ingredient_id=ids['ingredient'],
                        quantity='3.000', reference=ids['label'])


def cart(ids, suffix):
    return CheckoutInput(request_key=ids['label']+suffix, branch_id=ids['branch'], customer_id=ids['customer'],
                         lines=[{'menu_item_id': ids['item'], 'quantity': 1}])


def test_concurrent_identical_delivery_counts_once(stock_check):
    factory, ids = stock_check
    barrier = Barrier(2)
    def attempt(_):
        with factory() as session:
            barrier.wait(timeout=10)
            return restock(session, receipt(ids), ids['actor'])
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, range(2)))
    assert results[0] == results[1]
    with factory() as session:
        assert session.get(BranchStock, (ids['branch'], ids['ingredient'])).quantity == Decimal('13.000')
        assert session.scalar(select(func.count()).select_from(StockReceipt).where(StockReceipt.branch_id == ids['branch'])) == 1
        assert session.scalar(select(func.count()).select_from(StockMovement).where(StockMovement.branch_id == ids['branch'])) == 1


def test_delivery_and_sale_preserve_both_movements(stock_check):
    factory, ids = stock_check
    barrier = Barrier(2)
    def attempt(number):
        with factory() as session:
            barrier.wait(timeout=10)
            return restock(session, receipt(ids), ids['actor']) if number == 0 else checkout(session, cart(ids, 'sale'), ids['actor'])
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(attempt, range(2)))
    with factory() as session:
        assert session.get(BranchStock, (ids['branch'], ids['ingredient'])).quantity == Decimal('11.000')
        movement = session.scalar(select(func.sum(StockMovement.delta)).where(StockMovement.branch_id == ids['branch']))
        assert Decimal('10.000')+movement == Decimal('11.000')


def test_mariadb_forecast_uses_recorded_usage_and_completed_days(stock_check):
    factory, ids = stock_check
    today = datetime.now(SINGAPORE).date()
    for index in range(2):
        timestamp = datetime.combine(today-timedelta(days=index+1), datetime.min.time()).replace(hour=4)
        with factory() as session:
            checkout(session, cart(ids, 'sale'+str(index)), ids['actor'], created_at=timestamp)
    with factory() as session:
        restock(session, receipt(ids), ids['actor'])
    with factory.begin() as session:
        session.get(BranchStock, (ids['branch'], ids['ingredient'])).reorder_level = Decimal('12')
    with factory() as session:
        result = stock_forecast(session, branch_id=ids['branch'], lookback_days=7, cover_days=7)
    row = result['items'][0]
    assert (row['used'], row['average_daily_usage'], row['quantity'], row['suggested_restock']) == (
        '4.000', '0.571429', '9.000', '3.000')
