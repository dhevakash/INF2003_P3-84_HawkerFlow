"""Verify full snapshots around the authorised customer email update."""
import argparse
import json
from pathlib import Path


def compare(before, after):
    old_sql, new_sql = before['mariadb']['tables'], after['mariadb']['tables']
    old_mongo, new_mongo = before['mongodb']['collections'], after['mongodb']['collections']
    changed_tables = sorted(name for name in old_sql if old_sql[name]['content'] != new_sql[name]['content'])
    sql_schema_match = old_sql.keys() == new_sql.keys() and all(
        {key: value for key, value in old_sql[name].items() if key != 'content'} ==
        {key: value for key, value in new_sql[name].items() if key != 'content'} for name in old_sql)
    mongo_match = old_mongo.keys() == new_mongo.keys() and all(
        {key: value for key, value in old_mongo[name].items() if key not in {'storage', 'storage_unavailable_reason'}} ==
        {key: value for key, value in new_mongo[name].items() if key not in {'storage', 'storage_unavailable_reason'}}
        for name in old_mongo)
    result = {'sql_table_count': len(new_sql), 'changed_sql_tables': changed_tables,
              'sql_schema_unchanged': sql_schema_match, 'mongo_unchanged': mongo_match,
              'customer_count_before': old_sql['customers']['content']['count'],
              'customer_count_after': new_sql['customers']['content']['count'],
              'user_count_before': old_sql['users']['content']['count'],
              'user_count_after': new_sql['users']['content']['count'],
              'mongo_document_counts': {name: new_mongo[name]['count'] for name in sorted(new_mongo)}}
    result['passed'] = (len(new_sql) == 14 and changed_tables == ['customers', 'users']
                        and sql_schema_match and mongo_match and
                        result['customer_count_before'] == result['customer_count_after'] == 50 and
                        result['user_count_before'] == result['user_count_after'])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = compare(json.loads(args.before.read_text(encoding='utf-8')),
                     json.loads(args.after.read_text(encoding='utf-8')))
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps(result, sort_keys=True))
    if not result['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
