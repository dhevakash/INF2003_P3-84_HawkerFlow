"""Check full database snapshots around the approved name-only update."""
import argparse
import json
from pathlib import Path


def compare(before, after):
    old_sql, new_sql = before['mariadb']['tables'], after['mariadb']['tables']
    old_mongo, new_mongo = before['mongodb']['collections'], after['mongodb']['collections']
    sql_names_match = sorted(old_sql) == sorted(new_sql)
    changed_tables = sorted(name for name in old_sql if old_sql[name]['content'] != new_sql[name]['content'])
    schema_match = sql_names_match and all(
        {key: value for key, value in old_sql[name].items() if key != 'content'} ==
        {key: value for key, value in new_sql[name].items() if key != 'content'} for name in old_sql)
    mongo_match = sorted(old_mongo) == sorted(new_mongo) and all(
        {key: value for key, value in old_mongo[name].items() if key != 'storage'} ==
        {key: value for key, value in new_mongo[name].items() if key != 'storage'} for name in old_mongo)
    result = {'sql_table_count': len(new_sql), 'changed_sql_tables': changed_tables,
              'customer_count_before': old_sql['customers']['content']['count'],
              'customer_count_after': new_sql['customers']['content']['count'],
              'sql_schema_match': schema_match, 'mongo_collections_match': mongo_match,
              'mongo_document_counts': {name: new_mongo[name]['count'] for name in sorted(new_mongo)}}
    result['passed'] = (sql_names_match and schema_match and changed_tables == ['customers'] and
                        result['customer_count_before'] == result['customer_count_after'] == 50 and mongo_match)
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
