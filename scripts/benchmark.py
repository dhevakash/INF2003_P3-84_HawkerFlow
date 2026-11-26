"""Isolated matched MariaDB/MongoDB review-tag benchmark; run in app container."""
import argparse
import json
import math
import os
import platform
import random
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter_ns
from uuid import uuid4

ROOT = Path.cwd() if __file__ == '<stdin>' else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sqlalchemy import Column, Index, Integer, MetaData, String, Table, insert, inspect, text, bindparam
from app.database import engine
from app.models import Base
from app.nosql import mongo_db
from scripts.integrate_datasets import fingerprint

SEED = 20261002
TAGS = ('food', 'service', 'waiting-time', 'value', 'cleanliness')
WARMUPS = 5
BATCH = 1000


def now():
    return datetime.now(timezone.utc).isoformat()


def resources():
    result = {'logical_cpus': os.cpu_count(), 'processor': platform.processor()}
    for name in ('cpu.max', 'memory.max'):
        path = Path('/sys/fs/cgroup') / name
        result[name] = path.read_text().strip() if path.exists() else None
    return result


def snapshot(db):
    with engine.connect() as conn:
        quote = conn.dialect.identifier_preparer.quote
        sql = {name: fingerprint(conn.execute(text('SELECT * FROM ' + quote(name))).mappings())
               for name in sorted(Base.metadata.tables)}
    mongo = {name: fingerprint(db[name].find({})) for name in ('reviews', 'profiles', 'external_examples')}
    return {'sql': sql, 'mongo': mongo}


def summary(samples):
    ordered = sorted(samples)
    return {'n': len(samples), 'mean_ms': statistics.mean(samples), 'median_ms': statistics.median(samples),
            'p95_ms': ordered[math.ceil(.95 * len(ordered)) - 1],
            'sample_stddev_ms': statistics.stdev(samples), 'min_ms': ordered[0], 'max_ms': ordered[-1]}


def sizes(conn, db, reviews, tags, collection):
    query = text('SELECT TABLE_NAME, DATA_LENGTH, INDEX_LENGTH, DATA_FREE FROM information_schema.TABLES '
                 'WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME IN :names').bindparams(bindparam('names', expanding=True))
    sql = {r['TABLE_NAME']: dict(r) for r in conn.execute(query, {'names': [reviews.name, tags.name]}).mappings()}
    stat = db.command({'collStats': collection.name, 'scale': 1})
    mongo = {key: stat.get(key) for key in ('count', 'size', 'storageSize', 'totalIndexSize', 'indexSizes')}
    return {'mariadb': sql, 'mongodb': mongo}


def plans(conn, db, collection, sql, pipeline, run_id):
    params = {'run_id': run_id}
    explain = [dict(r) for r in conn.execute(text('EXPLAIN ' + sql), params).mappings()]
    try:
        actual = conn.execute(text('ANALYZE FORMAT=JSON ' + sql), params).scalar_one()
        actual = json.loads(actual) if isinstance(actual, str) else actual
        error = None
    except Exception as exc:
        actual = None
        error = type(exc).__name__
    mongo = db.command('explain', {'aggregate': collection.name, 'pipeline': pipeline, 'cursor': {}},
                       verbosity='executionStats')
    return {'mariadb_explain': explain, 'mariadb_analyze_format_json': actual,
            'mariadb_analyze_unavailable_reason': error, 'mongodb_execution_stats': mongo}


