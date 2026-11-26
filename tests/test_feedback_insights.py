import os
import re
from collections import Counter
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.feedback_insights import THEMES, external_pipeline, yelp_insights
from app.services.sentiment import METHOD


def test_external_access_and_filter_validation(client, monkeypatch):
    import app.routes as routes
    calls = []
    monkeypatch.setattr(routes, 'mongo_db', lambda: None)
    monkeypatch.setattr(routes, 'yelp_insights', lambda db, query, **filters: calls.append((query, filters)) or {'total': 0})
    assert client.get('/api/analytics/yelp').status_code == 401
    for email, status in [('buyer@example.test', 403), ('staff@example.test', 200), ('admin@example.test', 200)]:
        token = client.post('/api/auth/login', json={'email': email, 'password': 'TestPass123!'}).json()['access_token']
        headers = {'Authorization': 'Bearer '+token}
        assert client.get('/api/analytics/yelp?theme=value&predicted=neutral', headers=headers).status_code == status
    assert len(calls) == 2
    for query in ['theme=unknown', 'predicted=wrong', 'expected=neutral', 'outcome=wrong', 'limit=101', 'offset=-1', 'text='+'a'*101, 'start_date=2026-11-02&end_date=2026-11-01']:
        assert client.get('/api/analytics/yelp?'+query, headers=headers).status_code == 422


@pytest.mark.integration
def test_real_mongo_themes_metrics_filters_and_empty_results():
    if os.getenv('RUN_FEEDBACK_INTEGRATION') != '1':
        pytest.skip('Opt-in isolated MongoDB collection test')
    from app.nosql import mongo_db
    db = mongo_db()
    names = ['test_feedback_'+uuid4().hex for _ in range(2)]
    external, operational = [db[name] for name in names]
    texts = ['FOOD food, friendly staff; cheap portions.', 'Waiting; dirty table, tiny portion.',
             'Breakfast was fine.', 'Clean and fast service.', 'Worth the price.']
    predictions = ['positive', 'negative', 'neutral', None, 'positive']
    rows = [dict(source='UCI_YELP', source_row=i+1, text=text, sentiment=i % 2,
                 **({'prediction': {'label': predictions[i], 'method': METHOD}} if predictions[i] else {}))
            for i, text in enumerate(texts)]
    try:
        external.insert_many(rows)
        operational.insert_many([{'text': text, 'branch_id': 1, 'source': 'synthetic_purchase'} for text in texts])
        source = SimpleNamespace(external_examples=external, reviews=operational)
        report = yelp_insights(source, {}, limit=2)
        reference = Counter(key for text in texts for key, pattern in THEMES.items() if re.search(pattern, text, re.I))
        assert {row['_id']: row['count'] for row in report['themes']} == reference
        assert report['themes'] == report['operational']['themes']
        assert reference['food_quality'] == 1  # repeated word counted once
        assert report['evaluated'] == 4 and report['metrics']['accuracy'] == 0
        assert report['metrics']['neutral_prediction_rate'] == .25
        assert [r['source_row'] for r in report['items']] == [1, 2]
        page = yelp_insights(source, {}, offset=2, limit=2)
        assert page['metrics'] == report['metrics'] and page['total'] == 5
        assert [r['source_row'] for r in page['items']] == [3, 4]
        filtered = yelp_insights(source, {'branch_id': 999}, theme='value', predicted='positive', expected='negative', outcome='incorrect')
        assert filtered['total'] == 2 and filtered['operational']['total'] == 0
        assert all(r['outcome'] == 'incorrect' and 'value' in r['themes'] for r in filtered['items'])
        assert yelp_insights(source, {}, text='.*')['total'] == 0  # literal, not regex injection
        missing = yelp_insights(source, {}, outcome='unanalysed')
        assert missing['total'] == 1 and missing['metrics'] is None
        empty = yelp_insights(source, {}, text='absent word')
        assert empty['total'] == 0 and empty['metrics'] is None and empty['items'] == []
        assert external.count_documents({}) == 5
    finally:
        for name in names:
            db.drop_collection(name)
