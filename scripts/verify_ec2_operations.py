"""Small production read/API check and SQL CRUD in a connection-private temp table."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import inspect, select

from app.auth import issue_token
from app.database import SessionLocal, engine
from app.models import User


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    args = parser.parse_args()
    checks = []
    def check(name, passed):
        checks.append({'check': name, 'passed': bool(passed)})
    with SessionLocal() as session:
        accounts = list(session.scalars(select(User).where(User.active == True)))
        tokens = {role: issue_token(next(row for row in accounts if row.role == role))
                  for role in ('admin', 'staff', 'customer')}
    with httpx.Client(base_url=args.base_url, timeout=30) as api:
        check('private_readiness_200', api.get('/api/ready').status_code == 200)
        check('anonymous_accounts_denied', api.get('/api/accounts').status_code == 401)
        for path in ('/docs', '/redoc', '/openapi.json'):
            check('production_' + path.strip('/').replace('.', '_') + '_disabled', api.get(path).status_code == 404)
        for role in ('admin', 'staff', 'customer'):
            headers = {'Authorization': 'Bearer ' + tokens[role]}
            check(role + '_identity', api.get('/api/auth/me', headers=headers).json().get('role') == role)
            check(role + '_orders', api.get('/api/orders?paged=true', headers=headers).status_code == 200)
            check(role + '_sales_permissions', api.get('/api/analytics/sql', headers=headers).status_code == (403 if role == 'customer' else 200))
            check(role + '_forecast_permissions', api.get('/api/analytics/stock-forecast', headers=headers).status_code == (403 if role == 'customer' else 200))
        invalid = '!' + tokens['admin'][1:]
        check('invalid_token_rejected', api.get('/api/auth/me', headers={'Authorization': 'Bearer ' + invalid}).status_code == 401)
    name = 'hf_phase7d_crud_' + uuid4().hex
    with engine.connect() as connection:
        inspector = inspect(connection)
        check('fourteen_relational_tables', len(inspector.get_table_names()) == 14)
        views = inspector.get_view_names()
        check('two_views', len(views) == 2)
        for view in views:
            quote = connection.dialect.identifier_preparer.quote
            check('view_' + view + '_executable', connection.exec_driver_sql('SELECT COUNT(*) FROM ' + quote(view)).scalar_one() >= 0)
        try:
            connection.exec_driver_sql(f'CREATE TEMPORARY TABLE `{name}` (id INT PRIMARY KEY, value INT NOT NULL) ENGINE=InnoDB')
            connection.exec_driver_sql(f'INSERT INTO `{name}` VALUES (1, 10)')
            check('sql_temp_create_read', connection.exec_driver_sql(f'SELECT value FROM `{name}` WHERE id=1').scalar_one() == 10)
            connection.exec_driver_sql(f'UPDATE `{name}` SET value=20 WHERE id=1')
            check('sql_temp_update', connection.exec_driver_sql(f'SELECT value FROM `{name}` WHERE id=1').scalar_one() == 20)
            connection.exec_driver_sql(f'DELETE FROM `{name}` WHERE id=1')
            check('sql_temp_delete', connection.exec_driver_sql(f'SELECT COUNT(*) FROM `{name}`').scalar_one() == 0)
        finally:
            connection.exec_driver_sql(f'DROP TEMPORARY TABLE IF EXISTS `{name}`')
            connection.rollback()
    result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'checks': checks,
              'scope': 'Read-only operational APIs; temporary connection-private SQL table only; no application records changed',
              'passed': all(row['passed'] for row in checks)}
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'passed': result['passed'], 'checks': len(checks),
                      'failed': [row['check'] for row in checks if not row['passed']]}))
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
