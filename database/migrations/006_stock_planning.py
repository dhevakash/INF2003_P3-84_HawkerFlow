"""Add reorder levels and safe delivery retries without rewriting historical records."""
import argparse
import hashlib
import json
import os
import re

from sqlalchemy import create_engine, inspect, text

ADDITIONS = {
    'branch_stock': {'reorder_level': 'DECIMAL(14,3) NOT NULL DEFAULT 0'},
    'stock_receipts': {
        'reference': "VARCHAR(100) NOT NULL DEFAULT ''",
        'request_key': 'VARCHAR(80) NULL',
        'request_hash': 'VARCHAR(64) NULL',
        'balance_after': 'DECIMAL(14,3) NULL',
    },
}


def snapshot(connection, columns):
    result = {}
    quote = connection.dialect.identifier_preparer.quote
    for table, names in columns.items():
        rows = sorted(json.dumps(dict(row), default=str, sort_keys=True) for row in connection.exec_driver_sql(
            'SELECT '+','.join(quote(name) for name in names)+' FROM '+quote(table)).mappings())
        result[table] = {'count': len(rows), 'sha256': hashlib.sha256('\n'.join(rows).encode()).hexdigest()}
    return result


def upgrade(engine, database, *, allow_live=False):
    if engine.dialect.name not in {'mysql', 'mariadb'} or engine.url.database != database:
        raise ValueError('An explicit matching MariaDB database is required.')
    if not allow_live and not re.fullmatch(r'hawkerflow_[a-zA-Z0-9_]+_test', database):
        raise ValueError('Use a dedicated hawkerflow_*_test database or explicit --allow-live.')
    lock = 'hf_stock_planning_'+hashlib.sha256(database.encode()).hexdigest()[:24]
    with engine.connect() as connection:
        if connection.execute(text('SELECT GET_LOCK(:name, 10)'), {'name': lock}).scalar_one() != 1:
            raise RuntimeError('Another stock planning migration is running.')
        connection.commit()
        try:
            inspector = inspect(connection)
            original_columns = {name: [c['name'] for c in inspector.get_columns(name)]
                                for name in inspector.get_table_names()}
            before = snapshot(connection, original_columns)
            changed = False
            for table, additions in ADDITIONS.items():
                existing = {c['name']: c for c in inspect(connection).get_columns(table)}
                for name, ddl in additions.items():
                    if name in existing:
                        actual = existing[name]
                        expected_type = ddl.split()[0].lower()
                        if str(actual['type']).replace(' ', '').lower() != expected_type:
                            raise RuntimeError('Unfamiliar column type: '+table+'.'+name)
                        if actual['nullable'] != ('NOT NULL' not in ddl):
                            raise RuntimeError('Unfamiliar nullability: '+table+'.'+name)
                    else:
                        connection.exec_driver_sql('ALTER TABLE `'+table+'` ADD COLUMN `'+name+'` '+ddl)
                        connection.commit()
                        changed = True
            checks = {c['name']: c['sqltext'] for c in inspect(connection).get_check_constraints('branch_stock')}
            if 'ck_stock_reorder_level' not in checks:
                connection.exec_driver_sql('ALTER TABLE branch_stock ADD CONSTRAINT ck_stock_reorder_level CHECK (reorder_level >= 0)')
                connection.commit()
                changed = True
            elif re.sub(r'[\s`()]+', '', checks['ck_stock_reorder_level']).lower() != 'reorder_level>=0':
                raise RuntimeError('Unfamiliar reorder-level constraint.')
            uniques = inspect(connection).get_unique_constraints('stock_receipts')
            if not any(c['column_names'] == ['request_key'] for c in uniques):
                connection.exec_driver_sql('ALTER TABLE stock_receipts ADD CONSTRAINT uq_stock_receipt_request UNIQUE (request_key)')
                connection.commit()
                changed = True
            if before != snapshot(connection, original_columns):
                raise RuntimeError('Existing records changed. Keep the app stopped and inspect the backup.')
            return {'status': 'applied' if changed else 'already_applied',
                    'all_existing_rows_preserved': True, 'tables_checked': len(before)}
        finally:
            connection.rollback()
            try:
                released = connection.execute(text('SELECT RELEASE_LOCK(:name)'), {'name': lock}).scalar_one()
                connection.commit()
                if released != 1:
                    raise RuntimeError('The migration lock could not be released.')
            except Exception:
                connection.invalidate()
                raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    parser.add_argument('--allow-live', action='store_true')
    args = parser.parse_args()
    url = os.getenv('STOCK_PLANNING_DATABASE_URL')
    if not url:
        parser.error('Set STOCK_PLANNING_DATABASE_URL explicitly.')
    engine = create_engine(url, pool_pre_ping=True)
    try:
        print(json.dumps(upgrade(engine, args.database, allow_live=args.allow_live), indent=2))
    finally:
        engine.dispose()
