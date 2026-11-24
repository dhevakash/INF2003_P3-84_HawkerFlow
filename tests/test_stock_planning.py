from datetime import date, datetime
from decimal import Decimal
import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError

from app.models import BranchStock, StockMovement, StockReceipt
from app.schemas import RestockInput
from app.services.checkout import BusinessError, checkout
from app.services.forecast import stock_forecast
from app.services.inventory import restock
from tests.test_backend_roles import headers


def delivery(**changes):
    return RestockInput(**{'request_key': 'delivery-request-0001', 'branch_id': 1,
        'ingredient_id': 1, 'quantity': '3.000', 'reference': 'Supplier note 42', **changes})


def test_delivery_retry_does_not_add_stock_twice_even_after_a_sale(database, cart):
    with database() as session:
        first = restock(session, delivery(), 1)
    with database() as session:
        checkout(session, cart, 1)
    with database() as session:
        assert restock(session, delivery(quantity='3'), 1) == first
        assert session.get(BranchStock, (1, 1)).quantity == Decimal('11.000')
        assert session.scalar(select(func.count()).select_from(StockReceipt)) == 1
        assert session.scalar(select(func.count()).select_from(StockMovement)) == 2


@pytest.mark.parametrize('changes,actor', [({'quantity': '4'}, 1), ({'reference': 'Different'}, 1), ({}, 5)])
def test_delivery_key_cannot_be_reused_for_other_details_or_actor(database, changes, actor):
    with database() as session:
        restock(session, delivery(), 1)
    with database() as session, pytest.raises(BusinessError):
        restock(session, delivery(**changes), actor)
    with database() as session:
        assert session.get(BranchStock, (1, 1)).quantity == Decimal('13.000')


def test_genuine_identical_deliveries_have_distinct_keys_and_both_count(database):
    for key in ('real-delivery-01', 'real-delivery-02'):
        with database() as session:
            restock(session, delivery(request_key=key), 1)
    with database() as session:
        assert session.get(BranchStock, (1, 1)).quantity == Decimal('16.000')
        assert session.scalar(select(func.count()).select_from(StockReceipt)) == 2


def test_delivery_failure_rolls_back_receipt_stock_and_movement(database):
    def fail(connection, cursor, statement, parameters, context, many):
        if statement.startswith('INSERT INTO stock_movements'):
            raise RuntimeError('Simulated write failure')
    engine = database.kw['bind']
    event.listen(engine, 'before_cursor_execute', fail)
    try:
        with database() as session, pytest.raises(RuntimeError):
            restock(session, delivery(), 1)
    finally:
        event.remove(engine, 'before_cursor_execute', fail)
    with database() as session:
        assert session.get(BranchStock, (1, 1)).quantity == Decimal('10.000')
        assert session.scalar(select(func.count()).select_from(StockReceipt)) == 0
        assert session.scalar(select(func.count()).select_from(StockMovement)) == 0


def test_restock_capacity_limit_is_a_business_error_without_partial_receipt(database):
    with database() as session, pytest.raises(BusinessError):
        restock(session, delivery(quantity='99999999999.999'), 1)
    with database() as session:
        assert session.get(BranchStock, (1, 1)).quantity == Decimal('10.000')
        assert session.scalar(select(func.count()).select_from(StockReceipt)) == 0


def test_staff_threshold_marks_low_stock_without_changing_stock_or_history(client, database):
    auth = headers(client, 'staff@example.test')
    body = {'reorder_level': '12.000', 'expected_reorder_level': '0.000'}
    assert client.put('/api/stock/1/1/reorder-level', headers=auth, json=body).status_code == 200
    row = client.get('/api/stock', headers=auth).json()[0]
    assert (row['quantity'], row['reorder_level'], row['is_low'], row['shortfall']) == ('10.000', '12.000', True, '2.000')
    assert client.put('/api/stock/1/1/reorder-level', headers=auth, json=body).status_code == 409
    with database() as session:
        assert session.scalar(select(func.count()).select_from(StockMovement)) == 0
    assert client.get('/api/stock/movements', headers=auth).json() == []


