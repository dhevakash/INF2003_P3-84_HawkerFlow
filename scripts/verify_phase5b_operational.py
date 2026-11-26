"""Compare live local SQL/Mongo content with the Phase 4C operational baseline."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

from app.database import Base, engine
from app.nosql import mongo_db
from scripts.integrate_datasets import fingerprint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    reference = json.loads(args.baseline.read_text(encoding='utf-8'))['operational_after']
    with engine.connect() as connection:
        quote = connection.dialect.identifier_preparer.quote
        sql = {name: fingerprint(connection.execute(text('SELECT * FROM ' + quote(name))).mappings())
               for name in sorted(Base.metadata.tables)}
    db = mongo_db()
    mongo = {name: fingerprint(db[name].find({})) for name in
             ('reviews', 'profiles', 'external_examples')}
    sql_equal = {name: sql[name] == reference['sql'][name] for name in sql}
    mongo_equal = {name: mongo[name] == reference['mongo'][name] for name in mongo}
    result = {
        'checked_at_utc': datetime.now(timezone.utc).isoformat(),
        'baseline_file_name': args.baseline.name,
        'mariadb_tables_compared': len(sql_equal),
        'local_mongodb_collections_compared': len(mongo_equal),
        'mariadb_content_equal': sql_equal,
        'local_mongodb_content_equal': mongo_equal,
        'all_unchanged': all(sql_equal.values()) and all(mongo_equal.values()),
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps({'all_unchanged': result['all_unchanged'],
                      'mariadb_tables_compared': len(sql_equal),
                      'local_mongodb_collections_compared': len(mongo_equal)}))
    raise SystemExit(0 if result['all_unchanged'] else 1)


if __name__ == '__main__':
    main()
