"""Compare read-only Phase 7B and 7B.1 full-content fingerprints."""
import argparse
import json
from pathlib import Path


def verify(before, after):
    sql_before = before['mariadb']['tables']
    sql_after = after['mariadb']['tables']
    mongo_before = before['mongodb']['collections']
    mongo_after = after['mongodb']['collections']
    sql_match = sorted(sql_before) == sorted(sql_after) and all(
        sql_before[name]['content'] == sql_after[name]['content'] for name in sql_before)
    mongo_match = sorted(mongo_before) == sorted(mongo_after) and all(
        mongo_before[name]['fingerprint_sha256'] == mongo_after[name]['fingerprint_sha256'] and
        mongo_before[name]['count'] == mongo_after[name]['count'] for name in mongo_before)
    return {'sql_table_count': len(sql_after), 'sql_content_fingerprints_match': sql_match,
            'mongo_collection_count': len(mongo_after), 'mongo_content_fingerprints_match': mongo_match,
            'mongo_document_counts': {name: mongo_after[name]['count'] for name in sorted(mongo_after)},
            'passed': sql_match and mongo_match}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = verify(json.loads(args.before.read_text(encoding='utf-8')),
                    json.loads(args.after.read_text(encoding='utf-8')))
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps(result, sort_keys=True))
    if not result['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
