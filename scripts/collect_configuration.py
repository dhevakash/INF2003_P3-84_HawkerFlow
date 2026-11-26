"""Phase 4A read-only configuration inventory.

Run from the repository root: python scripts/collect_configuration.py
Requires running Docker Compose services and Windows PowerShell. No database writes.
"""
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'database' / 'documentation'


def missing(reason):
    return {'value': None, 'reason': reason}


def command(args, *, stdin=None):
    completed = subprocess.run(args, cwd=ROOT, input=stdin, text=True,
                               capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    if completed.returncode:
        raise RuntimeError(f'{args[0]} command failed (exit {completed.returncode}); details withheld')
    return completed.stdout.strip()


def docker_limits(service):
    container_id = command(['docker', 'compose', 'ps', '-q', service])
    if not container_id:
        return missing('container not running')
    fields = command(['docker', 'inspect', '--format',
                      '{{.HostConfig.NanoCpus}}|{{.HostConfig.CpuQuota}}|{{.HostConfig.CpuPeriod}}|'
                      '{{.HostConfig.CpusetCpus}}|{{.HostConfig.Memory}}|{{.HostConfig.MemorySwap}}',
                      container_id]).split('|')
    keys = ('nano_cpus', 'cpu_quota', 'cpu_period', 'cpuset_cpus', 'memory_bytes', 'memory_swap_bytes')
    config = {key: (int(value) if key != 'cpuset_cpus' else value) for key, value in zip(keys, fields)}
    for file, key in (('/sys/fs/cgroup/cpu.max', 'cgroup_cpu_max'),
                      ('/sys/fs/cgroup/memory.max', 'cgroup_memory_max')):
        try:
            config[key] = command(['docker', 'compose', 'exec', '-T', service, 'cat', file])
        except RuntimeError:
            config[key] = missing('cgroup v2 metric unavailable')
    return config


def display(value):
    if isinstance(value, dict) and value.get('value') is None and 'reason' in value:
        return f"Unavailable ({value['reason']})"
    if value is None:
        return 'Unavailable (not reported)'
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


def bytes_text(value):
    if isinstance(value, int):
        return f'{value:,} B ({value / 1024**3:.2f} GiB)'
    return display(value)


def table(headers, rows):
    esc = lambda v: display(v).replace('|', '\\|').replace('\n', ' ')
    return '\n'.join(['| ' + ' | '.join(map(esc, headers)) + ' |',
                      '| ' + ' | '.join('---' for _ in headers) + ' |'] +
                     ['| ' + ' | '.join(map(esc, row)) + ' |' for row in rows])


def render(config):
    host, app, maria, mongo = (config[key] for key in ('host', 'application', 'mariadb', 'mongodb'))
    cpu, ram, os_info, storage = (host[key] for key in ('cpu', 'memory', 'os', 'storage'))
    host_rows = [
        ('CPU manufacturer/model', '; '.join(f"{x['manufacturer']} {x['model']}" for x in cpu['models']) if 'models' in cpu else display(cpu)),
        ('Physical CPU cores', cpu.get('physical_cores')), ('Logical CPU cores', cpu.get('logical_cores')),
        ('Total RAM', bytes_text(ram.get('total_bytes'))), ('Available RAM at collection', bytes_text(ram.get('available_bytes'))),
        ('OS', f"{os_info.get('name')} {os_info.get('version')} (build {os_info.get('build')})" if 'name' in os_info else display(os_info)),
        ('Workspace drive', storage.get('drive')), ('Drive media type', storage.get('media_type')),
        ('Drive bus type', storage.get('bus_type')), ('Drive total capacity', bytes_text(storage.get('total_bytes'))),
        ('Drive available at collection', bytes_text(storage.get('available_bytes'))),
    ]
    app_rows = [('Python', app['python'])] + [(name, value) for name, value in app['packages'].items()]
    app_rows += [('Docker client', config['docker']['client_version']), ('Docker server', config['docker']['server_version']),
                 ('Docker Compose', config['docker']['compose_version']),
                 ('Backend workers', f"{display(app['backend_workers'].get('value'))} ({app['backend_workers'].get('source', 'unknown')})"),
                 ('SQLAlchemy pool', app['sqlalchemy_pool']['class']),
                 ('SQLAlchemy pool size', app['sqlalchemy_pool']['pool_size']),
                 ('SQLAlchemy max overflow', app['sqlalchemy_pool']['max_overflow']),
                 ('SQLAlchemy pool timeout (s)', app['sqlalchemy_pool']['timeout_seconds']),
                 ('SQLAlchemy pool recycle (s)', app['sqlalchemy_pool']['recycle_seconds']),
                 ('SQLAlchemy pre-ping', app['sqlalchemy_pool']['pre_ping']),
                 ('PyMongo max pool size', mongo['client_pool']['max_pool_size']),
                 ('PyMongo min pool size', mongo['client_pool']['min_pool_size']),
                 ('PyMongo max connecting', mongo['client_pool']['max_connecting']),
                 ('PyMongo wait queue timeout', mongo['client_pool']['wait_queue_timeout_seconds']
                  if mongo['client_pool']['wait_queue_timeout_seconds'] is not None else 'No timeout')]
    limit_rows = []
    for service, values in config['containers'].items():
        if 'nano_cpus' not in values:
            limit_rows.append((service, display(values), display(values), display(values), display(values)))
            continue
        explicit_cpu = values['nano_cpus'] / 1e9 if values['nano_cpus'] else (
            values['cpu_quota'] / values['cpu_period'] if values['cpu_quota'] > 0 and values['cpu_period'] > 0 else 'No explicit Docker limit')
        explicit_ram = bytes_text(values['memory_bytes']) if values['memory_bytes'] else 'No explicit Docker limit'
        limit_rows.append((service, explicit_cpu, explicit_ram, values['cgroup_cpu_max'], values['cgroup_memory_max']))
    maria_rows = [('Server version', maria['version']), ('Default storage engine', maria['default_storage_engine']),
                  ('Transaction isolation', maria['transaction_isolation']),
                  ('InnoDB buffer pool', bytes_text(maria['innodb_buffer_pool_bytes'])),
                  ('Maximum connections', maria['max_connections'])]
    sql_rows = [(name, data['exact_rows'], data['engine'], data['data_length_bytes'], data['index_length_bytes'], data['data_free_bytes'])
                for name, data in maria['tables'].items()]
    sql_index_rows = [(name, idx_name, ', '.join(str(x) for x in idx['columns']), idx['classification'], idx['unique'], idx['type'])
                      for name, indexes in maria['indexes'].items() for idx_name, idx in indexes.items()]
    fk_rows = [(name, fk['name'], ', '.join(fk['columns']), fk['referenced_table'], ', '.join(fk['referenced_columns']))
               for name, fks in maria['foreign_keys'].items() for fk in fks]
    mongo_rows = [(name, item['exact_documents'], item.get('size'), item.get('storageSize'), item.get('totalIndexSize'),
                   len(item['indexes'])) for name, item in mongo['collections'].items()]
    mongo_index_rows = [(name, idx['name'], json.dumps(idx['key'], separators=(',', ':')), idx.get('unique', False),
                         item.get('indexSizes', {}).get(idx['name']) if isinstance(item.get('indexSizes'), dict) else None)
                        for name, item in mongo['collections'].items() for idx in item['indexes']]
    mongo_validator_rows = []
    for name, item in mongo['collections'].items():
        schema = item['validator'].get('$jsonSchema', {}) if isinstance(item['validator'], dict) else {}
        mongo_validator_rows.append((name, ', '.join(schema.get('required', [])),
                                     ', '.join(schema.get('properties', {})),
                                     item['validation_level'], item['validation_action']))
    sections = [
        '# Phase 4A system and database configuration baseline',
        f"Collected: **{config['collected_at_utc']}**. Mode: read-only metadata and exact COUNT queries.",
        '## Host resources', table(('Metric', 'Observed value'), host_rows),
        '## Application and database client', table(('Metric', 'Observed value'), app_rows),
        '## Container allocations and effective cgroup ceilings',
        table(('Service', 'Docker CPU limit (cores)', 'Docker memory limit', 'cgroup cpu.max', 'cgroup memory.max'), limit_rows),
        'A Docker limit of zero means no explicit per-container limit; it does not imply access to all host resources. '
        'Cgroup values show the running Linux container ceiling. Host RAM and drive capacity are separate measurements.',
        '## MariaDB server', table(('Metric', 'Observed value'), maria_rows),
        '## MariaDB table counts and allocated storage',
        table(('Table', 'Exact rows', 'Engine', 'Data length (B)', 'Index length (B)', 'Free (B)'), sql_rows),
        'Row counts use COUNT(*). InnoDB information_schema data/index lengths are allocated-size metadata, '
        'not exact logical payload sizes. Individual index byte sizes are unavailable from this interface.',
        '## MariaDB indexes', table(('Table', 'Index', 'Ordered columns', 'Class', 'Unique', 'Index type'), sql_index_rows),
        '## MariaDB foreign keys', table(('Table', 'Constraint', 'Columns', 'References table', 'Referenced columns'), fk_rows),
        '## MongoDB server', table(('Metric', 'Observed value'), [('Version', mongo['version']),
            ('Storage engine', mongo['storage_engine']), ('WiredTiger cache maximum', bytes_text(mongo['wiredtiger_cache_max_bytes']))]),
        '## MongoDB collections', table(('Collection', 'Exact documents', 'Logical size (B)', 'Storage size (B)',
                                         'Total index size (B)', 'Indexes'), mongo_rows),
        'Document counts use count_documents({}). MongoDB storage statistics are server-reported physical/logical sizes.',
        '## MongoDB indexes', table(('Collection', 'Index', 'Key', 'Unique', 'Storage (B)'), mongo_index_rows),
        '## MongoDB validators',
        table(('Collection', 'Required fields', 'Declared fields', 'Validation level', 'Validation action'), mongo_validator_rows),
        'Full nested validator rules and index options are in the machine-readable JSON under '
        '`mongodb.collections`. Only schema definitions and metadata are captured; document content is excluded.',
        '## Measurement limits',
        'The workspace drive reports an NVMe bus, but Windows did not report its physical media type. '
        'Docker Desktop VM-wide CPU and memory allocations were not exposed by these queries; no VM capacity '
        'is inferred from host resources. MariaDB reports index storage only as a per-table aggregate. '
        'The collection does not fingerprint record contents or measure query performance.',
        '## Reproduction',
        'From the repository root, with the existing Docker Compose stack running: '
        '`python scripts/collect_configuration.py`. The script reads Windows CIM, Docker inspection/cgroup metadata, '
        'SQLAlchemy/MariaDB metadata, and MongoDB server/collection metadata. It does not run migrations, '
        'change configuration, or write database records.',
        'Exact row counts use `SELECT COUNT(*)` over the 14 SQLAlchemy model tables; table storage and SQL '
        'index definitions come from `information_schema.TABLES` and `information_schema.STATISTICS`. '
        'MongoDB counts use `count_documents({})`; storage, indexes and validators use `collStats`, '
        '`list_indexes()` and `collection.options()`. To verify artifacts against the Phase 3 count baseline, '
        'run `python scripts/verify_configuration.py`.',
        'Outputs: `database/documentation/system_configuration.json`, '
        '`database/documentation/SYSTEM_CONFIGURATION.md`, and '
        '`database/documentation/CONFIGURATION_SUMMARY_TABLES.md`.',
    ]
    report = '\n\n'.join(sections) + '\n'
    summary = '\n\n'.join([
        '# Phase 4A report-ready summary tables', f"Collected: **{config['collected_at_utc']}** (UTC).",
        '## Host', table(('Metric', 'Observed value'), host_rows),
        '## Application', table(('Metric', 'Observed value'), app_rows),
        '## Container limits', table(('Service', 'Docker CPU limit (cores)', 'Docker memory limit', 'cgroup cpu.max', 'cgroup memory.max'), limit_rows),
        '## MariaDB', table(('Metric', 'Observed value'), maria_rows),
        '## Relational tables', table(('Table', 'Exact rows', 'Engine', 'Data length (B)', 'Index length (B)', 'Free (B)'), sql_rows),
        '## MongoDB', table(('Metric', 'Observed value'), [('Version', mongo['version']), ('Storage engine', mongo['storage_engine']),
            ('WiredTiger cache maximum', bytes_text(mongo['wiredtiger_cache_max_bytes']))]),
        '## Document collections', table(('Collection', 'Exact documents', 'Logical size (B)', 'Storage size (B)',
                                           'Total index size (B)', 'Indexes'), mongo_rows),
        'Lengths are server-reported storage metadata; counts are exact read-only queries. '
        'See `SYSTEM_CONFIGURATION.md` for interpretation and full index lists.'
    ]) + '\n'
    return report, summary


def main():
    host = json.loads(command(['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File',
                               str(ROOT / 'scripts' / 'host_configuration.ps1')]))
    versions = command(['docker', 'version', '--format', '{{.Client.Version}}|{{.Server.Version}}']).split('|')
    runtime = json.loads(command(['docker', 'compose', 'exec', '-T', 'app', 'python', '-'],
                                 stdin=(ROOT / 'scripts' / 'collect_configuration_runtime.py').read_text(encoding='utf-8')))
    config = {
        'collected_at_utc': datetime.now(timezone.utc).isoformat(),
        'runtime_collected_at_utc': runtime['collected_at_utc'],
        'collection_method': 'read-only host, container, and database metadata queries',
        'host': host, 'docker': {'client_version': versions[0], 'server_version': versions[1],
                                'compose_version': command(['docker', 'compose', 'version', '--short'])},
        'containers': {service: docker_limits(service) for service in ('app', 'mariadb', 'mongo')},
        'application': runtime['application'], 'mariadb': runtime['mariadb'], 'mongodb': runtime['mongodb'],
    }
    if config['mariadb']['table_count'] != 14 or len(config['mongodb']['collections']) != 3:
        raise RuntimeError('Unexpected application schema inventory; no output written')
    serialized = json.dumps(config, indent=2, ensure_ascii=False, sort_keys=True, default=str) + '\n'
    # Defensive check before any artifact is written. Values are selected fields only.
    if re.search(r'(?i)(password|passwd|jwt_secret|database_url|mongo_uri|connection_string|://[^\s"\\]+@)', serialized):
        raise RuntimeError('Sensitive-looking field detected; no output written')
    report, summary = render(config)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'system_configuration.json').write_text(serialized, encoding='utf-8')
    (OUT / 'SYSTEM_CONFIGURATION.md').write_text(report, encoding='utf-8')
    (OUT / 'CONFIGURATION_SUMMARY_TABLES.md').write_text(summary, encoding='utf-8')
    print(f"Collected at {config['collected_at_utc']}: {len(config['mariadb']['tables'])} SQL tables, "
          f"{len(config['mongodb']['collections'])} MongoDB collections; 3 artifacts written.")


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired, ValueError, KeyError) as exc:
        print(f'Configuration collection failed: {type(exc).__name__}; details withheld', file=sys.stderr)
        sys.exit(1)
