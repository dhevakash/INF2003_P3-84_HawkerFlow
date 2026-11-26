"""Check generic API behavior with an unreachable, non-secret MongoDB endpoint."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy import select

from app.auth import issue_token
from app.database import SessionLocal
from app.models import User


def main(output):
    with SessionLocal() as session:
        staff = session.scalar(select(User).where(User.role == 'staff', User.active == True).limit(1))
        token = issue_token(staff)
    with httpx.Client(base_url='http://127.0.0.1:8000', timeout=15) as api:
        health = api.get('/api/health')
        feedback = api.get('/api/reviews?paged=true', headers={'Authorization': 'Bearer ' + token})
        analytics = api.get('/api/analytics/yelp', headers={'Authorization': 'Bearer ' + token})
    expected_detail = 'MongoDB is unavailable. A completed SQL sale remains committed.'
    checks = {
        'health_status': health.status_code == 200,
        'mariadb_still_connected': health.json().get('sql') == 'connected',
        'mongo_unavailable': health.json().get('mongo') == 'unavailable',
        'feedback_returns_503': feedback.status_code == 503,
        'yelp_returns_503': analytics.status_code == 503,
        'feedback_message_is_generic': feedback.json().get('detail') == expected_detail,
        'yelp_message_is_generic': analytics.json().get('detail') == expected_detail,
    }
    result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'method': 'isolated app using unreachable loopback MongoDB endpoint; no Atlas traffic blocked',
              'observed': {'health_http': health.status_code, 'health_sql': health.json().get('sql'),
                           'health_mongo': health.json().get('mongo'), 'feedback_http': feedback.status_code,
                           'yelp_http': analytics.status_code},
              'checks': checks, 'passed': all(checks.values())}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'passed': result['passed'], 'checks': len(checks)}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(main(args.output))
