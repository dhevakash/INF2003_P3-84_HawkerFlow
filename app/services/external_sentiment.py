"""UCI Yelp source rows and derived predictions; never operational purchase reviews."""
from collections import Counter
from hashlib import sha256
from pathlib import Path

from app.services.sentiment import analyse_text, METHOD

SOURCE = 'UCI_YELP'
LABELS = ('negative', 'positive')
PREDICTIONS = ('negative', 'neutral', 'positive')


def load_yelp(path):
    path = Path(path)
    records = []
    for number, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        parts = line.rsplit('\t', 1)
        if len(parts) != 2 or not parts[0].strip() or parts[1] not in {'0', '1'}:
            raise ValueError(f'Invalid Yelp sentence/label at source row {number}.')
        records.append(dict(source=SOURCE, source_row=number, text=parts[0], sentiment=int(parts[1])))
    if len(records) != 1000 or Counter(r['sentiment'] for r in records) != {0: 500, 1: 500}:
        raise ValueError('Expected the complete Yelp subset: 1,000 rows, 500 per label.')
    return records


def import_yelp(collection, path):
    records = load_yelp(path)  # Validate everything before writing.
    expected = {r['source_row']: r for r in records}
    existing = list(collection.find({'source': SOURCE}))
    if len({r['source_row'] for r in existing}) != len(existing):
        raise ValueError('Duplicate source identities exist; no records were changed.')
    for row in existing:
        if row['source_row'] not in expected or any(row.get(k) != v for k, v in expected[row['source_row']].items()):
            raise ValueError('Existing Yelp ground truth differs from the supplied file; no records were changed.')
    collection.create_index([('source', 1), ('source_row', 1)], unique=True)
    inserted = 0
    for row in records:
        result = collection.update_one({'source': SOURCE, 'source_row': row['source_row']},
                                       {'$setOnInsert': row}, upsert=True)
        inserted += result.upserted_id is not None
    return {'source_rows': len(records), 'inserted': inserted,
            'sha256': sha256(Path(path).read_bytes()).hexdigest()}


def yelp_pipeline():
    """Full-source aggregation; missing/old-method results are separate from neutral.

    Use evaluate_yelp first to check source text and refresh stale text hashes.
    """
    return [
        {'$match': {'source': SOURCE}},
        {'$set': {'expected': {'$cond': [{'$eq': ['$sentiment', 1]}, 'positive', 'negative']},
                  'predicted': {'$cond': [{'$and': [
                      {'$eq': ['$prediction.method', METHOD]},
                      {'$in': ['$prediction.label', list(PREDICTIONS)]}]}, '$prediction.label', 'unanalysed']}}},
        {'$facet': {
            'ground_truth': [{'$group': {'_id': '$expected', 'count': {'$sum': 1}}}, {'$sort': {'_id': 1}}],
            'distribution': [{'$group': {'_id': '$predicted', 'count': {'$sum': 1}}}, {'$sort': {'_id': 1}}],
            'confusion': [{'$group': {'_id': {'expected': '$expected', 'predicted': '$predicted'}, 'count': {'$sum': 1}}},
                          {'$sort': {'_id.expected': 1, '_id.predicted': 1}}],
            'outcomes': [{'$group': {'_id': {'$eq': ['$expected', '$predicted']}, 'count': {'$sum': 1}}}],
            'misclassified_rows': [{'$match': {'$expr': {'$ne': ['$expected', '$predicted']}}},
                                   {'$sort': {'source_row': 1}},
                                   {'$project': {'_id': 0, 'source_row': 1, 'expected': 1, 'predicted': 1}}],
            'duplicate_identities': [{'$group': {'_id': '$source_row', 'count': {'$sum': 1}}},
                                     {'$match': {'count': {'$gt': 1}}}],
            'duplicate_texts': [{'$group': {'_id': '$text', 'count': {'$sum': 1}, 'rows': {'$push': '$source_row'}}},
                                {'$match': {'count': {'$gt': 1}}}, {'$sort': {'_id': 1}}],
        }},
    ]


def metrics(matrix):
    total = sum(sum(row.values()) for row in matrix.values())
    if not total:
        raise ValueError('Cannot evaluate an empty dataset.')
    per_class = {}
    for label in LABELS:
        tp = matrix[label][label]
        fp = sum(matrix[other][label] for other in LABELS if other != label)
        fn = sum(matrix[label].values()) - tp  # Includes neutral abstentions.
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        per_class[label] = {'precision': precision, 'recall': recall,
                            'f1': 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
                            'support': tp + fn}
    return {'accuracy': sum(matrix[k][k] for k in LABELS) / total,
            'neutral_prediction_rate': sum(matrix[k]['neutral'] for k in LABELS) / total,
            'per_class': per_class,
            'macro_average': {m: sum(per_class[k][m] for k in LABELS) / 2 for m in ('precision', 'recall', 'f1')},
            'confusion_matrix': matrix}


def evaluate_yelp(collection, path):
    expected = load_yelp(path)
    rows = list(collection.find({'source': SOURCE}).sort('source_row', 1))
    if len(rows) != len(expected) or any(any(row.get(k) != value for k, value in original.items())
                                       for row, original in zip(rows, expected)):
        raise ValueError('Stored Yelp rows must exactly match the validated source before evaluation.')
    changed = 0
    predictions = []
    reference = {label: {p: 0 for p in PREDICTIONS} for label in LABELS}
    for row in rows:
        result = analyse_text(row['text'])
        current = row.get('prediction', {})
        if any(current.get(k) != result[k] for k in ('method', 'text_hash', 'label', 'score')):
            update = collection.update_one({'_id': row['_id'], 'text': row['text'], 'sentiment': row['sentiment']},
                                           {'$set': {'prediction': result}})
            if update.matched_count != 1:
                raise RuntimeError('A source row changed during evaluation; rerun after inspection.')
            changed += update.modified_count
        label = LABELS[row['sentiment']]
        reference[label][result['label']] += 1
        predictions.append({'source_row': row['source_row'], 'expected': label,
                            'predicted': result['label'], 'score': result['score']})
    aggregates = next(iter(collection.aggregate(yelp_pipeline())))
    matrix = {label: {p: 0 for p in PREDICTIONS} for label in LABELS}
    for cell in aggregates['confusion']:
        matrix[cell['_id']['expected']][cell['_id']['predicted']] = cell['count']
    if matrix != reference or aggregates['duplicate_identities']:
        raise RuntimeError('MongoDB aggregation disagrees with independent Python counts.')
    return {'source': SOURCE, 'method': METHOD, 'rows': len(rows),
            'source_sha256': sha256(Path(path).read_bytes()).hexdigest(),
            'predictions_updated': changed, **metrics(matrix), 'aggregation': aggregates,
            'predictions': predictions,
            'protocol': 'Fixed VADER thresholds (+/-0.05), no tuning or training. Neutral counts as incorrect; '
                        'per-class recall includes neutral false negatives. Macro averages cover the two truth classes. '
                        'All 1,000 source rows retained, including repeated source text. Polarity score is not confidence.'}
