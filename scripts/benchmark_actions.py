"""Phase 4C isolated action benchmark. Execute inside the existing app container.

PowerShell: Get-Content scripts/benchmark_actions.py -Raw | docker compose exec -T app python -
Creates and removes only an exact UUID-named SQL database and MongoDB database.
"""
import argparse
import json
import math
import os
import random
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from time import perf_counter_ns
from uuid import uuid4

ROOT = Path.cwd() if __file__ == '<stdin>' else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import httpx
from sqlalchemy import create_engine, delete, insert, select, text, update
from sqlalchemy.orm import sessionmaker
from app.analytics import ABOVE_AVERAGE_CUSTOMERS, RANKED_SALES, initialize_views, sales_report
from app.auth import issue_token
from app.database import Base, engine
from app.models import Branch, BranchStock, Customer, Ingredient, MenuItem, RecipeComponent, User
from app.nosql import feedback_pipeline, mongo_db
import app.nosql as nosql
from app.schemas import CheckoutInput
from app.services.checkout import checkout
from app.services.feedback_insights import external_pipeline, yelp_insights
from app.services.forecast import USAGE_SQL, stock_forecast
from scripts.integrate_datasets import fingerprint

WARMUPS = 5
REPETITIONS = 30
TOTAL = WARMUPS + REPETITIONS
SERVER_CODE = '''import os
from time import perf_counter_ns
import uvicorn
from app.main import app
class TimingApp:
    def __init__(self, target): self.target = target
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or os.getenv("HF_BENCH_TIMING") != "1":
            return await self.target(scope, receive, send)
        started = perf_counter_ns()
        async def timed_send(message):
            if message["type"] == "http.response.start":
                duration = (perf_counter_ns() - started) / 1000000
                message = dict(message)
                message["headers"] = list(message.get("headers", [])) + [(b"server-timing", f"app;dur={duration:.3f}".encode())]
            await send(message)
        return await self.target(scope, receive, timed_send)
uvicorn.run(TimingApp(app), host="127.0.0.1", port=8765, log_level="critical", access_log=False)
'''


def utcnow():
    return datetime.now(timezone.utc)


def snapshot():
    with engine.connect() as conn:
        quote = conn.dialect.identifier_preparer.quote
        sql = {name: fingerprint(conn.execute(text('SELECT * FROM ' + quote(name))).mappings())
               for name in sorted(Base.metadata.tables)}
    db = mongo_db()
    mongo = {name: fingerprint(db[name].find({})) for name in ('reviews', 'profiles', 'external_examples')}
    return {'sql': sql, 'mongo': mongo}


def stats(values):
    ordered = sorted(values)
    return {'n': len(values), 'mean_ms': statistics.mean(values), 'median_ms': statistics.median(values),
            'p95_ms': ordered[math.ceil(.95 * len(values))-1], 'sample_stddev_ms': statistics.stdev(values),
            'min_ms': ordered[0], 'max_ms': ordered[-1]}


def measure(label, func, output):
    for i in range(WARMUPS):
        func(i)
    samples = []
    for i in range(WARMUPS, TOTAL):
        start = perf_counter_ns()
        func(i)
        samples.append((perf_counter_ns() - start) / 1_000_000)
    output[label] = {'scope': 'database_client', 'warmups': WARMUPS, 'samples_ms': samples, 'statistics': stats(samples)}


def api_measure(label, func, output):
    for i in range(WARMUPS):
        response = func(i)
        if not 200 <= response.status_code < 300:
            raise RuntimeError(f'{label} warm-up failed with HTTP {response.status_code}')
    http_samples, backend_samples = [], []
    for i in range(WARMUPS, TOTAL):
        start = perf_counter_ns()
        response = func(i)
        http_samples.append((perf_counter_ns() - start) / 1_000_000)
        if not 200 <= response.status_code < 300:
            raise RuntimeError(f'{label} measured request failed with HTTP {response.status_code}')
        header = response.headers.get('Server-Timing', '')
        match = re.fullmatch(r'app;dur=(\d+(?:\.\d+)?)', header)
        if not match:
            raise RuntimeError('Backend timing header unavailable')
        backend_samples.append(float(match.group(1)))
    output[label] = {'scope': 'real_loopback_http', 'warmups': WARMUPS,
                     'http_samples_ms': http_samples, 'backend_samples_ms': backend_samples,
                     'http_statistics': stats(http_samples), 'backend_statistics': stats(backend_samples)}