def run(rows, repetitions):
    if engine.dialect.name not in ('mysql', 'mariadb'):
        raise RuntimeError('Use MariaDB and MongoDB')
    db = mongo_db()
    run_id = uuid4().hex
    label = run_id[:12]
    rng = random.Random(SEED)
    metadata = MetaData()
    reviews = Table('bench_reviews_' + label, metadata,
                    Column('run_id', String(32), primary_key=True), Column('review_id', Integer, primary_key=True),
                    Column('rating', Integer, nullable=False), mysql_engine='InnoDB')
    tags = Table('bench_tags_' + label, metadata,
                 Column('run_id', String(32), primary_key=True), Column('review_id', Integer, primary_key=True),
                 Column('tag', String(40), primary_key=True), mysql_engine='InnoDB')
    collection = db['bench_reviews_' + label]
    assert collection.name not in db.list_collection_names()
    assert all(name not in inspect(engine).get_table_names() for name in metadata.tables)
    sql = (f'SELECT t.tag, COUNT(*) AS count FROM `{reviews.name}` r JOIN `{tags.name}` t '
           'ON r.run_id=t.run_id AND r.review_id=t.review_id WHERE r.run_id=:run_id '
           'AND r.rating<=2 GROUP BY t.tag ORDER BY t.tag')
    pipeline = [{'$match': {'run_id': run_id, 'rating': {'$lte': 2}}}, {'$unwind': '$tags'},
                {'$group': {'_id': '$tags', 'count': {'$sum': 1}}}, {'$sort': {'_id': 1}}]
    before = snapshot(db)
    report = {'run_id': run_id, 'started_at_utc': now(), 'rows': rows, 'repetitions': repetitions,
              'warmups_per_phase': WARMUPS, 'seed': SEED, 'batch_size': BATCH, 'resources': resources(),
              'python': sys.version.split()[0], 'platform': platform.platform(),
              'sql_query': sql, 'mongo_pipeline': pipeline, 'expected': {}, 'phases': {},
              'p95_method': 'nearest rank: sorted sample at ceil(0.95*n), one-based',
              'stddev_method': 'sample standard deviation (n-1)',
              'latency_scope': 'client-observed query plus result materialization and Python mapping, milliseconds',
              'preservation_before': before}
    created_sql = False
    created_mongo = False
    try:
        created_sql = True
        metadata.create_all(engine)
        expected = {}
        for start in range(0, rows, BATCH):
            batch = [{'review_id': i, 'rating': rng.randrange(1, 6), 'tags': rng.sample(TAGS, 2)}
                     for i in range(start, min(start + BATCH, rows))]
            for doc in batch:
                if doc['rating'] <= 2:
                    for tag in doc['tags']:
                        expected[tag] = expected.get(tag, 0) + 1
            with engine.begin() as conn:
                conn.execute(insert(reviews), [dict(run_id=run_id, review_id=d['review_id'], rating=d['rating']) for d in batch])
                conn.execute(insert(tags), [dict(run_id=run_id, review_id=d['review_id'], tag=tag)
                                            for d in batch for tag in d['tags']])
            created_mongo = True
            collection.insert_many([dict(run_id=run_id, **doc) for doc in batch])
        report['expected'] = expected
        with engine.connect() as conn:
            def sql_query():
                return {r['tag']: r['count'] for r in conn.execute(text(sql), {'run_id': run_id}).mappings()}

            def mongo_query():
                return {r['_id']: r['count'] for r in collection.aggregate(pipeline)}

            for indexed in (False, True):
                phase = 'indexed' if indexed else 'baseline'
                if indexed:
                    # Release the read transaction before MariaDB online DDL requests a metadata lock.
                    conn.commit()
                    Index('ix_bench_rating_' + label, reviews.c.run_id, reviews.c.rating, reviews.c.review_id).create(engine)
                    collection.create_index([('run_id', 1), ('rating', 1), ('tags', 1)], name='ix_bench_run_rating_tags')
                sql_answer, mongo_answer = sql_query(), mongo_query()
                if sql_answer != expected or mongo_answer != expected:
                    raise AssertionError('Independent reference mismatch')
                for _ in range(WARMUPS):
                    sql_query(); mongo_query()
                samples = {'mariadb_ms': [], 'mongodb_ms': []}
                execution_order = []
                for i in range(repetitions):
                    order = [('mariadb_ms', sql_query), ('mongodb_ms', mongo_query)]
                    if i % 2:
                        order.reverse()
                    execution_order.append([key for key, _ in order])
                    for key, query in order:
                        start = perf_counter_ns()
                        answer = query()
                        samples[key].append((perf_counter_ns() - start) / 1_000_000)
                        if answer != expected:
                            raise AssertionError(f'{key} mismatch at iteration {i}')
                report['phases'][phase] = {
                    'completed_at_utc': now(), 'equivalent_results': True, 'result': sql_answer,
                    'samples_ms': samples, 'execution_order': execution_order,
                    'statistics': {key: summary(values) for key, values in samples.items()},
                    'storage': sizes(conn, db, reviews, tags, collection),
                    'plans': plans(conn, db, collection, sql, pipeline, run_id),
                    'secondary_indexes_present': indexed,
                }
            report['mariadb_version'] = conn.execute(text('SELECT VERSION()')).scalar_one()
        report['mongodb_version'] = db.client.server_info()['version']
    finally:
        if created_sql:
            assert all(name.endswith(label) for name in metadata.tables)
            metadata.drop_all(engine)
        if created_mongo:
            assert collection.name.endswith(label)
            collection.drop()
        report['cleanup'] = {
            'sql_tables_absent': all(name not in inspect(engine).get_table_names() for name in metadata.tables),
            'mongo_collection_absent': collection.name not in db.list_collection_names(),
        }
    report['preservation_after'] = snapshot(db)
    report['operational_records_preserved'] = report['preservation_after'] == before
    report['completed_at_utc'] = now()
    if not all(report['cleanup'].values()) or not report['operational_records_preserved']:
        raise RuntimeError('Cleanup or preservation verification failed')
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--rows', type=int, default=10000)
    parser.add_argument('--repetitions', type=int, default=30)
    args = parser.parse_args()
    if args.rows not in (1000, 10000, 100000, 1000000) or not 30 <= args.repetitions <= 100:
        parser.error('Use 1000, 10000, 100000 or 1000000 rows and 30-100 repetitions')
    report = run(args.rows, args.repetitions)
    target = ROOT / 'evidence' / f"benchmark_{args.rows}_{report['run_id']}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, default=str) + '\n', encoding='utf-8')
    print(json.dumps({'evidence': str(target), 'rows': args.rows,
                      'preserved': report['operational_records_preserved'], 'cleanup': report['cleanup']}))


if __name__ == '__main__':
    main()
