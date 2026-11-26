"""Fictional, readable sample data. Historical customer IDs stay stable."""
import random
from collections import Counter, defaultdict
from datetime import timezone
from decimal import Decimal

from sqlalchemy import select
from app.services.sentiment import analyse_text

from app.models import Branch, Customer, Ingredient, MenuItem, RecipeComponent

BRANCH_NAMES = ['Adam Road Kitchen', 'Amoy Street Kitchen', 'Bedok Kitchen',
                'Beo Crescent Kitchen', 'Berseh Kitchen']
CUSTOMER_NAMES = [
    'Alicia Tan', 'Marcus Lim', 'Nur Aisyah', 'Arjun Nair', 'Cheryl Goh',
    'Daniel Lee', 'Farah Rahman', 'Priya Menon', 'Ethan Wong', 'Siti Nurul',
    'Brandon Teo', 'Mei Lin Koh', 'Ravi Kumar', 'Hannah Chua', 'Amir Hassan',
    'Rachel Ng', 'Joel Yeo', 'Divya Shah', 'Sarah Low', 'Hakim Ismail',
    'Jasmine Ong', 'Ryan Soh', 'Ananya Rao', 'Nadia Abdullah', 'Lucas Chan',
    'Grace Sim', 'Imran Ali', 'Kavitha Raj', 'Benjamin Ho', 'Clara Toh',
    'Adam Zain', 'Nicole Tay', 'Vikram Das', 'Wendy Foo', 'Justin Chew',
    'Aina Osman', 'Leonard Yap', 'Shreya Patel', 'Melissa Phua', 'Darren Lau',
    'Fatin Ahmad', 'Samuel Quek', 'Deepa Iyer', 'Olivia Neo', 'Kenneth Seah',
    'Zara Hamid', 'Adrian Tan', 'Sneha Pillai', 'Vanessa Liew', 'Isaac Ang',
]


def demo_customer_email(name):
    """Deterministic fictional login identity for a named demo customer."""
    return name.lower().replace(' ', '.') + '@hawkerflow.local'
INGREDIENT_NAMES = ['Rice', 'Chicken', 'Noodles', 'Tofu', 'Beaten egg', 'Cabbage',
                    'Carrot', 'Fish', 'Beef', 'Onion', 'Garlic', 'Chilli', 'Oil',
                    'Soy sauce', 'Five-spice powder']
# name, current price, ingredient grams per serving. All examples are synthetic.
MENU = [
    ('Hainanese Chicken Rice', '5.50', {1:180, 2:150, 11:5, 13:8, 14:8}),
    ('Egg Fried Rice', '4.50', {1:180, 5:80, 10:15, 13:10, 14:8}),
    ('Vegetable Fried Rice', '4.20', {1:180, 6:50, 7:30, 13:10, 14:8}),
    ('Chicken Fried Rice', '5.80', {1:180, 2:100, 5:40, 13:10, 14:8}),
    ('Chilli Chicken Rice', '6.00', {1:180, 2:150, 12:8, 13:8, 14:10}),
    ('Tofu Rice Bowl', '5.00', {1:180, 4:140, 6:50, 13:8, 14:10}),
    ('Chicken Noodles', '5.50', {3:180, 2:120, 6:40, 13:8, 14:12}),
    ('Fish Rice Bowl', '6.80', {1:180, 8:150, 6:40, 13:8, 14:10}),
    ('Beef Fried Rice', '7.20', {1:180, 9:120, 5:40, 13:10, 14:10}),
    ('Chilli Fish Noodles', '7.50', {3:180, 8:150, 12:8, 13:8, 14:12}),
    ('Garlic Chicken Noodles', '6.50', {3:180, 2:150, 11:10, 13:8, 14:12}),
    ('Soy Beef Rice Bowl', '7.80', {1:180, 9:150, 10:30, 13:8, 14:15}),
    ('Tofu and Vegetables', '5.50', {4:160, 6:100, 7:50, 13:10, 14:12}),
    ('Chilli Chicken Platter', '9.80', {2:300, 10:60, 12:15, 13:15, 14:20}),
    ('Garlic Fish Platter', '10.50', {8:300, 11:15, 13:15, 14:20}),
    ('Five-Spice Beef Platter', '11.00', {9:300, 10:60, 15:5, 13:12, 14:20}),
    ('Chicken and Egg Noodles', '6.50', {3:180, 2:100, 5:80, 13:10, 14:12}),
    ('Beef and Tofu Rice', '8.00', {1:180, 9:120, 4:100, 13:8, 14:12}),
    ('Family Fried Rice', '12.00', {1:450, 2:180, 5:150, 6:80, 13:20, 14:18}),
    ('Mixed Protein Rice Platter', '13.50', {1:300, 2:100, 8:100, 9:100, 13:15, 14:18}),
]
REVIEW_TEXTS = {
    1: ['The order took much longer than expected during lunch.', 'The meal arrived cold and the wait was too long.'],
    2: ['Good portion, but the queue moved very slowly.', 'The food was okay; service could be quicker.'],
    3: ['A decent lunch with a generous portion.', 'Convenient for lunch, though the seasoning could be better.'],
    4: ['Tasty food and friendly service. Would visit again.', 'Freshly cooked and a good portion for the price.'],
    5: ['Really enjoyed the meal. The team was welcoming too.', 'Great flavour and a smooth pickup. Happy to come back.'],
}