def setup_test_data(test_engine, db):
    Base.metadata.create_all(test_engine)
    initialize_views(test_engine)
    factory = sessionmaker(bind=test_engine, expire_on_commit=False)
    with factory.begin() as session:
        session.add_all([
            Branch(id=1, name='Benchmark Branch', address='Fictional benchmark address'),
            Customer(id=1, name='Benchmark Customer', email='customer@benchmark.invalid', points=0),
            User(id=1, email='staff@benchmark.invalid', password_hash='benchmark-only-unusable-hash', role='staff'),
            Ingredient(id=1, name='Benchmark Rice', unit='g'),
            MenuItem(id=1, name='Benchmark Meal', price=Decimal('5.00')),
        ])
        session.flush()
        session.add_all([
            BranchStock(branch_id=1, ingredient_id=1, quantity=Decimal('10000.000'), reorder_level=Decimal('10.000')),
            RecipeComponent(menu_item_id=1, ingredient_id=1, quantity=Decimal('2.000')),
        ])
        session.add_all([Ingredient(id=1000+i, name=f'Disposable {i}', unit='g') for i in range(TOTAL)])
    original = nosql.mongo_db
    try:
        nosql.mongo_db = lambda: db
        nosql.initialize_mongo()
    finally:
        nosql.mongo_db = original
    db.profiles.insert_one({'customer_id': 1, 'dietary_preferences': [], 'favourite_tags': []})
    db.profiles.insert_many([{'customer_id': 20000+i, 'dietary_preferences': [], 'favourite_tags': []}
                             for i in range(TOTAL)])
    # Genuine Yelp examples are copied to the isolated external collection; no source update.
    yelp = list(mongo_db().external_examples.find({}))
    if len(yelp) != 1000:
        raise RuntimeError('Expected 1,000 external Yelp examples')
    db.external_examples.insert_many(yelp)
    order_ids = []
    for i in range(2*TOTAL):
        payload = CheckoutInput(request_key=f'perf-fixture-{i:04}', branch_id=1, customer_id=1,
                                lines=[{'menu_item_id': 1, 'quantity': 1}])
        with factory() as session:
            result = checkout(session, payload, 1,
                              created_at=(utcnow()-timedelta(days=1+i%7)).replace(tzinfo=None))
            order_ids.append(result['order_id'])
    db.reviews.insert_many([{'order_id': oid, 'customer_id': 1, 'branch_id': 1,
                             'rating': 2 if i % 3 == 0 else 5,
                             'text': 'Benchmark meal and service review', 'tags': ['food'],
                             'created_at': utcnow(), 'replies': [], 'source': 'synthetic_purchase'}
                            for i, oid in enumerate(order_ids)])
    return factory, order_ids, len(yelp)


def direct_operations(factory, db, order_ids, output):
    created = []
    def sql_create(i):
        with factory.begin() as s:
            obj = Ingredient(name=f'Created benchmark ingredient {i}', unit='g')
            s.add(obj); s.flush(); created.append(obj.id)
    def sql_read(i):
        with factory() as s:
            assert s.get(Ingredient, 1).id == 1
    def sql_update(i):
        with factory.begin() as s:
            assert s.execute(update(Ingredient).where(Ingredient.id == 1)
                             .values(name=f'Benchmark Rice {i}')).rowcount == 1
    def sql_delete(i):
        with factory.begin() as s:
            assert s.execute(delete(Ingredient).where(Ingredient.id == 1000+i)).rowcount == 1
    measure('mariadb_create', sql_create, output)
    measure('mariadb_read', sql_read, output)
    measure('mariadb_update', sql_update, output)
    measure('mariadb_delete', sql_delete, output)

    def sql_checkout(i):
        payload = CheckoutInput(request_key=f'perf-direct-checkout-{i:04}', branch_id=1,
                                customer_id=1, lines=[{'menu_item_id': 1, 'quantity': 1}])
        with factory() as s:
            assert checkout(s, payload, 1)['order_id'] > 0
    measure('mariadb_checkout', sql_checkout, output)
    def sales(i):
        with factory() as s:
            assert sales_report(s)['branches']
    measure('mariadb_sales_analytics', sales, output)
    def forecast(i):
        with factory() as s:
            assert stock_forecast(s, branch_id=1)['items']
    measure('mariadb_inventory_forecast', forecast, output)

    def mongo_create(i):
        assert db.profiles.insert_one({'customer_id': 10000+i, 'dietary_preferences': [],
                                       'favourite_tags': []}).inserted_id
    def mongo_read(i):
        assert db.profiles.find_one({'customer_id': 1}) is not None
    def mongo_update(i):
        assert db.profiles.update_one({'customer_id': 1}, {'$set': {'updated_at': utcnow()}}).matched_count == 1
    def mongo_delete(i):
        assert db.profiles.delete_one({'customer_id': 20000+i}).deleted_count == 1
    for label, func in [('mongodb_create', mongo_create), ('mongodb_read', mongo_read),
                        ('mongodb_update', mongo_update), ('mongodb_delete', mongo_delete)]:
        measure(label, func, output)
    def reply(i):
        result = db.reviews.update_one({'order_id': order_ids[i], 'replies.19': {'$exists': False}},
            {'$push': {'replies': {'manager_user_id': 1, 'text': 'Benchmark reply', 'created_at': utcnow()}}})
        assert result.modified_count == 1
    measure('mongodb_embedded_reply', reply, output)
    def feedback(i):
        assert next(iter(db.reviews.aggregate(feedback_pipeline({}))))['total'][0]['count'] == len(order_ids)
    def yelp(i):
        assert yelp_insights(db, {})['total'] == 1000
    measure('mongodb_feedback_aggregation', feedback, output)
    measure('mongodb_yelp_sentiment_themes', yelp, output)


