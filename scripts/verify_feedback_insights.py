"""Read-only live aggregation cross-check and record-preservation evidence."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.nosql import mongo_db
from app.services.feedback_insights import THEMES, yelp_insights
from app.services.external_sentiment import LABELS, PREDICTIONS
from app.services.sentiment import METHOD
from scripts.integrate_datasets import operational_snapshot, fingerprint


def snapshot(db):
    result = operational_snapshot(db)
    result['external_examples'] = fingerprint(db.external_examples.find({}))
    return result


def http_smoke():
    """Existing active identities; short-lived tokens stay in process memory."""
    import httpx
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.models import User
    from app.auth import issue_token
    roles = []
    with SessionLocal() as session, httpx.Client(base_url='http://127.0.0.1:8000') as client:
        assert client.get('/api/analytics/yelp').status_code == 401
        for role, status in [('staff', 200), ('admin', 200), ('customer', 403)]:
            user = session.scalar(select(User).where(User.role == role, User.active == True))
            assert user is not None, 'An active account for each supported role is required'
            headers = {'Authorization': 'Bearer '+issue_token(user)}
            response = client.get('/api/analytics/yelp', headers=headers)
            assert response.status_code == status
            roles.append({'role': role, 'status': status})
            if status == 200:
                assert response.json()['total'] == 1000
                for query, count in [('expected=negative&predicted=positive', 94), ('theme=waiting_time', 57)]:
                    selected = client.get('/api/analytics/yelp?'+query, headers=headers)
                    assert selected.status_code == 200 and selected.json()['total'] == count
                assert client.get('/api/analytics/mongo', headers=headers).status_code == 200
        asset = client.get('/static/app.js')
        assert asset.status_code == 200 and 'External Yelp review analytics' in asset.text
    return {'roles': roles, 'unauthenticated_status': 401, 'full_yelp_rows': 1000,
            'negative_truth_positive_prediction_rows': 94, 'waiting_time_rows': 57,
            'existing_feedback_status': 200, 'updated_asset_served': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--http', action='store_true', help='Also check the running local app with existing active identities')
    parser.add_argument('--output', type=Path, default=Path('database/documentation/feedback-insights-results.json'))
    args = parser.parse_args()
    db = mongo_db()
    before = json.loads(args.baseline.read_text()) if args.baseline else snapshot(db)
    rows = list(db.external_examples.find({'source': 'UCI_YELP'}))
    operational = list(db.reviews.find({}))
    result = yelp_insights(db, {})
    counts = Counter((LABELS[row['sentiment']], row.get('prediction', {}).get('label')
                      if row.get('prediction', {}).get('method') == METHOD else 'unanalysed') for row in rows)
    observed = {(cell['_id']['expected'], cell['_id']['predicted']): cell['count'] for cell in result['confusion']}
    assert observed == dict(counts)
    assert result['total'] == len(rows)
    checked = []
    for name, pattern in THEMES.items():
        expected = [row for row in rows if re.search(pattern, row['text'], re.I)]
        selected = yelp_insights(db, {}, theme=name, limit=100)
        assert selected['total'] == len(expected)
        assert all(re.search(pattern, row['text'], re.I) for row in selected['items'])
        op_count = sum(bool(re.search(pattern, row['text'], re.I)) for row in operational)
        assert next((r['count'] for r in result['operational']['themes'] if r['_id'] == name), 0) == op_count
        checked.append({'theme': name, 'yelp': len(expected), 'hawkerflow': op_count})
    for truth in LABELS:
        for prediction in PREDICTIONS:
            selected = yelp_insights(db, {}, expected=truth, predicted=prediction)
            assert selected['total'] == counts[truth, prediction]
            assert all(row['expected'] == truth and row['predicted'] == prediction for row in selected['items'])
    page_ids = []
    for offset in range(0, len(rows), 100):
        page = yelp_insights(db, {}, offset=offset, limit=100)
        assert page['metrics'] == result['metrics']
        page_ids.extend(row['source_row'] for row in page['items'])
    assert page_ids == sorted(row['source_row'] for row in rows)
    hashes_valid = all(row.get('prediction', {}).get('text_hash') == sha256(row['text'].encode()).hexdigest() for row in rows)
    http = http_smoke() if args.http else None
    after = snapshot(db)
    assert before == after, 'Records changed since baseline'
    report = {'checked_at': datetime.now(timezone.utc).isoformat(), 'mode': 'read-only live MongoDB aggregation',
              'total': result['total'], 'evaluated': result['evaluated'], 'metrics': result['metrics'],
              'distribution': result['distribution'], 'ground_truth': result['ground_truth'],
              'confusion': result['confusion'], 'outcomes': result['outcomes'],
              'theme_comparison': checked, 'operational_sources': result['operational']['sources'],
              'operational_total': result['operational']['total'], 'rules': THEMES,
              'verification': {'theme_rules_match_independent_python': True, 'six_confusion_filters_match': True,
                               'pagination_complete': True, 'stored_prediction_hashes_match_text': hashes_valid,
                               'records_unchanged': True, 'baseline_supplied': bool(args.baseline)},
              'before': before, 'after': after}
    if http is not None:
        report['http_smoke'] = http
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({key: report[key] for key in ['total', 'evaluated', 'metrics', 'theme_comparison', 'verification']}))


if __name__ == '__main__':
    main()