@pytest.mark.parametrize('email,status', [(None, 401), ('buyer@example.test', 403)])
def test_customer_cannot_access_stock_planning(client, email, status):
    auth = headers(client, email) if email else {}
    assert client.get('/api/analytics/stock-forecast', headers=auth).status_code == status
    assert client.put('/api/stock/1/1/reorder-level', headers=auth,
        json={'reorder_level': '12.000', 'expected_reorder_level': '0.000'}).status_code == status


@pytest.mark.parametrize('value', ['-1', '1e3', '1.0001', 'NaN', '100000000000.000'])
def test_invalid_thresholds_rejected(client, value):
    assert client.put('/api/stock/1/1/reorder-level', headers=headers(client, 'staff@example.test'),
        json={'reorder_level': value, 'expected_reorder_level': '0.000'}).status_code == 422


def test_database_rejects_negative_reorder_level(database):
    with pytest.raises(IntegrityError), database.begin() as session:
        session.get(BranchStock, (1, 1)).reorder_level = Decimal('-1')


def test_forecast_counts_all_days_and_excludes_receipts_corrections_today_and_future(database, cart):
    # Singapore completed 7-day window for Nov 18: Nov 10 16:00 UTC to Nov 17 16:00 UTC.
    dates = [datetime(2026, 11, 10, 15, 59), datetime(2026, 11, 10, 16),
             datetime(2026, 11, 17, 15, 59), datetime(2026, 11, 17, 16), datetime(2026, 11, 20)]
    with database.begin() as session:
        session.get(BranchStock, (1, 1)).quantity = Decimal('100')
    for index, timestamp in enumerate(dates):
        with database() as session:
            checkout(session, cart.model_copy(update={'request_key': 'dated-sale-'+str(index)}), 1, created_at=timestamp)
    with database() as session:
        restock(session, delivery(quantity='200'), 1)
    with database.begin() as session:
        session.get(BranchStock, (1, 1)).quantity = Decimal('1')
        session.get(BranchStock, (1, 1)).reorder_level = Decimal('2')
    with database() as session:
        result = stock_forecast(session, today=date(2026, 11, 18), lookback_days=7, cover_days=7)
    row = result['items'][0]
    assert row['used'] == '4.000' and row['orders_using_ingredient'] == 2
    assert row['average_daily_usage'] == '0.571429'
    assert row['estimated_days_remaining'] == '1.8'
    assert row['suggested_restock'] == '3.000'
    assert (result['usage_start'], result['usage_end']) == ('2026-11-11', '2026-11-17')


def test_forecast_no_usage_uses_threshold_only_without_inventing_days(database):
    with database.begin() as session:
        session.get(BranchStock, (1, 1)).reorder_level = Decimal('12.125')
    with database() as session:
        row = stock_forecast(session, today=date(2026, 11, 18))['items'][0]
    assert row['estimated_days_remaining'] is None
    assert row['average_daily_usage'] == '0.000000' and row['suggested_restock'] == '2.125'


def test_forecast_filters_and_invalid_parameters(client):
    auth = headers(client, 'staff@example.test')
    response = client.get('/api/analytics/stock-forecast?branch_id=1&lookback_days=7&cover_days=3', headers=auth)
    assert response.status_code == 200 and len(response.json()['items']) == 1
    assert client.get('/api/analytics/stock-forecast?branch_id=999', headers=auth).status_code == 404
    for query in ['lookback_days=0', 'lookback_days=91', 'cover_days=0', 'cover_days=31', 'branch_id=0']:
        assert client.get('/api/analytics/stock-forecast?'+query, headers=auth).status_code == 422


def test_stock_planning_migration_refuses_wrong_targets():
    from app.database import make_engine
    path = Path(__file__).resolve().parents[1]/'database/migrations/006_stock_planning.py'
    spec = importlib.util.spec_from_file_location('stock_planning_migration', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    engine = make_engine('sqlite://')
    with pytest.raises(ValueError):
        module.upgrade(engine, 'hawkerflow')
