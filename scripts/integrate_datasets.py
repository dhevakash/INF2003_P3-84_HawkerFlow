"""Import/evaluate Yelp and verify NEA provenance with operational preservation hashes."""
import csv
import json
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import inspect, text
from app.config import ROOT
from app.database import engine
from app.nosql import mongo_db, initialize_external_examples
from app.services.external_sentiment import import_yelp, evaluate_yelp


def fingerprint(rows):
    encoded = sorted(json.dumps(dict(row), sort_keys=True, default=str) for row in rows)
    return {'count': len(encoded), 'sha256': sha256('\n'.join(encoded).encode()).hexdigest()}


def operational_snapshot(db):
    with engine.connect() as connection:
        quote = connection.dialect.identifier_preparer.quote
        sql = {name: fingerprint(connection.execute(text('SELECT * FROM '+quote(name))).mappings())
               for name in inspect(connection).get_table_names()}
    mongo = {name: fingerprint(db[name].find({})) for name in db.list_collection_names()
             if name != 'external_examples'}
    return {'sql': sql, 'mongo': mongo}


def verify_nea():
    path = ROOT/'data/raw/nea_hawker_centres.csv'
    with path.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    with engine.connect() as connection:
        branches = list(connection.execute(text('SELECT id,name,address FROM branches ORDER BY id')).mappings())
    matches = [{'branch_id': b['id'], 'branch_name': b['name'], 'address': b['address'],
                'source_centres': [r['name_of_centre'] for r in rows if r['location_of_centre'] == b['address']]}
               for b in branches]
    return {'records': len(rows), 'unique_source_ids': len({r['_id'] for r in rows}),
            'unique_names': len({r['name_of_centre'] for r in rows}),
            'sha256': sha256(path.read_bytes()).hexdigest(), 'branch_matches': matches,
            'all_branch_addresses_match': bool(matches) and all(r['source_centres'] for r in matches)}


def main():
    db = mongo_db()
    before = operational_snapshot(db)
    initialize_external_examples(db)
    path = ROOT/'data/raw/uci_yelp_labelled.txt'
    imported = import_yelp(db.external_examples, path)
    evaluated = evaluate_yelp(db.external_examples, path)
    second_import = import_yelp(db.external_examples, path)
    second_evaluation = evaluate_yelp(db.external_examples, path)
    after = operational_snapshot(db)
    report = {'checked_at': datetime.now(timezone.utc).isoformat(), 'import': imported,
              'repeat_import': second_import, 'repeat_prediction_updates': second_evaluation['predictions_updated'],
              'nea': verify_nea(), 'operational_before': before, 'operational_after': after,
              'operational_records_unchanged': before == after}
    evaluated['evaluated_at'] = report['checked_at']
    for filename, value in [('dataset_integration.json', report), ('yelp_evaluation.json', evaluated)]:
        (ROOT/'evidence'/filename).write_text(json.dumps(value, indent=2, default=str), encoding='utf-8')
    if before != after:
        raise RuntimeError('Operational records changed during the run; inspect concurrent activity and evidence.')
    if report['nea']['records'] != 107 or not report['nea']['all_branch_addresses_match']:
        raise RuntimeError('NEA counts or branch provenance did not match; inspect evidence.')
    if second_import['inserted'] or second_evaluation['predictions_updated']:
        raise RuntimeError('Import/evaluation did not pass repeatability checks.')
    print(json.dumps({'import': imported, 'repeat_import_inserted': second_import['inserted'],
                      'repeat_prediction_updates': second_evaluation['predictions_updated'],
                      'preserved': before == after, 'nea': report['nea'],
                      'metrics': {k: evaluated[k] for k in ['accuracy', 'neutral_prediction_rate', 'per_class', 'macro_average', 'confusion_matrix']}}, indent=2))


if __name__ == '__main__':
    main()
