"""Read-only live HTTP checks for schema-dependent staff analytics."""
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

import httpx
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.auth import issue_token
from app.database import SessionLocal
from app.models import User


def main():
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.role == 'staff', User.active.is_(True)))
        assert user is not None, 'An active Staff identity is required'
        token = issue_token(user)
    headers = {'Authorization': 'Bearer '+token}
    results = {}
    with httpx.Client(base_url='http://127.0.0.1:8000', timeout=30.0) as client:
        for key, path in [('forecast', '/api/analytics/stock-forecast'),
                          ('feedback', '/api/analytics/mongo'),
                          ('yelp', '/api/analytics/yelp')]:
            response = client.get(path, headers=headers)
            assert response.status_code == 200, f'{key} returned HTTP {response.status_code}'
            body = response.json()
            if key == 'forecast':
                assert isinstance(body['items'], list)
                results[key] = {'status': 200, 'items':len(body['items'])}
            elif key == 'feedback':
                assert isinstance(body['sentiments'], list)
                results[key] = {'status': 200, 'reviews':body['total_reviews']}
            else:
                assert body['total'] == 1000 and body['evaluated'] == 1000
                results[key] = {'status': 200, 'source_rows':body['total'],
                                'evaluated':body['evaluated']}
    report = {'checked_at':datetime.now(timezone.utc).isoformat(),
              'method':'Read-only HTTP requests; short-lived token held only in memory',
              'results':results}
    output = Path('database/documentation/phase3-workflow-smoke.json')
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
