"""Phase 5D matched MongoDB benchmark; run with the opt-in Atlas Compose override.

Only UUID-named collections in hawkerflow_current are mutated. No URI or document
content is included in evidence. The default application remains local.
"""
import argparse
import json
import math
import os
import platform
import random
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter_ns
from types import SimpleNamespace
from uuid import uuid4

import httpx
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from sqlalchemy import select

from app.auth import issue_token
from app.config import MONGO_DATABASE, MONGO_URI
from app.database import SessionLocal
from app.models import User
from app.nosql import feedback_pipeline
from app.services.feedback_insights import external_pipeline, operational_theme_pipeline, yelp_insights
from scripts.benchmark import SEED, TAGS, BATCH, resources, summary
from scripts.benchmark_actions import SERVER_CODE
from scripts.migrate_mongo_atlas import fingerprint

WARMUPS = 5
REPETITIONS = 30
TOTAL = WARMUPS + REPETITIONS
CAP_BYTES = 512 * 1024 * 1024
COLLECTIONS = ('reviews', 'profiles', 'external_examples')
LOCAL_URI = 'mongodb://mongo:27017'


def now():
    return datetime.now(timezone.utc).isoformat()


def clients():
    return {
        'local': MongoClient(LOCAL_URI, serverSelectionTimeoutMS=8000, tz_aware=True),
        'atlas': MongoClient(MONGO_URI, serverSelectionTimeoutMS=8000, tz_aware=True),
    }


def safe_command(db, command):
    try:
        return db.command(command), None
    except Exception as exc:
        return None, type(exc).__name__


def db_storage(db):
    value, error = safe_command(db, 'dbStats')
    if value is None:
        return {'available': False, 'unavailable_reason': error}
    fields = ('dataSize', 'storageSize', 'indexSize', 'totalSize', 'collections', 'objects')
    return {'available': True, **{key: value.get(key) for key in fields},
            'storage_plus_index_bytes': (value.get('storageSize') or 0) + (value.get('indexSize') or 0)}


def collection_storage(db, name):
    value, error = safe_command(db, {'collStats': name, 'scale': 1})
    if value is None:
        return {'available': False, 'unavailable_reason': error}
    return {'available': True, **{key: value.get(key) for key in
            ('count', 'size', 'storageSize', 'totalIndexSize', 'indexSizes')}}


def operational_snapshot(db):
    return {name: {'count': db[name].count_documents({}),
                   'fingerprint_sha256': fingerprint(list(db[name].find({})))} for name in COLLECTIONS}


def configuration(db_map):
    result = {'timestamp_utc': now(), 'client': {'python': sys.version.split()[0],
              'pymongo': __import__('pymongo').version, 'platform': platform.platform(),
              'container': resources(), 'same_process_for_both_targets': True},
              'atlas_tier_region': {'tier': 'Free/M0', 'provider': 'AWS', 'region': 'ap-southeast-1',
                                    'source': 'user-supplied Phase 5A cluster configuration',
                                    'storage_allowance_bytes': CAP_BYTES}, 'targets': {}}
    for label, db in db_map.items():
        client = db.client
        build, build_error = safe_command(db, 'buildInfo')
        status, status_error = safe_command(db, 'serverStatus')
        hello, hello_error = safe_command(db, 'hello')
        explain, explain_error = safe_command(db, {'explain': {'find': 'reviews',
            'filter': {}, 'limit': 1}, 'verbosity': 'executionStats'})
        result['targets'][label] = {
            'version': build.get('version') if build else None,
            'version_unavailable_reason': build_error,
            'storage_engine': (status or {}).get('storageEngine', {}).get('name'),
            'storage_engine_unavailable_reason': status_error if status is None else None,
            'replica_set_reported': bool((hello or {}).get('setName')) if hello else None,
            'hello_unavailable_reason': hello_error,
            'database_storage': db_storage(db),
            'application_collections': {name: collection_storage(db, name) for name in COLLECTIONS},
            'server_status_available': status is not None,
            'explain_execution_stats_available': explain is not None,
            'explain_unavailable_reason': explain_error,
        }
    return result


def measure_pair(label, functions, observations, validator=None):
    for i in range(WARMUPS):
        for target in ('local', 'atlas') if i % 2 == 0 else ('atlas', 'local'):
            value = functions[target](i)
            if validator and not validator(value):
                raise AssertionError(label + ' warm-up result mismatch')
    samples = {'local': [], 'atlas': []}
    for i in range(REPETITIONS):
        idx = WARMUPS + i
        for target in ('local', 'atlas') if i % 2 == 0 else ('atlas', 'local'):
            started = perf_counter_ns()
            value = functions[target](idx)
            samples[target].append((perf_counter_ns() - started) / 1_000_000)
            if validator and not validator(value):
                raise AssertionError(label + ' measured result mismatch')
    observations[label] = {'scope': 'client_observed_database', 'warmups': WARMUPS,
                           'samples_ms': samples,
                           'statistics': {key: summary(value) for key, value in samples.items()}}


