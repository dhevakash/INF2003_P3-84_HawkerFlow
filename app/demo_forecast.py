"""Repeatable, labelled recent demo activity without rewriting existing balances."""
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from sqlalchemy import select, func
from app.models import Branch, BranchStock, Customer, Ingredient, MenuItem, Order, RecipeComponent, StockReceipt, User
from app.schemas import CheckoutInput, RestockInput
from app.services.checkout import checkout
from app.services.inventory import restock
from app.services.forecast import SINGAPORE
from app.services.sentiment import analyse_text
from app.demo_data import sample_review

PREFIX = 'forecast-sample-v1'
DISH = 'Grilled Lemongrass Chicken Rice (sample)'
INGREDIENTS = [('Jasmine rice (sample)', 150), ('Chicken thigh (sample)', 120), ('Lemongrass (sample)', 3)]


def seed_forecast_demo(factory, db, *, today=None):
    """28 completed days, five branches, truthful receipts/usage/points ledgers.

    The first run fixes its as-of date; subsequent runs resume the same fixture.
    Custom source data is untouched. This is an explicit demo command, not startup.
    """
    today = today or datetime.now(SINGAPORE).date()
    with factory.begin() as s:
        previous = s.scalar(select(StockReceipt).where(StockReceipt.request_key.like(PREFIX+'-opening-%')).order_by(StockReceipt.id))
        if previous:
            today = datetime.strptime(previous.reference.split(':')[-1], '%Y-%m-%d').date()
        branches = list(s.scalars(select(Branch).where(Branch.id.in_(range(1, 6))).order_by(Branch.id)))
        customers = list(s.scalars(select(Customer).where(Customer.id.in_(range(1, 51)), Customer.active == True).order_by(Customer.id)))
        actor = previous.actor_user_id if previous else s.scalar(select(User.id).where(User.role.in_(['admin','staff']), User.active == True).order_by(User.id))
        if len(branches) != 5 or not customers or not actor:
            raise RuntimeError('The five-branch sample dataset and an active Staff/Admin account are required.')
        item = s.scalar(select(MenuItem).where(MenuItem.name == DISH))
        parts = []
        if item is None:
            for name, grams in INGREDIENTS:
                if s.scalar(select(Ingredient.id).where(Ingredient.name == name)):
                    raise RuntimeError('A sample ingredient name is already used outside this demo.')
                ingredient = Ingredient(name=name, unit='g'); s.add(ingredient); s.flush()
                parts.append((ingredient.id, grams))
            item = MenuItem(name=DISH, price=Decimal('6.80')); s.add(item); s.flush()
            s.add_all([RecipeComponent(menu_item_id=item.id, ingredient_id=id, quantity=Decimal(grams)) for id,grams in parts])
        else:
            parts = [(component.ingredient_id, int(component.quantity)) for component in s.scalars(
                select(RecipeComponent).where(RecipeComponent.menu_item_id == item.id).order_by(RecipeComponent.ingredient_id))]
            actual = [(s.get(Ingredient,id).name, grams) for id,grams in parts]
            if actual != INGREDIENTS or item.price != Decimal('6.80'):
                raise RuntimeError('The sample dish was edited; the demo will not overwrite it.')
        item_id = item.id; branch_ids = [b.id for b in branches]; customer_ids = [c.id for c in customers]
        for branch_id in branch_ids:
            for ingredient_id, grams in parts:
                if s.get(BranchStock, (branch_id, ingredient_id)) is None:
                    s.add(BranchStock(branch_id=branch_id, ingredient_id=ingredient_id, quantity=Decimal(0), reorder_level=Decimal(grams)*Decimal('3.5')*4))
    opening = datetime.combine(today-timedelta(days=29), time(8), SINGAPORE).astimezone(timezone.utc).replace(tzinfo=None)
    added = 0
    for branch_id in branch_ids:
        quantities = [2+(day+branch_id)%4 for day in range(28)]
        for ingredient_id, grams in parts:
            quantity = Decimal(grams) * (sum(quantities) + Decimal('3.5') * (branch_id+1))
            payload = RestockInput(request_key=f'{PREFIX}-opening-{branch_id}-{ingredient_id}', branch_id=branch_id,
                ingredient_id=ingredient_id, quantity=quantity, reference=f'{PREFIX}:{today.isoformat()}',
                note='Synthetic opening delivery for the forecasting demonstration')
            with factory() as s: restock(s, payload, actor, created_at=opening)
        for day, quantity in enumerate(quantities):
            key = f'{PREFIX}-sale-{branch_id}-{day:02d}'
            with factory() as s: existed = s.scalar(select(Order.id).where(Order.request_key == key))
            stamp = datetime.combine(today-timedelta(days=28-day), time(12), SINGAPORE).astimezone(timezone.utc).replace(tzinfo=None)
            customer_id = customer_ids[(branch_id*7+day)%len(customer_ids)]
            payload = CheckoutInput(request_key=key, branch_id=branch_id, customer_id=customer_id,
                lines=[{'menu_item_id': item_id, 'quantity': quantity}])
            with factory() as s: result = checkout(s, payload, actor, created_at=stamp)
            added += existed is None
            rating = 1+(branch_id+day)%5
            text = '[Sample review] ' + sample_review(day+branch_id*5, rating)
            doc = dict(order_id=result['order_id'], customer_id=customer_id, branch_id=branch_id,
                rating=rating, text=text, tags=['waiting-time','service'] if rating<=2 else ['food'],
                category_ratings={'food':rating}, replies=[], source='synthetic_purchase', demo_batch=PREFIX,
                created_at=stamp.replace(tzinfo=timezone.utc), sentiment_analysis=analyse_text(text))
            db.reviews.update_one({'order_id':result['order_id']}, {'$setOnInsert':doc}, upsert=True)
    return {'as_of':today.isoformat(), 'sample_orders_added':added, 'sample_dish':DISH,
            'completed_days':28, 'branches':len(branch_ids)}
