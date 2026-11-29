"""Exercise the isolated Atlas app without retaining test data or secrets.

Run inside the opt-in Atlas app container after its HTTP server is ready.
Evidence contains counts, statuses, and assertions only; never tokens or text.
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import select

from app.auth import issue_token
from app.database import SessionLocal
from app.models import Order, User
from app.nosql import mongo_db
from scripts.migrate_mongo_atlas import fingerprint


def main(output, base_url='http://127.0.0.1:8000'):
    db = mongo_db()
    names = ('reviews', 'profiles', 'external_examples')
    before = {name: {'count': db[name].count_documents({}),
                     'fingerprint_sha256': fingerprint(list(db[name].find({})))} for name in names}
    checks = []
    def check(name, actual, expected):
        passed = actual == expected
        checks.append({'check': name, 'observed': actual, 'expected': expected, 'passed': passed})
        return passed

    with SessionLocal() as session:
        users = list(session.scalars(select(User).where(User.active == True)))
        by_role = {role: next(u for u in users if u.role == role) for role in ('admin', 'staff')}
        orders = list(session.scalars(select(Order)))
        own = next((o for o in orders if o.customer_id is not None
                    and db.reviews.count_documents({'order_id': o.id}) == 0
                    and any(u.role == 'customer' and u.customer_id == o.customer_id for u in users)), None)
        if own is None:
            raise RuntimeError('No safe unreviewed purchase fixture available')
        customer = next(u for u in users if u.role == 'customer' and u.customer_id == own.customer_id)
        other = next(o for o in orders if o.customer_id != own.customer_id and o.customer_id is not None)
        by_role['customer'] = customer
        tokens = {role: {'Authorization': 'Bearer ' + issue_token(user)}
                  for role, user in by_role.items()}
        customer_id, own_id, other_id = own.customer_id, own.id, other.id

    probe_name = 'phase5c_fixture_' + uuid4().hex
    probe = db[probe_name]
    fixture_created = False
    summary = {'started_at_utc': datetime.now(timezone.utc).isoformat(),
               'target': 'isolated_atlas_app', 'before': before, 'checks': checks}
    try:
        with httpx.Client(base_url=base_url, timeout=35) as api:
            def get(path, role=None):
                return api.get(path, headers=tokens[role] if role else None)
            def mutation(method, path, role, body=None):
                return api.request(method, path, headers=tokens[role], json=body)

            health = get('/api/health')
            check('atlas_health_http', health.status_code, 200)
            check('atlas_sql_connected', health.json().get('sql'), 'connected')
            check('atlas_mongo_connected', health.json().get('mongo'), 'connected')
            check('anonymous_reviews_denied', get('/api/reviews').status_code, 401)

            own_reviews = get('/api/reviews?paged=true', 'customer')
            check('customer_feedback_status', own_reviews.status_code, 200)
            check('customer_feedback_nonempty', own_reviews.json().get('total', 0) > 0, True)
            check('customer_feedback_ownership', all(row.get('customer_id') == customer_id
                for row in own_reviews.json().get('items', [])), True)
            shared = get('/api/reviews/shared?paged=true', 'customer')
            check('shared_reviews_status', shared.status_code, 200)
            check('shared_reviews_count', shared.json().get('total'), before['reviews']['count'])
            check('shared_reviews_private_fields_absent', all(not {'customer_id', 'order_id', 'created_by_user_id'} & row.keys()
                for row in shared.json().get('items', [])), True)
            profile = get('/api/profiles/me', 'customer')
            check('customer_preferences_status', profile.status_code, 200)
            check('customer_preferences_owner', profile.json().get('customer_id'), customer_id)
            check('staff_preferences_denied', get('/api/profiles/me', 'staff').status_code, 403)
            check('admin_profiles_status', get('/api/profiles', 'admin').status_code, 200)

            for role in ('staff', 'admin'):
                operational = get('/api/analytics/mongo', role)
                check(role + '_operational_analytics_status', operational.status_code, 200)
                check(role + '_operational_review_count', operational.json().get('total_reviews'), before['reviews']['count'])
                check(role + '_operational_sentiment_total', sum(row['count'] for row in operational.json().get('sentiments', [])), before['reviews']['count'])
                external = get('/api/analytics/yelp', role)
                check(role + '_yelp_status', external.status_code, 200)
                result = external.json()
                check(role + '_yelp_total', result.get('total'), 1000)
                check(role + '_yelp_evaluated', result.get('evaluated'), 1000)
                check(role + '_confusion_total', sum(cell['count'] for cell in result.get('confusion', [])), 1000)
                check(role + '_theme_comparison_total', result.get('operational', {}).get('total'), before['reviews']['count'])
                check(role + '_metrics_present', result.get('metrics') is not None, True)
                if role == 'staff':
                    summary['analytics'] = {'distribution': result.get('distribution'), 'confusion': result.get('confusion'),
                                            'metrics': result.get('metrics'), 'themes': result.get('themes'),
                                            'operational_themes': result.get('operational', {}).get('themes')}
            check('customer_operational_analytics_denied', get('/api/analytics/mongo', 'customer').status_code, 403)
            check('customer_yelp_denied', get('/api/analytics/yelp', 'customer').status_code, 403)
            filtered = get('/api/analytics/yelp?expected=negative&predicted=positive&limit=10', 'staff')
            check('filtered_yelp_status', filtered.status_code, 200)
            check('filtered_yelp_count', filtered.json().get('total'), 94)
            check('filtered_yelp_items', all(x.get('expected') == 'negative' and x.get('predicted') == 'positive'
                for x in filtered.json().get('items', [])), True)
            theme = get('/api/analytics/yelp?theme=waiting_time&limit=10', 'admin')
            check('theme_filter_status', theme.status_code, 200)
            check('theme_filter_count', theme.json().get('total'), 57)
            check('theme_filter_items', all('waiting_time' in x.get('themes', [])
                for x in theme.json().get('items', [])), True)
            check('invalid_yelp_filter_rejected', get('/api/analytics/yelp?theme=unknown', 'staff').status_code, 422)

            wrong_body = {'order_id': other_id, 'rating': 5, 'text': 'Temporary Phase 5C fixture', 'tags': ['food']}
            check('other_customer_purchase_creation_denied', mutation('POST', '/api/reviews', 'customer', wrong_body).status_code, 404)
            check('other_customer_purchase_delete_denied', mutation('DELETE', f'/api/reviews/{other_id}', 'customer').status_code, 404)
            own_body = {**wrong_body, 'order_id': own_id}
            check('staff_review_creation_denied', mutation('POST', '/api/reviews', 'staff', own_body).status_code, 403)
            created = mutation('POST', '/api/reviews', 'customer', own_body)
            fixture_created = created.status_code == 201
            check('customer_review_create', created.status_code, 201)
            if fixture_created:
                check('created_review_owner', db.reviews.find_one({'order_id': own_id}).get('customer_id'), customer_id)
                check('created_review_sentiment', db.reviews.find_one({'order_id': own_id}).get('sentiment_analysis', {}).get('label') in ('positive', 'neutral', 'negative'), True)
                edited = mutation('PUT', f'/api/reviews/{own_id}', 'customer', {**own_body, 'text': 'Temporary updated Phase 5C fixture'})
                check('customer_review_update', edited.status_code, 200)
                reply = mutation('POST', f'/api/reviews/{own_id}/replies', 'staff', {'text': 'Temporary Phase 5C reply'})
                check('staff_business_reply', reply.status_code, 200)
                check('customer_reply_denied', mutation('POST', f'/api/reviews/{own_id}/replies', 'customer', {'text': 'No'}).status_code, 403)
                check('admin_reply_removal', mutation('DELETE', f'/api/reviews/{own_id}/replies/0', 'admin').status_code, 200)

            inserted = probe.insert_one({'phase': '5c', 'nonce': probe_name, 'value': 1})
            check('fixture_crud_create', inserted.acknowledged, True)
            check('fixture_crud_read', probe.find_one({'_id': inserted.inserted_id}).get('value'), 1)
            check('fixture_crud_update', probe.update_one({'_id': inserted.inserted_id}, {'$set': {'value': 2}}).modified_count, 1)
            check('fixture_crud_updated_read', probe.find_one({'_id': inserted.inserted_id}).get('value'), 2)
            check('fixture_crud_delete', probe.delete_one({'_id': inserted.inserted_id}).deleted_count, 1)
    finally:
        if fixture_created:
            with httpx.Client(base_url=base_url, timeout=35) as api:
                response = api.delete(f'/api/reviews/{own_id}', headers=tokens['customer'])
                check('temporary_api_review_cleanup', response.status_code, 200)
        probe.drop()
        check('temporary_collection_cleanup', probe_name not in db.list_collection_names(), True)
        after = {name: {'count': db[name].count_documents({}),
                        'fingerprint_sha256': fingerprint(list(db[name].find({})))} for name in names}
        summary['after'] = after
        check('atlas_application_data_preserved', after, before)
        summary['finished_at_utc'] = datetime.now(timezone.utc).isoformat()
        summary['passed'] = all(c['passed'] for c in checks)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(summary, indent=2, default=str) + '\n', encoding='utf-8')
    print(json.dumps({'passed': summary['passed'], 'checks': len(checks),
                      'failed': [c['check'] for c in checks if not c['passed']]}))
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    args = parser.parse_args()
    raise SystemExit(main(args.output, args.base_url))