def test_integrity(test_engine, db):
    with test_engine.connect() as conn:
        counts = {name: conn.execute(text(f'SELECT COUNT(*) FROM `{name}`')).scalar_one() for name in
                  ('orders', 'order_lines', 'stock_movements', 'loyalty_transactions')}
        stock = conn.execute(text('SELECT quantity FROM branch_stock WHERE branch_id=1 AND ingredient_id=1')).scalar_one()
        points = conn.execute(text('SELECT points FROM customers WHERE id=1')).scalar_one()
    replied = db.reviews.count_documents({'replies.0': {'$exists': True}})
    result = {'sql_counts': counts, 'stock_quantity': str(stock), 'customer_points': points,
              'replied_reviews': replied, 'review_count': db.reviews.count_documents({}),
              'yelp_count': db.external_examples.count_documents({})}
    assert all(count == 140 for count in counts.values())
    assert stock == Decimal('9720.000') and points == 700
    assert replied == 70 and result['review_count'] == 70 and result['yelp_count'] == 1000
    return result


def server_evidence(factory, db):
    sql_queries = {
        'sales_ranked': (RANKED_SALES, {}),
        'sales_items': ('SELECT * FROM v_item_sales ORDER BY gross_sales DESC', {}),
        'sales_above_average': (ABOVE_AVERAGE_CUSTOMERS, {}),
        'inventory_forecast': (USAGE_SQL, {'start': (utcnow()-timedelta(days=28)).replace(tzinfo=None),
                                          'end': utcnow().replace(tzinfo=None), 'branch_id': 1}),
        'crud_read': ('SELECT * FROM ingredients WHERE id = 1', {}),
    }
    sql_evidence = {}
    with factory() as s:
        for name, (query, params) in sql_queries.items():
            try:
                explain = s.execute(text('EXPLAIN ' + query), params).mappings().all()
                analysed = s.execute(text('ANALYZE FORMAT=JSON ' + query), params).scalar_one()
                sql_evidence[name] = {'explain': [dict(row) for row in explain],
                                      'analyze_format_json': json.loads(analysed)}
            except Exception as exc:
                s.rollback()
                sql_evidence[name] = {'unavailable_reason': type(exc).__name__}
    mongo_evidence = {}
    for name, collection, pipeline in [
        ('feedback', db.reviews, feedback_pipeline({})),
        ('yelp_sentiment_themes', db.external_examples, external_pipeline()),
    ]:
        try:
            mongo_evidence[name] = db.command('explain', {'aggregate': collection.name,
                'pipeline': pipeline, 'cursor': {}}, verbosity='executionStats')
        except Exception as exc:
            mongo_evidence[name] = {'unavailable_reason': type(exc).__name__}
    return {'mariadb': sql_evidence, 'mongodb': mongo_evidence,
            'write_operation_server_time': {'value': None, 'reason': 'No per-statement server timing exposed for measured CRUD/checkout writes'}}


