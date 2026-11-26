"""Render Phase 4B tables and charts from immutable raw benchmark JSON."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'
DOCS = ROOT / 'database' / 'documentation'
SIZES = (1000, 10000, 100000)
DBS = ('mariadb', 'mongodb')
PHASES = ('baseline', 'indexed')


def load():
    runs = {}
    for size in SIZES:
        paths = list(EVIDENCE.glob(f'benchmark_{size}_*.json'))
        if len(paths) != 1:
            raise RuntimeError(f'Expected one raw run for {size}; found {len(paths)}')
        run = json.loads(paths[0].read_text(encoding='utf-8'))
        assert run['rows'] == size and run['repetitions'] >= 30
        assert run['operational_records_preserved'] and all(run['cleanup'].values())
        assert all(run['phases'][p]['equivalent_results'] for p in PHASES)
        runs[size] = run
    return runs


def sql_tables(plan):
    block = plan['query_block']
    loop = block['filesort']['temporary_table']['nested_loop']
    return [item['table'] for item in loop]


def mongo_cursor(plan):
    return next(stage['$cursor'] for stage in plan['stages'] if '$cursor' in stage)


def mongo_index_names(plan):
    names = set()
    def walk(value):
        if isinstance(value, dict):
            if value.get('stage') == 'IXSCAN' and value.get('indexName'):
                names.add(value['indexName'])
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
    walk(mongo_cursor(plan)['queryPlanner']['winningPlan'])
    return sorted(names)


def mongo_scan_stage(plan):
    found = []
    def walk(value):
        if isinstance(value, dict):
            if value.get('stage') in ('COLLSCAN', 'IXSCAN'):
                found.append(value['stage'])
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
    walk(mongo_cursor(plan)['queryPlanner']['winningPlan'])
    return ', '.join(found) or 'Unavailable'


def create_rows(runs):
    raw, stats, plans = [], [], []
    for size, run in runs.items():
        for phase in PHASES:
            item = run['phases'][phase]
            for db in DBS:
                key = db + '_ms'
                for i, latency in enumerate(item['samples_ms'][key], 1):
                    raw.append({'rows': size, 'phase': phase, 'database': db,
                                'repetition': i, 'client_latency_ms': latency,
                                'execution_order': ','.join(item['execution_order'][i-1]),
                                'run_id': run['run_id'], 'started_at_utc': run['started_at_utc']})
                row = {'rows': size, 'phase': phase, 'database': db,
                       **item['statistics'][key], 'run_id': run['run_id']}
                baseline = run['phases']['baseline']['statistics'][key]['median_ms']
                row['median_change_vs_baseline_pct'] = (row['median_ms'] / baseline - 1) * 100
                first = runs[1000]['phases'][phase]['statistics'][key]['median_ms']
                row['median_scale_vs_1000x'] = row['median_ms'] / first
                stats.append(row)
            sql_plan = item['plans']['mariadb_analyze_format_json']
            sql_rows = sql_tables(sql_plan) if sql_plan else []
            sql_est = item['plans']['mariadb_explain']
            plans.append({'rows': size, 'phase': phase, 'database': 'mariadb',
                          'access_method': ', '.join(t.get('access_type', '') for t in sql_rows),
                          'indexes_used': ', '.join(t.get('key') or 'none' for t in sql_rows),
                          'estimated_rows_by_table': ', '.join(str(t.get('rows')) for t in sql_est),
                          'actual_rows_examined_by_table': ', '.join(
                              str(round((t.get('r_rows') or 0) * (t.get('r_loops') or 0))) for t in sql_rows),
                          'keys_examined': None, 'database_explain_time_ms': sql_plan['query_block'].get('r_total_time_ms') if sql_plan else None,
                          'database_time_kind': 'ANALYZE FORMAT=JSON query block, one diagnostic invocation',
                          'data_metric': 'MariaDB DATA_LENGTH allocated bytes',
                          'data_bytes': sum(v['DATA_LENGTH'] or 0 for v in item['storage']['mariadb'].values()),
                          'allocated_storage_bytes': None,
                          'index_bytes': sum(v['INDEX_LENGTH'] or 0 for v in item['storage']['mariadb'].values())})
            mongo = item['plans']['mongodb_execution_stats']
            cursor = mongo_cursor(mongo)
            execution = cursor['executionStats']
            final_stage = mongo['stages'][-1]
            plans.append({'rows': size, 'phase': phase, 'database': 'mongodb',
                          'access_method': mongo_scan_stage(mongo),
                          'indexes_used': ', '.join(mongo_index_names(mongo)) or 'none',
                          'estimated_rows_by_table': None,
                          'actual_rows_examined_by_table': execution.get('totalDocsExamined'),
                          'keys_examined': execution.get('totalKeysExamined'),
                          'database_explain_time_ms': final_stage.get('executionTimeMillisEstimate'),
                          'database_time_kind': 'final aggregation stage executionTimeMillisEstimate, one explain invocation',
                          'data_metric': 'MongoDB size logical bytes',
                          'data_bytes': item['storage']['mongodb'].get('size'),
                          'allocated_storage_bytes': item['storage']['mongodb'].get('storageSize'),
                          'index_bytes': item['storage']['mongodb'].get('totalIndexSize')})
    return raw, stats, plans


def write_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def md_table(headers, rows):
    cell = lambda value: 'Unavailable' if value is None else str(value)
    return '\n'.join(['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join('---' for _ in headers) + ' |'] +
                     ['| ' + ' | '.join(cell(value) for value in row) + ' |' for row in rows])


def charts(stats):
    lookup = {(r['rows'], r['phase'], r['database']): r for r in stats}
    plt.rcParams.update({'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False})
    colors = {'mariadb': '#9d2940', 'mongodb': '#16746e'}
    fig, ax = plt.subplots(figsize=(11, 6), constrained_layout=True)
    for db in DBS:
        for phase, style in (('baseline', '--o'), ('indexed', '-s')):
            ys = [lookup[size, phase, db]['median_ms'] for size in SIZES]
            ax.plot(SIZES, ys, style, color=colors[db], linewidth=2, markersize=7,
                    label=f'{db.upper()} {phase}')
    ax.set(xscale='log', yscale='log', xlabel='Generated review records (log scale)',
           ylabel='Median client-observed query latency (ms, log scale)',
           title='Review-tag aggregation scalability (30 measured runs per point)')
    ax.set_xticks(SIZES, labels=['1,000', '10,000', '100,000'])
    ax.grid(True, alpha=.25, which='both')
    ax.legend(ncol=2)
    for suffix in ('png', 'svg'):
        fig.savefig(EVIDENCE / f'phase4b_scalability.{suffix}', dpi=300)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.7), sharey=True, constrained_layout=True)
    for ax, db in zip(axes, DBS):
        x = range(len(SIZES))
        baseline = [lookup[size, 'baseline', db]['median_ms'] for size in SIZES]
        indexed = [lookup[size, 'indexed', db]['median_ms'] for size in SIZES]
        ax.bar([v-.2 for v in x], baseline, width=.38, label='Baseline', color='#9fa8ad')
        ax.bar([v+.2 for v in x], indexed, width=.38, label='Indexed', color=colors[db])
        ax.set_xticks(list(x), ['1,000', '10,000', '100,000'])
        ax.set_yscale('log')
        ax.set_xlabel('Generated review records')
        ax.set_title(db.upper())
        ax.grid(axis='y', alpha=.25)
        for j, size in enumerate(SIZES):
            change = lookup[size, 'indexed', db]['median_change_vs_baseline_pct']
            ax.annotate(f'{change:+.1f}%', (j+.2, indexed[j]), xytext=(0, 4),
                        textcoords='offset points', ha='center', fontsize=9)
    axes[0].set_ylabel('Median client-observed query latency (ms, log scale)')
    axes[0].legend()
    fig.suptitle('Workload-specific index effect (negative percentage = faster)')
    for suffix in ('png', 'svg'):
        fig.savefig(EVIDENCE / f'phase4b_index_effect.{suffix}', dpi=300)
    plt.close(fig)


def report(runs, stats, plans):
    rows = []
    for r in stats:
        rows.append((f"{r['rows']:,}", r['database'], r['phase'], f"{r['mean_ms']:.3f}",
                     f"{r['median_ms']:.3f}", f"{r['p95_ms']:.3f}", f"{r['sample_stddev_ms']:.3f}",
                     f"{r['min_ms']:.3f}", f"{r['max_ms']:.3f}", f"{r['median_change_vs_baseline_pct']:+.1f}%",
                     f"{r['median_scale_vs_1000x']:.2f}×"))
    plan_rows = [(f"{r['rows']:,}", r['database'], r['phase'], r['access_method'], r['indexes_used'],
                  r['actual_rows_examined_by_table'], r['keys_examined'], r['database_explain_time_ms'],
                  r['data_bytes'], r['data_metric'], r['allocated_storage_bytes'], r['index_bytes']) for r in plans]
    lines = [
        '# Phase 4B matched review-tag aggregation benchmark',
        f"Executed {runs[1000]['started_at_utc']} to {runs[100000]['completed_at_utc']} UTC. "
        'Configuration baseline: `database/documentation/system_configuration.json` '
        f"(collected {json.loads((DOCS/'system_configuration.json').read_text())['collected_at_utc']}).",
        '## Client-observed latency',
        md_table(('Records', 'DBMS', 'Phase', 'Mean ms', 'Median ms', 'P95 ms', 'Sample SD ms',
                  'Min ms', 'Max ms', 'Index Δ median', 'Scale vs 1k'), rows),
        'P95 uses nearest rank: sort 30 samples and take rank ceil(0.95 × 30) = 29 (one-based). '
        'Standard deviation uses n−1. Index change is (indexed median / baseline median − 1) × 100; '
        'negative means faster. Scale is each median divided by the corresponding 1,000-record median.',
        '## Execution-plan and storage summary',
        md_table(('Records', 'DBMS', 'Phase', 'Access', 'Index used', 'Rows/docs examined',
                  'Keys examined', 'Explain time ms', 'Data bytes', 'Data measure', 'Allocated bytes', 'Index bytes'), plan_rows),
        'MariaDB rows examined are per plan table (comma-separated), computed from `r_rows × r_loops` '
        'in `ANALYZE FORMAT=JSON`; traditional EXPLAIN estimates are in the plan-summary CSV. MariaDB '
        'does not report comparable keys-examined here. Its plan time is `query_block.r_total_time_ms` '
        'from one diagnostic execution. MongoDB document/key counts come from the cursor executionStats; '
        'its time is the final aggregation stage `executionTimeMillisEstimate` from one explain execution. '
        'Those diagnostic times have different instrumentation and are not the 30-sample client latencies. '
        'MariaDB DATA_LENGTH is server-reported allocated size for both benchmark tables, including clustered '
        'primary keys, and can lag recent inserts; '
        'INDEX_LENGTH excludes those clustered keys. MongoDB `size` is logical document bytes, whereas '
        '`storageSize` is allocated disk bytes. The server reported only 4 KiB allocated for the live '
        '100,000-document collection while writes were still cached, so that figure is not a durable '
        'post-flush footprint. The two DBMS storage figures are not directly comparable.',
        '## Method',
        'The existing `scripts/benchmark.py` workload was extended. Seed 20261002 generated identical '
        'rating/tag records in 1,000-record batches. A separate Python loop calculated the reference tag '
        'counts for reviews rated 1–2. SQL stores tags in a normalized child table; MongoDB stores the same '
        'tags in an array. Both queries group and count the same tags. Every phase was compared with the '
        'reference before timing and after every timed query. Each phase used five untimed warm-ups and '
        '30 measured repetitions, alternating SQL-first and MongoDB-first order. Baseline always preceded '
        'index creation. The MariaDB secondary index was `(run_id, rating, review_id)`; the MongoDB '
        'multikey index was `(run_id, rating, tags)`. The primary keys and MongoDB `_id` index remained '
        'in baseline. All benchmark objects had unique names and were removed after each size.',
        '## Interpretation and limits',
        'At 1,000 and 10,000 records, both added indexes increased median client latency. At 100,000, '
        'the MariaDB index reduced median latency while the MongoDB index had a small measured effect. '
        'Plans show that indexes reduced the records examined by the selective rating predicate, but '
        'index traversal, lookup and grouping costs remain. A single run per size, fixed baseline-before-index '
        'order, shared host activity, differing SQL/document layouts and caching limit causal or universal '
        'DBMS conclusions. The optional 1,000,000-record run was omitted because the Phase 4A host had '
        'about 1 GiB available RAM; the required 100,000-record level completed. No server settings changed.',
        '## Reproduction and evidence',
        'From the repository root, for each `N` in `1000 10000 100000`: '
        '`Get-Content scripts/benchmark.py -Raw | docker compose exec -T app python - --rows N --repetitions 30`. '
        'Copy each reported JSON from `/code/evidence` with `docker compose cp app:/code/evidence/<filename> evidence/<filename>`. '
        'Then run `python scripts/report_benchmark.py`. Raw JSON contains all timings, orders, plans, '
        'storage, fingerprints and timestamps; CSV and 300-dpi PNG/SVG figures are in `evidence/`. '
        'All three runs report temporary-object cleanup and identical before/after operational fingerprints '
        'across 14 SQL tables and three MongoDB collections.',
    ]
    (DOCS/'PERFORMANCE_EVALUATION.md').write_text('\n\n'.join(lines)+'\n', encoding='utf-8')


def main():
    runs = load()
    raw, stats, plans = create_rows(runs)
    assert len(raw) == 3*2*2*30 and len(stats) == 12 and len(plans) == 12
    write_csv(EVIDENCE/'phase4b_raw_measurements.csv', raw)
    write_csv(EVIDENCE/'phase4b_statistics.csv', stats)
    write_csv(EVIDENCE/'phase4b_plan_summary.csv', plans)
    charts(stats)
    report(runs, stats, plans)
    print(f'{len(raw)} raw samples, {len(stats)} statistics rows, {len(plans)} plan rows; report and charts written')


if __name__ == '__main__':
    main()
