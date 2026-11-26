"""A fixture refresh must not rewrite purchases or a teammate's custom edits."""
from decimal import Decimal
import random
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.demo_data import (BRANCH_NAMES, CUSTOMER_NAMES, MENU, refresh_demo_sql,
                           refresh_demo_reviews)
from app.models import (Branch, Customer, Ingredient, MenuItem, RecipeComponent,
                        Order, OrderLine, BranchStock, StockMovement, User,
                        LoyaltyTransaction)
from app.services.checkout import checkout


def legacy_data(database):
    rng = random.Random(20261002)
    with database.begin() as s:
        s.get(Branch, 1).name = 'HawkerFlow Demo 1'
        s.get(Customer, 1).name = 'Customer 1'
        s.get(MenuItem, 1).name = 'Demo Meal 01'
        s.get(MenuItem, 1).price = Decimal('4.00')
        s.get(BranchStock, (1, 1)).quantity = Decimal('1000')
        for i in range(2, 16):
            s.add(Ingredient(id=i, name={5: 'Egg mixture', 15: 'Spice mix'}.get(i, f'Ingredient {i}')))
        s.delete(s.get(RecipeComponent, (1, 1)))
        s.flush()
        for i in rng.sample(range(1, 16), 3):
            s.add(RecipeComponent(menu_item_id=1, ingredient_id=i, quantity=Decimal(rng.randrange(20, 151))))


def snapshot(s, model):
    return [tuple(getattr(row, c.name) for c in model.__table__.columns)
            for row in s.scalars(select(model).order_by(*model.__table__.primary_key.columns))]


def test_refresh_preserves_business_history_and_is_repeatable(database, cart):
    with database() as s:
        checkout(s, cart, 1)
    legacy_data(database)
    protected = [Order, OrderLine, BranchStock, StockMovement, User, LoyaltyTransaction]
    with database() as s:
        before = {m: snapshot(s, m) for m in protected}
        customer_before = (s.get(Customer, 1).email, s.get(Customer, 1).points)
    with database() as s:
        counts = refresh_demo_sql(s)
    assert counts == dict(branches=1, customers=1, ingredients=2, dishes=1, recipes=1)
    with database() as s:
        assert {m: snapshot(s, m) for m in protected} == before
        assert (s.get(Customer, 1).email, s.get(Customer, 1).points) == customer_before
        assert s.get(Branch, 1).name == BRANCH_NAMES[0]
        assert s.get(Customer, 1).name == CUSTOMER_NAMES[0]
        assert s.get(MenuItem, 1).name == MENU[0][0]
        assert s.get(MenuItem, 1).price == Decimal(MENU[0][1])
        assert {r.ingredient_id: r.quantity for r in s.scalars(select(RecipeComponent))} == MENU[0][2]
    with database() as s:
        assert not any(refresh_demo_sql(s).values())


def test_refresh_preserves_custom_names_prices_and_recipes(database):
    legacy_data(database)
    with database.begin() as s:
        s.get(Branch, 1).name = 'Our Branch'
        s.get(Customer, 1).name = 'Our Customer'
        s.get(MenuItem, 1).price = Decimal('8.80')
        component = s.scalar(select(RecipeComponent))
        component.quantity += 1
        custom_recipe = snapshot(s, RecipeComponent)
    with database() as s:
        counts = refresh_demo_sql(s)
    assert counts['dishes'] == 1 and counts['recipes'] == 0
    with database() as s:
        assert s.get(Branch, 1).name == 'Our Branch'
        assert s.get(Customer, 1).name == 'Our Customer'
        assert s.get(MenuItem, 1).price == Decimal('8.80')
        assert snapshot(s, RecipeComponent) == custom_recipe
    with database.begin() as s:
        s.get(MenuItem, 1).name = 'Our Special'
    with database() as s:
        assert not any(refresh_demo_sql(s).values())


def test_name_collision_rolls_back_all_sql_label_changes(database):
    legacy_data(database)
    with database.begin() as s:
        s.add(MenuItem(id=2, name=MENU[0][0], price=Decimal('9.90')))
    with database() as s, pytest.raises(IntegrityError):
        refresh_demo_sql(s)
    with database() as s:
        assert s.get(Customer, 1).name == 'Customer 1'
        assert s.get(Branch, 1).name == 'HawkerFlow Demo 1'
        assert s.get(MenuItem, 1).name == 'Demo Meal 01'