def api_operations(factory, order_ids, output, test_url, mongo_name):
    env = dict(os.environ)
    env.update({'DATABASE_URL': test_url.render_as_string(hide_password=False),
                'MONGO_DATABASE': mongo_name, 'HF_BENCH_TIMING': '1'})
    server = subprocess.Popen([sys.executable, '-c', SERVER_CODE], cwd=ROOT, env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url='http://127.0.0.1:8765', timeout=30.0) as client:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if server.poll() is not None:
                    raise RuntimeError('Isolated API server exited during startup')
                try:
                    health = client.get('/api/health').json()
                    if health.get('sql') == 'connected' and health.get('mongo') == 'connected':
                        break
                except (httpx.HTTPError, ValueError):
                    pass
                time.sleep(.2)
            else:
                raise RuntimeError('Isolated API server did not become healthy')
            with factory() as s:
                token = issue_token(s.get(User, 1))
            client.headers['Authorization'] = 'Bearer ' + token
            api_measure('api_sales_analytics', lambda i: client.get('/api/analytics/sql'), output)
            api_measure('api_inventory_forecast', lambda i: client.get('/api/analytics/stock-forecast?branch_id=1'), output)
            api_measure('api_feedback_aggregation', lambda i: client.get('/api/analytics/mongo'), output)
            api_measure('api_yelp_sentiment_themes', lambda i: client.get('/api/analytics/yelp'), output)
            def order_request(i):
                return client.post('/api/orders', json={'request_key': f'perf-api-checkout-{i:04}',
                    'branch_id': 1, 'customer_id': 1, 'lines': [{'menu_item_id': 1, 'quantity': 1}],
                    'redeem_points': 0})
            api_measure('api_checkout', order_request, output)
            api_measure('api_embedded_reply', lambda i: client.post(
                f'/api/reviews/{order_ids[TOTAL+i]}/replies', json={'text': 'Benchmark API reply'}), output)
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill(); server.wait(timeout=10)


def main():
    if engine.dialect.name not in ('mysql', 'mariadb'):
        raise RuntimeError('MariaDB required')
    parser = argparse.ArgumentParser()
    parser.add_argument('--database-name', required=True)
    args = parser.parse_args()
    name = args.database_name
    assert re.fullmatch(r'hf_perf_[0-9a-f]{12}', name)
    test_url = engine.url.set(database=name)
    source_db = mongo_db()
    assert name not in source_db.client.list_database_names()
    with engine.connect() as conn:
        assert conn.execute(text('SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=:name'),
                            {'name': name}).scalar_one() == 1
    before = snapshot()
    report = {'started_at_utc': utcnow().isoformat(), 'phase4a_baseline': 'database/documentation/system_configuration.json',
              'isolated_database_id': name, 'warmups': WARMUPS, 'repetitions': REPETITIONS,
              'p95_method': 'nearest rank ceil(0.95*n), one-based', 'stddev_method': 'sample n-1',
              'api_backend_method': 'temporary ASGI wrapper from request entry to response start, enabled only by HF_BENCH_TIMING=1',
              'http_method': 'httpx persistent loopback connection, request through complete response body',
              'database_client_method': 'perf_counter around existing service or direct driver call and result materialization',
              'operational_before': before, 'operations': {}, 'server_execution_evidence': {}}
    sql_created = True
    mongo_created = False
    test_engine = None
    try:
        test_engine = create_engine(test_url, pool_pre_ping=True)
        test_db = source_db.client[name]
        mongo_created = True
        factory, order_ids, yelp_count = setup_test_data(test_engine, test_db)
        report['fixture'] = {'seed': 'deterministic sequential IDs and 70 checkout fixtures',
                             'synthetic_review_count': len(order_ids), 'real_yelp_copied_count': yelp_count,
                             'synthetic_source': 'dedicated benchmark databases only'}
        direct_operations(factory, test_db, order_ids, report['operations'])
        api_operations(factory, order_ids, report['operations'], test_url, name)
        report['test_integrity'] = test_integrity(test_engine, test_db)
        report['server_execution_evidence'] = server_evidence(factory, test_db)
        with test_engine.connect() as conn:
            maria_version = conn.exec_driver_sql('SELECT VERSION()').scalar_one()
        report['database_versions'] = {'mariadb': maria_version,
                                       'mongodb': source_db.client.server_info()['version']}
    finally:
        if test_engine is not None:
            test_engine.dispose()
        try:
            if mongo_created:
                source_db.client.drop_database(name)
        finally:
            if sql_created:
                with engine.connect().execution_options(isolation_level='AUTOCOMMIT') as conn:
                    conn.exec_driver_sql(f'DROP DATABASE `{name}`')
    with engine.connect() as conn:
        sql_absent = conn.execute(text('SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=:name'),
                                  {'name': name}).scalar_one() == 0
    mongo_absent = name not in source_db.client.list_database_names()
    after = snapshot()
    report['cleanup'] = {'sql_database_absent': sql_absent, 'mongo_database_absent': mongo_absent}
    report['operational_after'] = after
    report['operational_preserved'] = before == after
    report['completed_at_utc'] = utcnow().isoformat()
    if not (sql_absent and mongo_absent and report['operational_preserved']):
        raise RuntimeError('Cleanup or operational preservation check failed')
    target = ROOT/'evidence'/f"phase4c_raw_{name}.json"
    target.write_text(json.dumps(report, indent=2, default=str)+'\n', encoding='utf-8')
    print(json.dumps({'evidence': str(target), 'operations': len(report['operations']),
                      'preserved': report['operational_preserved'], 'cleanup': report['cleanup']}))


if __name__ == '__main__':
    main()
