"""Confirm the unchanged default app still uses local MongoDB after Atlas testing."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy import select

from app.auth import issue_token
from app.config import MONGO_URI
from app.database import SessionLocal
from app.models import User


def main(output):
    with SessionLocal() as session:
        staff = session.scalar(select(User).where(User.role == 'staff', User.active == True).limit(1))
        token = issue_token(staff)
    with httpx.Client(base_url='http://127.0.0.1:8000', timeout=15) as api:
        health = api.get('/api/health')
        reviews = api.get('/api/reviews?paged=true', headers={'Authorization': 'Bearer ' + token})
    observed = {'local_uri_selected': MONGO_URI.startswith('mongodb://mongo:27017'),
                'health_http': health.status_code, 'sql': health.json().get('sql'),
                'mongo': health.json().get('mongo'), 'reviews_http': reviews.status_code,
                'reviews_total': reviews.json().get('total')}
    passed = (observed == {'local_uri_selected': True, 'health_http': 200,
                           'sql': 'connected', 'mongo': 'connected',
                           'reviews_http': 200, 'reviews_total': 40})
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({'checked_at_utc': datetime.now(timezone.utc).isoformat(),
                                  'observed': observed, 'passed': passed}, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'passed': passed, 'reviews_total': observed['reviews_total']}))
    return 0 if passed else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(main(args.output))
