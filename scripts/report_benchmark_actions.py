"""Render Phase 4C latency tables and charts from the verified isolated run."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT/'evidence'
DOCS = ROOT/'database'/'documentation'


def load():
    candidates = []
    for path in EVIDENCE.glob('phase4c_raw_hf_perf_*.json'):
        run = json.loads(path.read_text(encoding='utf-8'))
        if 'test_integrity' in run:
            candidates.append((path, run))
    if not candidates:
        raise RuntimeError('No integrity-checked Phase 4C run found')
    path, run = max(candidates, key=lambda pair: pair[1]['completed_at_utc'])
    assert run['operational_preserved'] and all(run['cleanup'].values())
    assert len(run['operations']) == 20 and run['repetitions'] >= 30
    return path, run


def rows(run):
    samples, summaries = [], []
    for operation, data in run['operations'].items():
        layers = [('database_client', data['samples_ms'], data['statistics'])] if data['scope'] == 'database_client' else [
            ('backend_processing', data['backend_samples_ms'], data['backend_statistics']),
            ('http_client', data['http_samples_ms'], data['http_statistics'])]
        for layer, values, statistics in layers:
            for i, value in enumerate(values, 1):
                samples.append({'run_id': run['isolated_database_id'], 'operation': operation,
                                'layer': layer, 'repetition': i, 'latency_ms': value})
            summaries.append({'operation': operation, 'layer': layer, **statistics})
    return samples, summaries


def plan_rows(run):
    def sql_tables(value):
        found = []
        def walk(node):
            if isinstance(node, dict):
                table = node.get('table')
                if isinstance(table, dict) and table.get('table_name'):
                    found.append(table)
                for child in node.values():
                    walk(child)
            elif isinstance(node, list):
                for child in node:
                    walk(child)
        walk(value)
        return found
    def mongo_indexes(value):
        found = set()
        def walk(node):
            if isinstance(node, dict):
                if node.get('stage') == 'IXSCAN' and node.get('indexName'):
                    found.add(node['indexName'])
                for child in node.values():
                    walk(child)
            elif isinstance(node, list):
                for child in node:
                    walk(child)
        walk(value)
        return ', '.join(sorted(found)) or 'none'
    result = []
    for name, evidence in run['server_execution_evidence']['mariadb'].items():
        plan = evidence.get('analyze_format_json')
        tables = sql_tables(plan) if plan else []
        result.append({'database': 'MariaDB', 'query': name,
                       'server_diagnostic_time_ms': plan.get('query_block', {}).get('r_total_time_ms') if plan else None,
                       'time_kind': 'ANALYZE FORMAT=JSON query_block.r_total_time_ms',
                       'rows_or_documents_examined': ', '.join(
                           f"{t['table_name']}:{round((t.get('r_rows') or 0)*(t.get('r_loops') or 0))}"
                           for t in tables) or None,
                       'indexes_used': ', '.join(f"{t['table_name']}:{t['key']}" for t in tables if t.get('key')) or 'none',
                       'keys_examined': None,
                       'unavailable_reason': evidence.get('unavailable_reason')})
    for name, evidence in run['server_execution_evidence']['mongodb'].items():
        if 'unavailable_reason' in evidence:
            result.append({'database': 'MongoDB', 'query': name, 'server_diagnostic_time_ms': None,
                           'time_kind': 'final aggregation stage executionTimeMillisEstimate',
                           'rows_or_documents_examined': None, 'indexes_used': None, 'keys_examined': None,
                           'unavailable_reason': evidence['unavailable_reason']})
            continue
        stages = evidence.get('stages', [])
        cursor = next((stage['$cursor'] for stage in stages if '$cursor' in stage), {})
        execution = cursor.get('executionStats', {})
        result.append({'database': 'MongoDB', 'query': name,
                       'server_diagnostic_time_ms': stages[-1].get('executionTimeMillisEstimate') if stages else None,
                       'time_kind': 'final aggregation stage executionTimeMillisEstimate',
                           'rows_or_documents_examined': execution.get('totalDocsExamined'),
                           'indexes_used': mongo_indexes(cursor.get('queryPlanner', {}).get('winningPlan', {})),
                       'keys_examined': execution.get('totalKeysExamined'), 'unavailable_reason': None})
    return result


def write_csv(path, items):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(items[0]))
        writer.writeheader(); writer.writerows(items)


def md_table(headers, rows):
    cell = lambda x: 'Unavailable' if x is None else str(x)
    return '\n'.join(['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join('---' for _ in headers) + ' |'] +
                     ['| ' + ' | '.join(cell(x) for x in row) + ' |' for row in rows])


def chart(summaries):
    lookup = {(x['operation'], x['layer']): x for x in summaries}
    plt.rcParams.update({'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False})
    fig, ax = plt.subplots(figsize=(10, 5.5), constrained_layout=True)
    actions = ('create', 'read', 'update', 'delete')
    x = list(range(4))
    for offset, db, color in [(-.2, 'mariadb', '#9d2940'), (.2, 'mongodb', '#16746e')]:
        values = [lookup[f'{db}_{action}', 'database_client']['median_ms'] for action in actions]
        ax.bar([n+offset for n in x], values, width=.38, label=db.upper(), color=color)
    ax.set_xticks(x, [a.title() for a in actions])
    ax.set(ylabel='Median database-client latency (ms)', title='Isolated CRUD operation latency (30 repetitions each)')
    ax.grid(axis='y', alpha=.25)
    ax.legend()
    for ext in ('png', 'svg'):
        fig.savefig(EVIDENCE/f'phase4c_crud.{ext}', dpi=300)
    plt.close(fig)

    analytical = [('mariadb_sales_analytics', 'SQL sales'), ('mariadb_inventory_forecast', 'SQL forecast'),
                  ('mongodb_feedback_aggregation', 'Mongo feedback'),
                  ('mongodb_yelp_sentiment_themes', 'Mongo Yelp')]
    fig, ax = plt.subplots(figsize=(10, 5.7), constrained_layout=True)
    values = [lookup[name, 'database_client']['median_ms'] for name, _ in analytical]
    ax.bar(range(4), values, color=['#9d2940', '#bb6474', '#16746e', '#59a39e'])
    ax.set_xticks(range(4), [label for _, label in analytical])
    ax.set(yscale='log', ylabel='Median database-client latency (ms, log scale)',
           title='Application analytical query latency (30 repetitions each)')
    ax.grid(axis='y', alpha=.25)
    for ext in ('png', 'svg'):
        fig.savefig(EVIDENCE/f'phase4c_analytics.{ext}', dpi=300)
    plt.close(fig)

    api = [('api_sales_analytics', 'Sales'), ('api_inventory_forecast', 'Forecast'),
           ('api_feedback_aggregation', 'Feedback'), ('api_yelp_sentiment_themes', 'Yelp'),
           ('api_checkout', 'Checkout'), ('api_embedded_reply', 'Reply')]
    fig, ax = plt.subplots(figsize=(12, 5.8), constrained_layout=True)
    x = list(range(len(api)))
    backend = [lookup[name, 'backend_processing']['median_ms'] for name, _ in api]
    http = [lookup[name, 'http_client']['median_ms'] for name, _ in api]
    ax.bar([i-.2 for i in x], backend, width=.38, label='Backend processing', color='#16746e')
    ax.bar([i+.2 for i in x], http, width=.38, label='Client-observed HTTP', color='#9d2940')
    ax.set_xticks(x, [label for _, label in api])
    ax.set(ylabel='Median latency (ms)', title='Isolated real-HTTP API action latency (30 repetitions each)')
    ax.legend(); ax.grid(axis='y', alpha=.25)
    for ext in ('png', 'svg'):
        fig.savefig(EVIDENCE/f'phase4c_api.{ext}', dpi=300)
    plt.close(fig)


def render(path, run, summaries, plans):
    stat_rows = [(x['operation'], x['layer'], f"{x['mean_ms']:.3f}", f"{x['median_ms']:.3f}",
                  f"{x['p95_ms']:.3f}", f"{x['sample_stddev_ms']:.3f}", f"{x['min_ms']:.3f}",
                  f"{x['max_ms']:.3f}") for x in summaries]
    plan_table = [(x['database'], x['query'], x['server_diagnostic_time_ms'],
                   x['rows_or_documents_examined'], x['indexes_used'], x['keys_examined'],
                   x['unavailable_reason']) for x in plans]
    intro = ('# Phase 4C individual database operation and application latency\n\n'
             f"Measured {run['started_at_utc']} to {run['completed_at_utc']} UTC, using the "
             '`database/documentation/system_configuration.json` Phase 4A baseline. '
             f"Raw run: `evidence/{path.name}`. The final run has 20 operations, five warm-ups and "
             '30 measured repetitions per operation. API actions have paired backend and HTTP observations.')
    sections = [intro,
        '## Report-ready latency table\n\n' + md_table(
            ('Operation', 'Layer', 'Mean ms', 'Median ms', 'P95 ms', 'Sample SD ms', 'Min ms', 'Max ms'), stat_rows),
        'P95 is nearest rank: the 29th sorted observation of 30; standard deviation uses n−1. '
        'The raw CSV has one row per observed layer and repetition. DB-client times include driver and '
        'communication plus result materialization. Checkout/analytics service calls also include application '
        'logic. Backend processing covers ASGI entry to response start. HTTP time covers the loopback '
        'request through complete response receipt on a persistent `httpx` connection. These layers overlap '
        'and must not be added or directly equated.',
        '## Database server diagnostic execution evidence\n\n' + md_table(
            ('DBMS', 'Query', 'Diagnostic time ms', 'Rows/docs examined', 'Indexes used',
             'Index keys examined', 'Unavailable reason'), plan_table),
        'MariaDB timings come from one `ANALYZE FORMAT=JSON` query execution per listed SELECT; full '
        'traditional EXPLAIN and ANALYZE plans are in the raw JSON. MariaDB rows are listed per plan table '
        'as `r_rows × r_loops`; derived-table counts may overlap base-table work. MariaDB does not expose a '
        'comparable keys-examined counter in these plans. '
        'MongoDB times are final-stage `executionTimeMillisEstimate` from one `explain` execution; cursor '
        '`totalDocsExamined` and `totalKeysExamined` are separately recorded. No comparable aggregate '
        'server time was available for the measured CRUD writes, embedded reply or multi-statement checkout. '
        'Diagnostic executions are separate from and not interchangeable with 30-sample client observations.',
        '## Fixtures and method\n\n'
        'The runner created one UUID-named dedicated MariaDB database and one MongoDB database. MariaDB '
        'used the authoritative 14 SQLAlchemy tables and existing sales views. Synthetic fixtures contained '
        'one branch, customer, staff user, menu item, ingredient, recipe and stock row. Seventy untimed '
        'checkout fixtures produced 70 orders and synthetic feedback reviews. The test MongoDB external '
        'collection received a read-only copy of all 1,000 genuine UCI Yelp examples; no Yelp source record '
        'was updated. CRUD operations used separate disposable ingredient/profile records. Checkout and '
        'embedded-reply writes each used unique IDs, so all 30 measured calls performed actual writes. '
        'Sales, forecast, feedback and Yelp analytics called the existing application services. '
        'The temporary API server used the same routes and dedicated databases, with a temporary ASGI '
        '`Server-Timing` wrapper enabled only for that process. It recorded durations, never request bodies, '
        'review text or credentials. No persistent production middleware or database configuration changed.',
        '## Transaction and preservation verification\n\n'
        'After the direct and API measurements, the isolated SQL database held 140 orders, 140 order '
        'lines, 140 stock movements and 140 loyalty transactions. The test stock balance was 9,720.000 '
        'from a 10,000.000 opening balance, and customer points were 700. All 70 synthetic reviews had '
        'one embedded reply; the external collection held 1,000 Yelp examples. The dedicated SQL and MongoDB '
        'databases were removed, and the runner reported exact before/after fingerprints unchanged for all '
        '14 operational SQL tables and three application MongoDB collections. Temporary grants were revoked '
        'by the host orchestrator.',
        '## Limitations\n\n'
        'This is one isolated run per action on a shared development host. Only one branch, customer and '
        'menu item were seeded, so sales and forecast plans do not represent large production datasets. '
        'MariaDB CRUD uses SQLAlchemy sessions and commits; MongoDB CRUD uses PyMongo commands on profile '
        'documents, so the chart compares application actions with different schemas and transaction costs, '
        'not identical DBMS primitives. The API client ran on the same container loopback interface as the '
        'temporary server; internet and browser rendering latency are excluded. Single diagnostic EXPLAIN '
        'executions are not distributions. No CPU profiling, concurrency load or heavy benchmark was run.',
        '## Reproduction\n\n'
        'From the repository root: `python scripts/run_benchmark_actions.py`, then '
        '`python scripts/report_benchmark_actions.py` and `python scripts/verify_benchmark_actions.py`. '
        'The orchestrator uses MariaDB root access within its container to create and grant only the exact '
        'temporary database, then revokes that grant and drops the database in `finally`. It does not print '
        'credentials, URLs or sensitive payloads. Raw JSON, raw/summary CSV and 300-dpi PNG/SVG charts are '
        'saved under `evidence/`. The earlier `phase4c_raw_hf_perf_fc895b6809c6.json` was a successful '
        'pilot that preceded the added test-transaction integrity assertions; the final report tables use '
        'only the integrity-checked run.',
    ]
    (DOCS/'APPLICATION_LATENCY_ANALYSIS.md').write_text('\n\n'.join(sections)+'\n', encoding='utf-8')


def main():
    path, run = load()
    raw, summaries = rows(run)
    plans = plan_rows(run)
    assert len(raw) == 780 and len(summaries) == 26
    write_csv(EVIDENCE/'phase4c_raw_measurements.csv', raw)
    write_csv(EVIDENCE/'phase4c_latency_statistics.csv', summaries)
    write_csv(EVIDENCE/'phase4c_server_plans.csv', plans)
    chart(summaries)
    render(path, run, summaries, plans)
    print(f'{len(raw)} layer observations, {len(summaries)} statistics rows, {len(plans)} diagnostic plans')


if __name__ == '__main__':
    main()