def test_review_refresh_only_changes_untouched_seed_text():
    from copy import deepcopy
    old_text = 'Synthetic demo feedback: long wait at lunch'
    orders = [SimpleNamespace(id=i + 1, customer_id=1, branch_id=1) for i in range(5)]
    docs = [dict(order_id=i + 1, customer_id=1, branch_id=1, rating=i + 1,
                 source='synthetic_purchase', text=old_text, replies=['keep me']) for i in range(5)]
    docs[1]['updated_at'] = 'edited'
    docs[2]['source'] = 'application_purchase'
    docs[3]['text'] = 'My own wording'
    docs[4]['customer_id'] = 99
    original = deepcopy(docs)

    class Collection:
        def update_one(self, query, update):
            for doc in docs:
                def match(key, wanted):
                    if isinstance(wanted, dict):
                        return ((key in doc) == wanted['$exists']) if '$exists' in wanted else doc.get(key) in wanted['$in']
                    return doc.get(key) == wanted
                if all(match(k, v) for k, v in query.items()):
                    doc.update(update['$set'])
                    return SimpleNamespace(modified_count=1)
            return SimpleNamespace(modified_count=0)

    assert refresh_demo_reviews(Collection(), orders) == 1
    assert docs[0]['text'] != old_text
    from app.services.sentiment import analyse_text
    assert docs[0]['sentiment_analysis']['text_hash'] == analyse_text(docs[0]['text'])['text_hash']
    assert {k: v for k, v in docs[0].items() if k not in {'text', 'sentiment_analysis'}} == {k: v for k, v in original[0].items() if k != 'text'}
    assert docs[1:] == original[1:]
    assert refresh_demo_reviews(Collection(), orders) == 0


def test_fresh_seed_has_readable_data_and_does_not_duplicate_sales(tmp_path, monkeypatch):
    from sqlalchemy.orm import sessionmaker
    from app.database import Base, make_engine
    from app.models import StockReceipt
    import app.cli as cli
    engine = make_engine(f'sqlite:///{tmp_path / "fresh.sqlite"}')
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(cli, 'SessionLocal', factory)
    try:
        cli.seed_sql()
        with factory() as s:
            assert len(snapshot(s, Order)) == 200
            assert len(snapshot(s, StockReceipt)) == 75
            assert s.get(Customer, 1).name == CUSTOMER_NAMES[0]
            assert s.get(MenuItem, 1).name == MENU[0][0]
            before = {m: snapshot(s, m) for m in [Order, OrderLine, BranchStock, StockMovement, LoyaltyTransaction]}
        cli.seed_sql()
        with factory() as s:
            assert {m: snapshot(s, m) for m in before} == before
            assert len(snapshot(s, User)) == 52
    finally:
        engine.dispose()


def test_monthly_review_fill_uses_real_unused_seed_orders_and_is_repeatable():
    from copy import deepcopy
    from datetime import datetime, timezone
    from collections import Counter
    from app.demo_data import monthly_review_plan
    orders = []
    for branch in [1, 2]:
        for month in [7, 8, 9]:
            for day in [5, 10, 15, 20]:
                id = len(orders) + 1
                orders.append(SimpleNamespace(id=id, branch_id=branch, customer_id=100+id,
                    request_key=f'seed-order-{id:06d}', created_at=datetime(2026, month, day, 12)))
    existing = [dict(order_id=1, branch_id=1, created_at=datetime(2026, 7, 5, 12, tzinfo=timezone.utc),
                     text='Keep my review', replies=['Keep my reply'])]
    before = deepcopy(existing)
    additions, missing = monthly_review_plan(orders, existing, {1, 2})
    assert missing == []
    assert len(additions) == 17 and len({doc['order_id'] for doc in additions}) == 17
    assert existing == before
    assert 1 not in {doc['order_id'] for doc in additions}
    for doc in additions:
        order = next(row for row in orders if row.id == doc['order_id'])
        assert (doc['branch_id'], doc['customer_id']) == (order.branch_id, order.customer_id)
        assert doc['created_at'] == order.created_at.replace(tzinfo=timezone.utc)
        assert doc['text'].startswith('[Sample review]') and doc['source'] == 'synthetic_purchase'
        from app.services.sentiment import analyse_text
        assert doc['sentiment_analysis']['text_hash'] == analyse_text(doc['text'])['text_hash']
    counts = Counter((doc['branch_id'], doc['created_at'].month) for doc in existing+additions)
    assert set(counts.values()) == {3} and len(counts) == 6
    assert monthly_review_plan(orders, existing+additions, {1, 2}) == ([], [])


def test_monthly_review_fill_reports_missing_purchases_without_inventing_them():
    from datetime import datetime
    from app.demo_data import monthly_review_plan
    orders = [SimpleNamespace(id=1, branch_id=1, customer_id=1, request_key='seed-order-000001', created_at=datetime(2026, 7, 1)),
              SimpleNamespace(id=2, branch_id=2, customer_id=2, request_key='ordinary-sale', created_at=datetime(2026, 7, 1))]
    additions, missing = monthly_review_plan(orders, [], {1, 2})
    assert len(additions) == 1
    assert missing == [{'branch_id': 1, 'month': '2026-07', 'shortfall': 2},
                       {'branch_id': 2, 'month': '2026-07', 'shortfall': 3}]
    assert monthly_review_plan([], [], {1, 2}) == ([], [])
