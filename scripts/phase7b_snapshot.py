"""Read-only, redacted SQL/Mongo snapshot for Phase 7B restore comparisons."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import inspect, text

from app.database import engine
from app.nosql import mongo_db
from scripts.integrate_datasets import fingerprint as sql_fingerprint
from scripts.migrate_mongo_atlas import COLLECTIONS, snapshot as mongo_snapshot


def sql_snapshot():
    with engine.connect() as connection:
        inspector = inspect(connection)
        quote = connection.dialect.identifier_preparer.quote
        names = sorted(inspector.get_table_names())
        tables = {}
        for name in names:
            tables[name] = {
                'content': sql_fingerprint(connection.execute(text('SELECT * FROM ' + quote(name))).mappings()),
                'primary_key': inspector.get_pk_constraint(name),
                'foreign_keys': inspector.get_foreign_keys(name),
                'unique_constraints': inspector.get_unique_constraints(name),
                'indexes': inspector.get_indexes(name),
                'checks': inspector.get_check_constraints(name),
                'columns': [{key: str(col.get(key)) for key in ('name', 'type', 'nullable', 'default')}
                            for col in inspector.get_columns(name)],
                'auto_increment_next': connection.execute(text(
                    'SELECT AUTO_INCREMENT FROM information_schema.TABLES '
                    'WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :name'), {'name': name}).scalar_one_or_none(),
                'storage_engine': connection.execute(text(
                    'SELECT ENGINE FROM information_schema.TABLES '
                    'WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :name'), {'name': name}).scalar_one_or_none(),
            }
        views = {name: str(inspector.get_view_definition(name)) for name in
                 sorted(inspector.get_view_names())}
        return {'version': connection.execute(text('SELECT VERSION()')).scalar_one(),
                'table_count': len(tables), 'tables': tables, 'views': views}


def snapshot(include_sql=True, include_mongo=True):
    result = {'checked_at_utc': datetime.now(timezone.utc).isoformat()}
    if include_sql:
        result['mariadb'] = sql_snapshot()
    if include_mongo:
        db = mongo_db()
        result['mongodb'] = {'version': db.client.admin.command('buildInfo').get('version'),
                             **mongo_snapshot(db)}
        if set(result['mongodb']['collection_names']) != set(COLLECTIONS):
            raise RuntimeError('Unexpected MongoDB collection set; inspect before proceeding.')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sql-only', action='store_true')
    parser.add_argument('--mongo-only', action='store_true')
    args = parser.parse_args()
    if args.sql_only and args.mongo_only:
        parser.error('Select only one database filter.')
    result = snapshot(not args.mongo_only, not args.sql_only)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + '\n', encoding='utf-8')
    print(json.dumps({'sql_tables': result.get('mariadb', {}).get('table_count'),
                      'mongo_collections': len(result.get('mongodb', {}).get('collection_names', [])),
                      'output': args.output.name}))


if __name__ == '__main__':
    main()
