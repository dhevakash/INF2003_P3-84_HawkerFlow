"""Capture and compare redacted customer/account fields around email reconciliation."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter

from sqlalchemy import select

from app.database import SessionLocal
from app.demo_data import CUSTOMER_NAMES, demo_customer_email
from app.models import Customer, User
from app.nosql import mongo_db
from scripts.migrate_mongo_atlas import snapshot as mongo_snapshot


def digest(row, excluded):
    values = {column.name: getattr(row, column.name) for column in row.__table__.columns
              if column.name not in excluded}
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()


def email_paths(value, prefix=''):
    if isinstance(value, dict):
        for key, child in value.items():
            path = f'{prefix}.{key}' if prefix else key
            if 'email' in key.lower():
                yield path
            yield from email_paths(child, path)
    elif isinstance(value, list):
        for child in value:
            yield from email_paths(child, prefix + '[]')


def capture():
    rows = {}
    with SessionLocal() as session:
        accounts = {row.customer_id: row for row in session.scalars(select(User))
                    if row.customer_id is not None}
        for customer in session.scalars(select(Customer).order_by(Customer.id)):
            account = accounts.get(customer.id)
            expected_name = CUSTOMER_NAMES[customer.id - 1] if 1 <= customer.id <= len(CUSTOMER_NAMES) else None
            desired = demo_customer_email(expected_name) if expected_name else None
            legacy = f'customer{customer.id}@hawkerflow.local'
            rows[str(customer.id)] = {
                'customer_non_email_sha256': digest(customer, {'email'}),
                'user_non_email_session_sha256': digest(account, {'email', 'session_version'}) if account else None,
                'user_id': account.id if account else None,
                'session_version': account.session_version if account else None,
                'expected_name': customer.name == expected_name,
                'legacy_email_pair': bool(account and customer.email == account.email == legacy),
                'desired_email_pair': bool(account and customer.email == account.email == desired),
            }
        other_users = {str(row.id): digest(row, set()) for row in session.scalars(
            select(User).where(User.customer_id.is_(None)).order_by(User.id))}
    db = mongo_db()
    mongo = mongo_snapshot(db)
    mongo_email_paths = {}
    for name in ('reviews', 'profiles', 'external_examples'):
        counts = Counter()
        for document in db[name].find({}):
            counts.update(email_paths(document))
        mongo_email_paths[name] = dict(sorted(counts.items()))
    return {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'customers': rows,
            'other_user_hashes': other_users, 'mongodb': mongo,
            'mongo_email_field_paths': mongo_email_paths}


def compare(before, after):
    old, new = before['customers'], after['customers']
    ids_match = set(old) == set(new)
    intended = [key for key in old if old[key]['legacy_email_pair'] and new.get(key, {}).get('desired_email_pair')]
    protected = ids_match and all(
        old[key]['customer_non_email_sha256'] == new[key]['customer_non_email_sha256'] and
        old[key]['user_non_email_session_sha256'] == new[key]['user_non_email_session_sha256'] and
        old[key]['user_id'] == new[key]['user_id'] and
        new[key]['session_version'] == old[key]['session_version'] + (1 if key in intended else 0)
        for key in old)
    result = {'customer_count': len(new), 'intended_email_pair_changes': len(intended),
              'non_email_fields_and_session_versions_valid': protected,
              'other_users_unchanged': before['other_user_hashes'] == after['other_user_hashes'],
              'mongo_unchanged': before['mongodb']['collection_names'] == after['mongodb']['collection_names'] and all(
                  all(before['mongodb']['collections'][name][field] == after['mongodb']['collections'][name][field]
                      for field in ('count', 'fingerprint_sha256', 'validator_sha256'))
                  for name in before['mongodb']['collection_names']),
              'remaining_legacy_email_pairs': sum(row['legacy_email_pair'] for row in new.values()),
              'all_expected_name_email_pairs': all(row['expected_name'] and row['desired_email_pair'] for row in new.values())}
    result['passed'] = (ids_match and len(intended) == 50 and protected and result['other_users_unchanged']
                        and result['mongo_unchanged'] and result['remaining_legacy_email_pairs'] == 0
                        and result['all_expected_name_email_pairs'])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--before', type=Path)
    args = parser.parse_args()
    current = capture()
    result = compare(json.loads(args.before.read_text(encoding='utf-8')), current) if args.before else current
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + '\n', encoding='utf-8')
    print(json.dumps(result if args.before else {
        'customer_count': len(current['customers']),
        'legacy_email_pairs': sum(row['legacy_email_pair'] for row in current['customers'].values()),
        'expected_name_count': sum(row['expected_name'] for row in current['customers'].values()),
        'mongo_email_field_paths': current['mongo_email_field_paths'],
    }, sort_keys=True))
    if args.before and not result['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
