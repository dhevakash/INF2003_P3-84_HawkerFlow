"""Read-only, redacted customer name and Mongo display-name audit."""
import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from app.database import SessionLocal
from app.demo_data import CUSTOMER_NAMES
from app.models import Customer
from app.nosql import mongo_db


DISPLAY_KEYS = {'customer_name', 'customerName', 'customer_display_name',
                'display_name', 'displayName'}


def display_paths(value, prefix='', parent=''):
    if isinstance(value, dict):
        for key, child in value.items():
            path = f'{prefix}.{key}' if prefix else key
            if key in DISPLAY_KEYS or (parent in {'customer', 'customer_info'} and key == 'name'):
                yield path
            yield from display_paths(child, path, key)
    elif isinstance(value, list):
        for child in value:
            yield from display_paths(child, prefix + '[]', parent)


def capture():
    rows = {}
    with SessionLocal() as session:
        for row in session.scalars(select(Customer).order_by(Customer.id)):
            protected = {column.name: getattr(row, column.name) for column in Customer.__table__.columns
                         if column.name != 'name'}
            digest = hashlib.sha256(json.dumps(protected, sort_keys=True, default=str).encode()).hexdigest()
            expected = CUSTOMER_NAMES[row.id - 1] if 1 <= row.id <= len(CUSTOMER_NAMES) else None
            rows[str(row.id)] = {'protected_sha256': digest,
                                 'legacy_name': row.name == f'Customer {row.id}',
                                 'expected_name': row.name == expected}
    mongo_paths = {}
    db = mongo_db()
    for collection_name in ('reviews', 'profiles', 'external_examples'):
        counts = Counter()
        for doc in db[collection_name].find({}):
            counts.update(display_paths(doc))
        mongo_paths[collection_name] = dict(sorted(counts.items()))
    return {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
            'customers': rows, 'mongo_customer_display_paths': mongo_paths}


def compare(before, after):
    old, new = before['customers'], after['customers']
    ids_match = sorted(old) == sorted(new)
    protected_match = ids_match and all(old[key]['protected_sha256'] == new[key]['protected_sha256'] for key in old)
    changed_names = [key for key in old if old[key]['legacy_name'] and new.get(key, {}).get('expected_name')]
    unexpected = [key for key in old if not old[key]['legacy_name'] and old[key] != new.get(key)]
    mongo_unchanged = before['mongo_customer_display_paths'] == after['mongo_customer_display_paths']
    return {'customer_count': len(new), 'customer_ids_match': ids_match,
            'non_name_customer_fields_match': protected_match,
            'intended_name_changes': len(changed_names), 'unexpected_name_changes': len(unexpected),
            'remaining_legacy_names': sum(row['legacy_name'] for row in new.values()),
            'mongo_display_paths': after['mongo_customer_display_paths'],
            'mongo_display_paths_unchanged': mongo_unchanged,
            'passed': ids_match and protected_match and len(changed_names) == 50 and
                      not unexpected and not any(row['legacy_name'] for row in new.values()) and mongo_unchanged}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--before', type=Path)
    args = parser.parse_args()
    current = capture()
    result = compare(json.loads(args.before.read_text(encoding='utf-8')), current) if args.before else current
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    if args.before:
        print(json.dumps(result, sort_keys=True))
        if not result['passed']:
            raise SystemExit(1)
    else:
        print(json.dumps({'customer_count': len(current['customers']),
                          'legacy_names': sum(row['legacy_name'] for row in current['customers'].values()),
                          'mongo_display_paths': current['mongo_customer_display_paths']}, sort_keys=True))


if __name__ == '__main__':
    main()