def sample_review(index, rating):
    choices = REVIEW_TEXTS[rating]
    return choices[(index // 5) % len(choices)]


def monthly_review_plan(orders, existing_reviews, branch_ids, minimum=3):
    """Fill the seed purchase period using unreviewed purchases, never fake links.

    Existing review dates/counts are authoritative. New synthetic reviews use the
    actual seed purchase date and are visibly labelled. No SQL records are edited.
    """
    if minimum < 1:
        raise ValueError('Minimum reviews must be positive.')
    candidates = [order for order in orders if order.branch_id in branch_ids
                  and order.request_key.startswith('seed-order-')]
    if not candidates:
        return [], []
    def month_index(date):
        date = date.replace(tzinfo=timezone.utc) if date.tzinfo is None else date.astimezone(timezone.utc)
        return date.year * 12 + date.month - 1
    first = min(month_index(order.created_at) for order in candidates)
    last = max(month_index(order.created_at) for order in candidates)
    counts = Counter((doc['branch_id'], month_index(doc['created_at'])) for doc in existing_reviews)
    used = {doc['order_id'] for doc in existing_reviews}
    available = defaultdict(list)
    for order in sorted(candidates, key=lambda row: row.id):
        if order.id not in used:
            available[order.branch_id, month_index(order.created_at)].append(order)
    additions, missing = [], []
    for branch_id in sorted(branch_ids):
        for month in range(first, last + 1):
            needed = max(0, minimum - counts[branch_id, month])
            selected = available[branch_id, month][:needed]
            for order in selected:
                rating = 1 + (branch_id * 7 + month + order.id) % 5
                additions.append({
                    'order_id': order.id, 'customer_id': order.customer_id,
                    'branch_id': branch_id, 'rating': rating,
                    'text': '[Sample review] ' + sample_review(order.id, rating),
                    'sentiment_analysis': analyse_text('[Sample review] ' + sample_review(order.id, rating)),
                    'tags': ['waiting-time', 'service'] if rating <= 2 else ['food'],
                    'category_ratings': {'food': rating}, 'replies': [],
                    'source': 'synthetic_purchase', 'demo_batch': 'monthly-review-coverage-v1',
                    'created_at': (order.created_at.replace(tzinfo=timezone.utc) if order.created_at.tzinfo is None
                                   else order.created_at.astimezone(timezone.utc)),
                })
            if len(selected) < needed:
                missing.append({'branch_id': branch_id, 'month': f'{month // 12:04d}-{month % 12 + 1:02d}',
                                'shortfall': needed - len(selected)})
    return additions, missing


def refresh_demo_reviews(collection, orders):
    """Replace untouched seed wording only; preserve authors, ratings and replies."""
    old_texts = ['Synthetic demo feedback: long wait at lunch',
                 'Synthetic demo feedback: tasty meal and friendly service']
    changed = 0
    for index, order in enumerate(orders):
        rating = index % 5 + 1
        result = collection.update_one({
            'order_id': order.id, 'customer_id': order.customer_id,
            'branch_id': order.branch_id, 'source': 'synthetic_purchase',
            'rating': rating, 'updated_at': {'$exists': False},
            'text': {'$in': old_texts},
        }, {'$set': {'text': sample_review(index, rating),
                    'sentiment_analysis': analyse_text(sample_review(index, rating))}})
        changed += result.modified_count
    return changed


def refresh_demo_sql(session):
    """Upgrade recognised placeholders only, preserving custom edits and history."""
    counts = {'branches': 0, 'customers': 0, 'ingredients': 0, 'dishes': 0, 'recipes': 0}
    legacy_rng = random.Random(20261002)
    with session.begin():
        for i, name in enumerate(BRANCH_NAMES, 1):
            row = session.get(Branch, i)
            if row and row.name == f'HawkerFlow Demo {i}':
                row.name = name; counts['branches'] += 1
        for i, name in enumerate(CUSTOMER_NAMES, 1):
            row = session.get(Customer, i)
            if row and row.name == f'Customer {i}':
                row.name = name; counts['customers'] += 1
        for i, name in enumerate(INGREDIENT_NAMES, 1):
            row = session.get(Ingredient, i)
            old = {5: 'Egg mixture', 15: 'Spice mix'}.get(i)
            if row and old and row.name == old:
                row.name = name; counts['ingredients'] += 1
        for i, (name, price, recipe) in enumerate(MENU, 1):
            legacy = {key: Decimal(legacy_rng.randrange(20, 151)) for key in legacy_rng.sample(range(1,16),3)}
            item = session.scalar(select(MenuItem).where(MenuItem.id == i).with_for_update())
            if not item or item.name != f'Demo Meal {i:02d}':
                continue
            # Name collisions fail the transaction rather than changing another dish.
            item.name = name
            if item.price == Decimal('3.50') + Decimal(i)/2:
                item.price = Decimal(price)
            counts['dishes'] += 1
            rows = list(session.scalars(select(RecipeComponent).where(RecipeComponent.menu_item_id == i).with_for_update()))
            if {row.ingredient_id:row.quantity for row in rows} != legacy:
                continue  # A person already edited this recipe; keep their work.
            if not all(session.get(Ingredient, key) for key in recipe):
                continue
            for row in rows: session.delete(row)
            session.flush()
            session.add_all([RecipeComponent(menu_item_id=i,ingredient_id=key,quantity=Decimal(qty)) for key,qty in recipe.items()])
            counts['recipes'] += 1
    return counts
