"""Read-only row/document count comparison with the Phase 4A baseline."""
import json
import argparse
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

from app.database import engine
from app.nosql import mongo_db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='Write UTF-8 JSON evidence.')
    args = parser.parse_args()
    baseline = json.loads(Path('database/documentation/system_configuration.json').read_text(encoding='utf-8'))
    sql_expected = {name: item['exact_rows'] for name, item in baseline['mariadb']['tables'].items()}
    mongo_expected = {name: item['exact_documents'] for name, item in baseline['mongodb']['collections'].items()}
    with engine.connect() as connection:
        sql_actual = {name: connection.execute(text('SELECT COUNT(*) FROM `' + name + '`')).scalar_one()
                      for name in sql_expected}
    db = mongo_db()
    mongo_actual = {name: db[name].count_documents({}) for name in mongo_expected}
    result = {
        'checked_at_utc': datetime.now(timezone.utc).isoformat(),
        'baseline_at_utc': baseline['collected_at_utc'],
        'mariadb_tables_compared': len(sql_expected),
        'mongodb_collections_compared': len(mongo_expected),
        'mariadb_counts_unchanged': sql_actual == sql_expected,
        'mongodb_counts_unchanged': mongo_actual == mongo_expected,
        'mariadb_counts': sql_actual,
        'mongodb_counts': mongo_actual,
    }
    payload = json.dumps(result, indent=2, sort_keys=True) + '\n'
    if args.output:
        args.output.write_text(payload, encoding='utf-8')
    print(payload, end='')
    raise SystemExit(0 if result['mariadb_counts_unchanged'] and result['mongodb_counts_unchanged'] else 1)


if __name__ == '__main__':
    main()