def api_server(port, atlas):
    env = os.environ.copy()
    env['HF_BENCH_TIMING'] = '1'
    env['HF_BENCH_PORT'] = str(port)
    if not atlas:
        env['MONGO_URI_FILE'] = ''
        env['MONGO_URI'] = LOCAL_URI
    code = SERVER_CODE.replace('port=8765', 'port=int(os.getenv("HF_BENCH_PORT", "8765"))')
    return subprocess.Popen([sys.executable, '-c', code], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def order_independent(value):
    """Facet group order is unspecified; compare exact members, not array order."""
    if isinstance(value, dict):
        return {key: order_independent(item) for key, item in value.items()}
    if isinstance(value, list):
        return sorted((order_independent(item) for item in value),
                      key=lambda item: json.dumps(item, sort_keys=True, default=str))
    return value


def api_benchmarks(output):
    with SessionLocal() as session:
        staff = session.scalar(select(User).where(User.role == 'staff', User.active == True).limit(1))
        customer = session.scalar(select(User).where(User.role == 'customer', User.active == True).limit(1))
        tokens = {'staff': issue_token(staff), 'customer': issue_token(customer)}
    servers = [api_server(8765, False), api_server(8766, True)]
    try:
        api = {'local': httpx.Client(base_url='http://127.0.0.1:8765', timeout=60),
               'atlas': httpx.Client(base_url='http://127.0.0.1:8766', timeout=60)}
        for _ in range(80):
            try:
                if all(c.get('/api/health').json().get('mongo') == 'connected' for c in api.values()):
                    break
            except (httpx.HTTPError, ValueError):
                pass
            time.sleep(.25)
        else:
            raise RuntimeError('Isolated API servers did not become healthy')
        endpoints = {'feedback': ('/api/analytics/mongo', 'staff'),
                     'yelp': ('/api/analytics/yelp', 'staff'),
                     'reviews': ('/api/reviews?paged=true', 'staff'),
                     'customer_profile': ('/api/profiles/me', 'customer')}
        for name, (path, role) in endpoints.items():
            output['current_endpoint'] = name
            headers = {'Authorization': 'Bearer ' + tokens[role]}
            def request(target):
                response = api[target].get(path, headers=headers)
                if response.status_code != 200:
                    raise RuntimeError(f'{name} {target} returned HTTP {response.status_code}')
                timing = re.fullmatch(r'app;dur=(\d+(?:\.\d+)?)', response.headers.get('Server-Timing', ''))
                if not timing:
                    raise RuntimeError('Backend timing header unavailable')
                return response, float(timing.group(1))
            first = {target: request(target)[0].json() for target in ('local', 'atlas')}
            if order_independent(first['local']) != order_independent(first['atlas']):
                raise AssertionError(name + ' API result differs between targets')
            for i in range(WARMUPS):
                for target in ('local', 'atlas') if i % 2 == 0 else ('atlas', 'local'):
                    request(target)
            observed = {target: {'http_ms': [], 'backend_ms': []} for target in ('local', 'atlas')}
            for i in range(REPETITIONS):
                for target in ('local', 'atlas') if i % 2 == 0 else ('atlas', 'local'):
                    start = perf_counter_ns()
                    _, backend = request(target)
                    observed[target]['http_ms'].append((perf_counter_ns() - start) / 1_000_000)
                    observed[target]['backend_ms'].append(backend)
            output[name] = {'scope': 'real_loopback_http', 'warmups': WARMUPS,
                            'result_equivalent': True, 'samples': observed,
                            'statistics': {target: {layer: summary(values) for layer, values in layers.items()}
                                           for target, layers in observed.items()}}
        output.pop('current_endpoint', None)
    finally:
        for server in servers:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
        for client in locals().get('api', {}).values():
            client.close()


def operations(db_map, report):
    token = uuid4().hex[:12]
    before = {target: operational_snapshot(db) for target, db in db_map.items()}
    temp = {target: {'crud': db[f'hf5d_crud_{token}'],
                     'reviews': db[f'hf5d_reviews_{token}'],
                     'yelp': db[f'hf5d_yelp_{token}']} for target, db in db_map.items()}
    report.update({'mode': 'operations', 'started_at_utc': now(), 'fixture_id': token,
                   'warmups': WARMUPS, 'repetitions': REPETITIONS,
                   'operational_before': before, 'measurements': {}, 'api': {}})
    try:
        source_reviews = list(db_map['local'].reviews.find({}))
        source_yelp = list(db_map['local'].external_examples.find({}))
        if len(source_reviews) != 40 or len(source_yelp) != 1000:
            raise RuntimeError('Operational source counts changed; stop before benchmark')
        for target, tables in temp.items():
            if any(name in db_map[target].list_collection_names() for name in (c.name for c in tables.values())):
                raise RuntimeError('Temporary collection name collision')
            tables['crud'].insert_many([{'_id': f'read_{token}', 'value': 0},
                *[{'_id': f'delete_{i}', 'value': i} for i in range(TOTAL)],
                *[{'_id': f'reply_{i}', 'replies': []} for i in range(TOTAL)]])
            tables['reviews'].insert_many(source_reviews)
            tables['yelp'].insert_many(source_yelp)
        report['fixture_equivalence'] = all(
            fingerprint(list(temp['local'][kind].find({}))) == fingerprint(list(temp['atlas'][kind].find({})))
            for kind in ('crud', 'reviews', 'yelp'))
        if not report['fixture_equivalence']:
            raise AssertionError('Target fixtures differ')
        crud = {target: tables['crud'] for target, tables in temp.items()}
        measure_pair('ping', {target: (lambda i, c=db.client: c.admin.command('ping')['ok'])
                              for target, db in db_map.items()}, report['measurements'], lambda value: value == 1)
        measure_pair('create', {target: (lambda i, c=coll: c.insert_one({'_id': f'create_{i}', 'value': i}).acknowledged)
                                for target, coll in crud.items()}, report['measurements'], lambda value: value is True)
        measure_pair('read', {target: (lambda i, c=coll: c.find_one({'_id': f'read_{token}'})['value'])
                              for target, coll in crud.items()}, report['measurements'], lambda value: value == 0)
        measure_pair('update', {target: (lambda i, c=coll: c.update_one({'_id': f'read_{token}'},
                            {'$set': {'value': i}}).matched_count) for target, coll in crud.items()},
                     report['measurements'], lambda value: value == 1)
        measure_pair('delete', {target: (lambda i, c=coll: c.delete_one({'_id': f'delete_{i}'}).deleted_count)
                                for target, coll in crud.items()}, report['measurements'], lambda value: value == 1)
        measure_pair('embedded_reply', {target: (lambda i, c=coll: c.update_one({'_id': f'reply_{i}'},
                            {'$push': {'replies': {'manager_user_id': 1, 'text': 'Benchmark reply',
                                                  'created_at': datetime.now(timezone.utc)}}}).modified_count)
                             for target, coll in crud.items()}, report['measurements'], lambda value: value == 1)
        measure_pair('feedback_aggregation', {target: (lambda i, c=tables['reviews']:
                    next(iter(c.aggregate(feedback_pipeline({}))))['total'][0]['count'])
                    for target, tables in temp.items()}, report['measurements'], lambda value: value == 40)
        measure_pair('yelp_sentiment_themes', {target: (lambda i, tables=tables:
                    yelp_insights(SimpleNamespace(external_examples=tables['yelp'], reviews=tables['reviews']), {})['total'])
                    for target, tables in temp.items()}, report['measurements'], lambda value: value == 1000)
        report['plans'] = {}
        for target, tables in temp.items():
            db = db_map[target]
            report['plans'][target] = {}
            for name, coll, pipeline in [('feedback', tables['reviews'], feedback_pipeline({})),
                                         ('yelp', tables['yelp'], external_pipeline()),
                                         ('operational_themes', tables['reviews'], operational_theme_pipeline({}))]:
                report['plans'][target][name], error = safe_command(db, {'explain': {'aggregate': coll.name,
                    'pipeline': pipeline, 'cursor': {}}, 'verbosity': 'executionStats'})
                if error:
                    report['plans'][target][name] = {'unavailable_reason': error}
        api_benchmarks(report['api'])
        report['fixture_storage'] = {target: {kind: collection_storage(db_map[target], coll.name)
            for kind, coll in tables.items()} for target, tables in temp.items()}
    finally:
        for target, tables in temp.items():
            for coll in tables.values():
                if coll.name in db_map[target].list_collection_names():
                    coll.drop()
        report['cleanup'] = {target: all(coll.name not in db_map[target].list_collection_names()
                                         for coll in tables.values()) for target, tables in temp.items()}
        report['operational_after'] = {target: operational_snapshot(db) for target, db in db_map.items()}
        report['operational_preserved'] = report['operational_before'] == report['operational_after']
        report['completed_at_utc'] = now()
    return report


def scale(db_map, rows, report):
    token = uuid4().hex[:12]
    name = f'hf5d_scale_{rows}_{token}'
    before = {target: operational_snapshot(db) for target, db in db_map.items()}
    collections = {target: db[name] for target, db in db_map.items()}
    report.update({'mode': 'scale', 'rows': rows, 'seed': SEED, 'tags': TAGS,
                   'started_at_utc': now(), 'fixture_collection': name, 'warmups': WARMUPS,
                   'repetitions': REPETITIONS, 'operational_before': before, 'phases': {}})
    rng = random.Random(SEED)
    expected = {}
    pipeline = [{'$match': {'run_id': token, 'rating': {'$lte': 2}}}, {'$unwind': '$tags'},
                {'$group': {'_id': '$tags', 'count': {'$sum': 1}}}, {'$sort': {'_id': 1}}]
    try:
        for target, db in db_map.items():
            if name in db.list_collection_names():
                raise RuntimeError('Temporary collection collision')
        for start in range(0, rows, BATCH):
            batch = [{'run_id': token, 'review_id': i, 'rating': rng.randrange(1, 6),
                      'tags': rng.sample(TAGS, 2)} for i in range(start, min(rows, start+BATCH))]
            for doc in batch:
                if doc['rating'] <= 2:
                    for tag in doc['tags']:
                        expected[tag] = expected.get(tag, 0) + 1
            for coll in collections.values():
                coll.insert_many(batch)
            if (start // BATCH + 1) % 10 == 0:
                storage = db_storage(db_map['atlas'])
                if storage['available'] and storage['storage_plus_index_bytes'] > CAP_BYTES * .8:
                    raise RuntimeError('Atlas measured database allocation crossed 80% of free-tier cap')
        report['expected'] = expected
        report['fixture_equivalent'] = (fingerprint(list(collections['local'].find({}))) ==
                                         fingerprint(list(collections['atlas'].find({}))))
        if not report['fixture_equivalent']:
            raise AssertionError('Generated collections differ')
        for phase in ('baseline', 'indexed'):
            if phase == 'indexed':
                for coll in collections.values():
                    coll.create_index([('run_id', 1), ('rating', 1), ('tags', 1)], name='ix_bench_run_rating_tags')
            def query(coll):
                return {item['_id']: item['count'] for item in coll.aggregate(pipeline)}
            if any(query(coll) != expected for coll in collections.values()):
                raise AssertionError('Independent reference mismatch')
            measured = {}
            measure_pair('review_tag_aggregation', {target: (lambda i, c=coll: query(c))
                        for target, coll in collections.items()}, measured, lambda value: value == expected)
            phase_result = measured['review_tag_aggregation']
            phase_result['plans'] = {}
            phase_result['storage'] = {}
            phase_result['indexes'] = {}
            for target, coll in collections.items():
                plan, error = safe_command(db_map[target], {'explain': {'aggregate': coll.name,
                    'pipeline': pipeline, 'cursor': {}}, 'verbosity': 'executionStats'})
                phase_result['plans'][target] = plan if plan else {'unavailable_reason': error}
                phase_result['storage'][target] = collection_storage(db_map[target], coll.name)
                phase_result['indexes'][target] = [idx['name'] for idx in coll.list_indexes()]
            phase_result['completed_at_utc'] = now()
            report['phases'][phase] = phase_result
    finally:
        for target, coll in collections.items():
            if name in db_map[target].list_collection_names():
                coll.drop()
        report['cleanup'] = {target: name not in db.list_collection_names() for target, db in db_map.items()}
        report['operational_after'] = {target: operational_snapshot(db) for target, db in db_map.items()}
        report['operational_preserved'] = report['operational_before'] == report['operational_after']
        report['completed_at_utc'] = now()
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('config', 'operations', 'scale'), required=True)
    parser.add_argument('--rows', type=int, choices=(1000, 10000, 100000))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.mode == 'scale' and args.rows is None:
        parser.error('--rows required for scale')
    db_map = {label: client[MONGO_DATABASE] for label, client in clients().items()}
    report = {'method': 'matched same-process local-vs-Atlas; five warm-ups, 30 measured repetitions',
              'p95_method': 'nearest rank at ceil(0.95*n), one-based',
              'stddev_method': 'sample standard deviation, n-1', 'result': 'incomplete'}
    error = None
    try:
        if args.mode == 'config':
            report.update({'mode': 'config', 'configuration': configuration(db_map),
                           'completed_at_utc': now()})
        elif args.mode == 'operations':
            operations(db_map, report)
        else:
            scale(db_map, args.rows, report)
        report['result'] = 'passed' if (args.mode == 'config' or
            (all(report['cleanup'].values()) and report['operational_preserved'])) else 'failed'
    except Exception as exc:
        error = type(exc).__name__
        report['result'] = 'failed'
        report['failure_type_only'] = error
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, default=str) + '\n', encoding='utf-8')
    print(json.dumps({'result': report['result'], 'mode': args.mode, 'rows': args.rows,
                      'failure_type_only': error, 'output': args.output.name}))
    return 0 if report['result'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
