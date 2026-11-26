"""Read-only application/database metadata. Run via `docker compose exec -T app python -`."""
import json
import os
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version

from sqlalchemy import inspect, text
from app.database import engine
from app.models import Base
from app.nosql import mongo_db


def unavailable(reason):
    return {'value': None, 'reason': reason}


def package_version(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return unavailable('package not installed')


def mysql_configuration():
    tables = sorted(Base.metadata.tables)
    result = {'tables': {}, 'indexes': {}, 'foreign_keys': {}}
    with engine.connect() as connection:
        row = connection.execute(text('SELECT VERSION(), @@default_storage_engine, @@tx_isolation, '
                                      '@@innodb_buffer_pool_size, @@max_connections')).one()
        result.update(dict(zip(('version', 'default_storage_engine', 'transaction_isolation',
                                'innodb_buffer_pool_bytes', 'max_connections'), row)))
        metadata = {r[0]: r for r in connection.execute(text(
            'SELECT TABLE_NAME, ENGINE, DATA_LENGTH, INDEX_LENGTH, DATA_FREE '
            'FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()'))}
        for table in tables:
            # Identifier comes only from the application's SQLAlchemy metadata.
            count = connection.execute(text(f'SELECT COUNT(*) FROM `{table}`')).scalar_one()
            item = metadata.get(table)
            result['tables'][table] = {
                'exact_rows': count, 'engine': item[1] if item else unavailable('metadata unavailable'),
                'data_length_bytes': item[2] if item else None,
                'index_length_bytes': item[3] if item else None,
                'data_free_bytes': item[4] if item else None,
            }
        for row in connection.execute(text(
            'SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME, INDEX_TYPE '
            'FROM information_schema.STATISTICS WHERE TABLE_SCHEMA = DATABASE() '
            'ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX')):
            table, name, non_unique, _, column, kind = row
            if table not in tables:
                continue
            entry = result['indexes'].setdefault(table, {}).setdefault(name, {
                'columns': [], 'unique': not bool(non_unique), 'type': kind,
                'classification': 'primary' if name == 'PRIMARY' else ('unique' if not non_unique else 'secondary')})
            entry['columns'].append(column)
        inspector = inspect(engine)
        for table in tables:
            result['foreign_keys'][table] = [{
                'name': fk['name'], 'columns': fk['constrained_columns'],
                'referenced_table': fk['referred_table'], 'referenced_columns': fk['referred_columns']
            } for fk in inspector.get_foreign_keys(table)]
            for idx in result['indexes'].get(table, {}).values():
                if idx['classification'] == 'secondary' and any(
                    idx['columns'][:len(fk['columns'])] == fk['columns']
                    for fk in result['foreign_keys'][table]
                ):
                    idx['classification'] = 'foreign-key-supporting'
    result['table_count'] = len(tables)
    result['per_index_storage_bytes'] = unavailable('MariaDB information_schema reports aggregate index length per table')
    return result


def mongo_configuration():
    db = mongo_db()
    result = {'version': db.client.admin.command('buildInfo')['version'], 'collections': {}}
    try:
        status = db.client.admin.command('serverStatus')
        result['storage_engine'] = status.get('storageEngine', {}).get('name') or unavailable('not reported by serverStatus')
        result['wiredtiger_cache_max_bytes'] = status.get('wiredTiger', {}).get('cache', {}).get('maximum bytes configured')
        if result['wiredtiger_cache_max_bytes'] is None:
            result['wiredtiger_cache_max_bytes'] = unavailable('not reported or inaccessible in serverStatus')
    except Exception as exc:
        result['storage_engine'] = unavailable(type(exc).__name__)
        result['wiredtiger_cache_max_bytes'] = unavailable(type(exc).__name__)
    for name in ('reviews', 'profiles', 'external_examples'):
        collection = db[name]
        item = {'exact_documents': collection.count_documents({})}
        try:
            stats = db.command({'collStats': name, 'scale': 1})
            item.update({key: stats.get(key) for key in ('size', 'storageSize', 'totalIndexSize', 'indexSizes')})
        except Exception as exc:
            item['storage_statistics'] = unavailable(type(exc).__name__)
        item['indexes'] = []
        for index in collection.list_indexes():
            item['indexes'].append({key: index[key] for key in (
                'name', 'key', 'unique', 'sparse', 'expireAfterSeconds', 'partialFilterExpression'
            ) if key in index})
        options = collection.options()
        item['validator'] = options.get('validator', unavailable('no validator configured'))
        item['validation_level'] = options.get('validationLevel', unavailable('not specified'))
        item['validation_action'] = options.get('validationAction', unavailable('not specified'))
        result['collections'][name] = item
    pool = db.client.options.pool_options
    result['client_pool'] = {'max_pool_size': pool.max_pool_size, 'min_pool_size': pool.min_pool_size,
                             'max_connecting': pool.max_connecting, 'wait_queue_timeout_seconds': pool.wait_queue_timeout}
    return result


def app_configuration():
    pool = engine.pool
    process_args = open('/proc/1/cmdline', 'rb').read().decode('utf-8', 'replace').split('\0')
    worker_arg = process_args.index('--workers') if '--workers' in process_args else -1
    env_workers = os.environ.get('WEB_CONCURRENCY')
    if worker_arg >= 0 and worker_arg + 1 < len(process_args):
        workers = {'value': process_args[worker_arg + 1], 'source': 'process --workers argument'}
    elif env_workers and env_workers.isdigit():
        workers = {'value': int(env_workers), 'source': 'WEB_CONCURRENCY environment variable'}
    elif any('uvicorn' in arg for arg in process_args):
        workers = {'value': 1, 'source': 'Uvicorn default; no worker argument or WEB_CONCURRENCY'}
    else:
        workers = unavailable('backend worker launcher not identified')
    return {
        'python': os.sys.version.split()[0],
        'packages': {name: package_version(name) for name in ('fastapi', 'SQLAlchemy', 'PyMySQL', 'pymongo', 'vaderSentiment', 'uvicorn')},
        'backend_workers': workers,
        'sqlalchemy_pool': {'class': type(pool).__name__, 'pool_size': pool.size(),
                            'max_overflow': pool._max_overflow, 'timeout_seconds': pool._timeout,
                            'recycle_seconds': pool._recycle, 'pre_ping': pool._pre_ping},
    }


print(json.dumps({'collected_at_utc': datetime.now(timezone.utc).isoformat(),
                  'application': app_configuration(), 'mariadb': mysql_configuration(),
                  'mongodb': mongo_configuration()}, default=str, sort_keys=True))
