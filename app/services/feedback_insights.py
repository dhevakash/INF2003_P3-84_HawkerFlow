"""Read-only Yelp analytics and shared, multi-label keyword theme aggregation."""
import re

from app.services.external_sentiment import LABELS, PREDICTIONS, metrics, yelp_pipeline

# Case-insensitive whole words/explicit variants. A mention is not a complaint.
THEMES = {
    'food_quality': r'\b(food|tasty|taste|tastes|tasted|tasteless|delicious|bland|fresh|stale|flavor|flavour|overcooked|undercooked)\b',
    'waiting_time': r'\b(wait|waited|waiting|queue|queues|queued|slow|slower|quick|quickly|fast|minutes|hour|hours)\b',
    'customer_service': r'\b(service|staff|server|servers|waiter|waitress|friendly|rude|polite|helpful)\b',
    'cleanliness': r'\b(clean|cleaner|cleanliness|dirty|hygiene|hygienic|filthy|sticky)\b',
    'portion_size': r'\b(portion|portions|serving|servings|size|sizes|small|tiny|generous|filling)\b',
    'value': r'\b(value|price|prices|priced|pricey|expensive|cheap|cheaper|affordable|worth|overpriced|cost)\b',
}


def theme_stage():
    return {'$set': {'themes': {'$filter': {
        'input': [{'$cond': [{'$regexMatch': {'input': {'$ifNull': ['$text', '']},
                                           'regex': pattern, 'options': 'i'}}, name, None]}
                  for name, pattern in THEMES.items()],
        'as': 'theme', 'cond': {'$ne': ['$$theme', None]}}}}}


def theme_counts():
    return [{'$unwind': '$themes'}, {'$group': {'_id': '$themes', 'count': {'$sum': 1}}},
            {'$sort': {'_id': 1}}]


def external_pipeline(*, theme=None, predicted=None, expected=None, outcome=None, text=None,
                      offset=0, limit=25):
    stages = yelp_pipeline()[:2]  # Same source and current-method prediction semantics.
    stages += [theme_stage(), {'$set': {'outcome': {'$cond': [
        {'$eq': ['$predicted', 'unanalysed']}, 'unanalysed',
        {'$cond': [{'$eq': ['$expected', '$predicted']}, 'correct', 'incorrect']}]}}}]
    selection = {key: value for key, value in [('themes', theme), ('predicted', predicted),
                                               ('expected', expected), ('outcome', outcome)] if value}
    if text:
        selection['text'] = {'$regex': re.escape(text), '$options': 'i'}
    stages += [{'$match': selection}, {'$facet': {
        'total': [{'$count': 'count'}], 'themes': theme_counts(),
        'distribution': [{'$group': {'_id': '$predicted', 'count': {'$sum': 1}}}],
        'ground_truth': [{'$group': {'_id': '$expected', 'count': {'$sum': 1}}}],
        'confusion': [{'$group': {'_id': {'expected': '$expected', 'predicted': '$predicted'},
                                'count': {'$sum': 1}}}],
        'outcomes': [{'$group': {'_id': '$outcome', 'count': {'$sum': 1}}}],
        'items': [{'$sort': {'source_row': 1}}, {'$skip': offset}, {'$limit': limit},
                  {'$project': {'_id': 0, 'source_row': 1, 'text': 1, 'expected': 1,
                                'predicted': 1, 'outcome': 1, 'themes': 1}}],
    }}]
    return stages


def operational_theme_pipeline(query):
    return [{'$match': query}, theme_stage(), {'$facet': {
        'total': [{'$count': 'count'}], 'themes': theme_counts(),
        'sources': [{'$group': {'_id': '$source', 'count': {'$sum': 1}}}],
    }}]


def yelp_insights(db, operational_query, **filters):
    result = next(iter(db.external_examples.aggregate(external_pipeline(**filters))))
    result['total'] = next(iter(result['total']), {}).get('count', 0)
    matrix = {label: {p: 0 for p in PREDICTIONS} for label in LABELS}
    for cell in result['confusion']:
        if cell['_id']['predicted'] in PREDICTIONS:
            matrix[cell['_id']['expected']][cell['_id']['predicted']] = cell['count']
    result['evaluated'] = sum(sum(row.values()) for row in matrix.values())
    result['metrics'] = metrics(matrix) if result['evaluated'] else None
    operational = next(iter(db.reviews.aggregate(operational_theme_pipeline(operational_query))))
    operational['total'] = next(iter(operational['total']), {}).get('count', 0)
    result['operational'] = operational
    result['rules'] = THEMES
    result['offset'] = filters.get('offset', 0)
    result['limit'] = filters.get('limit', 25)
    return result
