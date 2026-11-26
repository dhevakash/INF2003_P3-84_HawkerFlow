"""Validate Phase 5D raw evidence and render CSV, charts and report."""
import csv
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'
DOCS = ROOT / 'docs'
SIZES = (1000, 10000, 100000)
TARGETS = ('local', 'atlas')
COLORS = {'local': '#16746e', 'atlas': '#9d2940'}


def load(name):
    return json.loads((EVIDENCE / name).read_text(encoding='utf-8'))


def summary(values):
    ordered = sorted(values)
    return {'n': len(values), 'mean_ms': statistics.mean(values),
            'median_ms': statistics.median(values),
            'p95_ms': ordered[math.ceil(.95 * len(values))-1],
            'sample_stddev_ms': statistics.stdev(values),
            'min_ms': ordered[0], 'max_ms': ordered[-1]}


def write_csv(name, rows):
    if not rows:
        raise AssertionError('No rows for ' + name)
    with (EVIDENCE / name).open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plan_summary(plan):
    if not isinstance(plan, dict) or 'stages' not in plan:
        return {'available': False, 'reason': plan.get('unavailable_reason') if isinstance(plan, dict) else 'missing'}
    cursor = next((stage['$cursor'] for stage in plan['stages'] if '$cursor' in stage), {})
    winning = cursor.get('queryPlanner', {}).get('winningPlan', {})
    found, indexes = set(), set()
    def walk(value):
        if isinstance(value, dict):
            if value.get('stage') in ('COLLSCAN', 'IXSCAN'):
                found.add(value['stage'])
            if value.get('indexName'):
                indexes.add(value['indexName'])
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
    walk(winning)
    stats = cursor.get('executionStats', {})
    return {'available': True, 'scan_stage': ','.join(sorted(found)) or 'unreported',
            'indexes_used': ','.join(sorted(indexes)) or 'none',
            'documents_examined': stats.get('totalDocsExamined'),
            'keys_examined': stats.get('totalKeysExamined'),
            'server_execution_ms': stats.get('executionTimeMillis'),
            'final_stage_estimate_ms': plan['stages'][-1].get('executionTimeMillisEstimate')}


def markdown_table(headers, rows):
    return '\n'.join(['| ' + ' | '.join(headers) + ' |',
                      '| ' + ' | '.join('---' for _ in headers) + ' |',
                      *('| ' + ' | '.join(str(v) for v in row) + ' |' for row in rows)])


def save_chart(fig, stem):
    fig.tight_layout()
    for suffix in ('png', 'svg'):
        fig.savefig(EVIDENCE / f'{stem}.{suffix}', dpi=300, bbox_inches='tight')
    plt.close(fig)


def charts(operations, scales):
    opnames = ('create', 'read', 'update', 'delete', 'embedded_reply',
               'feedback_aggregation', 'yelp_sentiment_themes', 'ping')
    fig, axes = plt.subplots(1, 2, figsize=(14, 5), gridspec_kw={'width_ratios': [5, 3]})
    for ax, names, title in [(axes[0], opnames[:5], 'CRUD and embedded reply'),
                              (axes[1], opnames[5:], 'Analytics and connection ping')]:
        positions = range(len(names))
        for target, offset in [('local', -.19), ('atlas', .19)]:
            medians = [operations['measurements'][name]['statistics'][target]['median_ms'] for name in names]
            ax.bar([p+offset for p in positions], medians, width=.37, label=target.title(), color=COLORS[target])
        ax.set_xticks(list(positions), [n.replace('_', '\n') for n in names])
        ax.set_ylabel('Median client-observed latency (ms)')
        ax.set_title(title)
        ax.grid(axis='y', alpha=.2)
    axes[0].legend()
    save_chart(fig, 'phase5d_operations')

    fig, ax = plt.subplots(figsize=(9, 5.5))
    for target in TARGETS:
        for phase, style in [('baseline', '--o'), ('indexed', '-s')]:
            values = [scales[size]['phases'][phase]['statistics'][target]['median_ms'] for size in SIZES]
            ax.plot(SIZES, values, style, color=COLORS[target], linewidth=2,
                    label=f'{target.title()} {phase}')
    ax.set_xscale('log')
    ax.set_xticks(SIZES, [f'{n:,}' for n in SIZES])
    ax.set_xlabel('Review documents')
    ax.set_ylabel('Median client-observed aggregation latency (ms)')
    ax.set_title('Review-tag scalability: local MongoDB versus Atlas')
    ax.grid(alpha=.25)
    ax.legend()
    save_chart(fig, 'phase5d_scalability')

    names = ('feedback', 'yelp', 'reviews', 'customer_profile')
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, layer, title in [(axes[0], 'backend_ms', 'Backend processing'),
                             (axes[1], 'http_ms', 'HTTP client response')]:
        for target, offset in [('local', -.19), ('atlas', .19)]:
            values = [operations['api'][name]['statistics'][target][layer]['median_ms'] for name in names]
            ax.bar([p+offset for p in range(len(names))], values, width=.37,
                   color=COLORS[target], label=target.title())
        ax.set_xticks(list(range(len(names))), ['Feedback', 'Yelp', 'Reviews', 'Profile'])
        ax.set_ylabel('Median latency (ms)')
        ax.set_title(title)
        ax.grid(axis='y', alpha=.2)
    axes[0].legend()
    save_chart(fig, 'phase5d_api')


def main():
    config = load('phase5d_config.json')
    operations = load('phase5d_operations.json')
    scales = {size: load(f'phase5d_scale_{size}.json') for size in SIZES}
    baseline = load('phase5c_final_mongo.json')
    final_mongo = load('phase5d_final_mongo.json')
    final_local = load('phase5d_final_local.json')
    fallback = load('phase5d_fallback.json')
    checks = {}
    runs = [operations, *scales.values()]
    checks['all_runs_passed'] = all(run['result'] == 'passed' for run in runs)
    checks['five_warmups_thirty_measured'] = all(run['warmups'] == 5 and run['repetitions'] == 30 for run in runs)
    checks['temporary_cleanup'] = all(all(run['cleanup'].values()) for run in runs)
    checks['operational_preservation'] = all(run['operational_preserved'] and
        run['operational_before'] == run['operational_after'] for run in runs)
    checks['fixture_equivalence'] = operations['fixture_equivalence'] and all(
        run['fixture_equivalent'] for run in scales.values())
    checks['same_operational_fingerprints_as_phase5c'] = all(
        run['operational_before'][target][name]['fingerprint_sha256'] ==
        baseline[side]['collections'][name]['fingerprint_sha256']
        for run in runs for target, side in [('local', 'source_before'), ('atlas', 'destination_before')]
        for name in ('reviews', 'profiles', 'external_examples'))
    raw, stats, plans = [], [], []
    def add_samples(workload, operation, phase, scope, target, values, saved):
        calculated = summary(values)
        if len(values) != 30 or any(not math.isclose(calculated[key], saved[key], rel_tol=1e-10)
                                     for key in calculated):
            raise AssertionError('Statistics mismatch: ' + operation)
        for i, value in enumerate(values, 1):
            raw.append({'workload': workload, 'operation': operation, 'phase': phase,
                        'scope': scope, 'target': target, 'repetition': i, 'latency_ms': value})
        stats.append({'workload': workload, 'operation': operation, 'phase': phase,
                      'scope': scope, 'target': target, **calculated})
    for name, item in operations['measurements'].items():
        for target in TARGETS:
            add_samples('representative', name, 'none', 'db_client', target,
                        item['samples_ms'][target], item['statistics'][target])
    for name, item in operations['api'].items():
        if not item['result_equivalent']:
            raise AssertionError('API results differ')
        for target in TARGETS:
            for layer in ('backend_ms', 'http_ms'):
                add_samples('representative', name, 'none', layer, target,
                            item['samples'][target][layer], item['statistics'][target][layer])
    for size, run in scales.items():
        if run['rows'] != size:
            raise AssertionError('Size metadata mismatch')
        for phase, item in run['phases'].items():
            for target in TARGETS:
                add_samples(str(size), 'review_tag_aggregation', phase, 'db_client', target,
                            item['samples_ms'][target], item['statistics'][target])
                plans.append({'workload': size, 'operation': 'review_tag_aggregation', 'phase': phase,
                              'target': target, **plan_summary(item['plans'][target]),
                              'collection_bytes': item['storage'][target].get('storageSize'),
                              'index_bytes': item['storage'][target].get('totalIndexSize')})
    for target in TARGETS:
        for name, plan in operations['plans'][target].items():
            plans.append({'workload': 'representative', 'operation': name, 'phase': 'none',
                          'target': target, **plan_summary(plan),
                          'collection_bytes': None, 'index_bytes': None})
    checks['complete_measurement_rows'] = len(raw) == 1320 and len(stats) == 44
    checks['plan_evidence_present'] = all(row['available'] for row in plans)
    checks['server_status_limitation_recorded'] = config['configuration']['targets']['atlas']['server_status_available'] is False
    checks['atlas_explain_available'] = config['configuration']['targets']['atlas']['explain_execution_stats_available'] is True
    checks['final_local_atlas_consistent'] = final_mongo['status'] == 'passed' and final_mongo['destination_matches_source']
    checks['final_mariadb_and_local_mongo_unchanged'] = final_local['all_unchanged']
    checks['default_local_app_healthy'] = fallback['passed']
    if not all(checks.values()):
        raise AssertionError('Phase 5D verification failed: ' + ','.join(k for k,v in checks.items() if not v))
    write_csv('phase5d_raw_measurements.csv', raw)
    write_csv('phase5d_statistics.csv', stats)
    write_csv('phase5d_plan_summary.csv', plans)
    charts(operations, scales)
    verification = {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
                    'checks': checks, 'passed': True, 'raw_rows': len(raw),
                    'statistics_rows': len(stats), 'plan_rows': len(plans)}
    (EVIDENCE/'phase5d_verification.json').write_text(json.dumps(verification, indent=2) + '\n', encoding='utf-8')

    fmt = lambda x: f'{x:.2f}'
    op_rows = [(name.replace('_', ' '), *(fmt(operations['measurements'][name]['statistics'][target]['median_ms'])
               for target in TARGETS)) for name in operations['measurements']]
    scale_rows = [(f'{size:,}', phase, *(fmt(scales[size]['phases'][phase]['statistics'][target]['median_ms'])
                  for target in TARGETS)) for size in SIZES for phase in ('baseline','indexed')]
    index_rows = [(f'{size:,}', *(f"{(scales[size]['phases']['indexed']['statistics'][target]['median_ms'] / scales[size]['phases']['baseline']['statistics'][target]['median_ms'] - 1) * 100:+.1f}%"
                   for target in TARGETS)) for size in SIZES]
    api_rows = [(name.replace('_', ' '), *(fmt(operations['api'][name]['statistics'][target][layer]['median_ms'])
                for target, layer in [('local','backend_ms'),('atlas','backend_ms'),
                                      ('local','http_ms'),('atlas','http_ms')])) for name in operations['api']]
    c = config['configuration']
    atlas_bytes = c['targets']['atlas']['database_storage']['storage_plus_index_bytes']
    local_bytes = c['targets']['local']['database_storage']['storage_plus_index_bytes']
    lines = [
        '# Phase 5D: local MongoDB versus Atlas performance', '',
        f"Measured {operations['started_at_utc']} through {scales[100000]['completed_at_utc']} UTC in one Docker app client environment. This phase has 44 statistical rows and 1,320 timed observations. Five untimed warm-ups preceded 30 measurements per configuration. Both targets used identical fixture documents and query definitions; alternating order reduced fixed-order effects.", '',
        '## Configuration', '',
        markdown_table(('Property','Local MongoDB','Atlas'), [
            ('Server version', c['targets']['local']['version'], c['targets']['atlas']['version']),
            ('Deployment', 'Docker local standalone', 'Free/M0 shared 3-node replica set (user-supplied)'),
            ('Region', 'Same Docker host as client', 'AWS ap-southeast-1 (user-supplied)'),
            ('Application DB allocated storage + indexes at baseline', f'{int(local_bytes):,} bytes', f'{int(atlas_bytes):,} bytes'),
            ('ServerStatus', 'available', 'unavailable to application user'),
            ('executionStats explain', str(c['targets']['local']['explain_execution_stats_available']),
             str(c['targets']['atlas']['explain_execution_stats_available'])),
        ]), '',
        'The Atlas 512 MiB allowance is the Free tier limit, not a measured free-space reading. `dbStats` covers the authorised application database; cluster-wide utilisation and Atlas UI monitoring series were unavailable to this database user. Atlas storage engine could not be read through `serverStatus`; local reported WiredTiger. The same Python 3.12.16/PyMongo 4.19.0 process, container limits and local MariaDB served both targets. The client physical location was not measured; its configured timezone alone does not establish network distance. Full client configuration and collection storage appear in `evidence/phase5d_config.json`.', '',
        '## Representative operations', '',
        'Median client-observed database latency (ms):', '',
        markdown_table(('Operation','Local','Atlas'), op_rows), '',
        'Connection `ping` is reported separately. The database-client timings include PyMongo, communication, and result materialisation. Writes used each deployment’s default write concern; replication and shared-tier scheduling differ. The 1,000 genuine Yelp examples and 40 copied synthetic HawkerFlow feedback documents were read into matched temporary collections. All mutations targeted UUID-named fixtures.', '',
        '## HTTP application endpoints', '',
        'Median milliseconds from isolated loopback HTTP servers; backend timing is from request entry to response-start, whereas HTTP timing includes the full client response:', '',
        markdown_table(('Endpoint','Local backend','Atlas backend','Local HTTP','Atlas HTTP'), api_rows), '',
        'API responses were semantically equal after sorting unordered aggregation facets. Both backend servers used the same application code and local MariaDB. Timing instrumentation was enabled only on these temporary servers with `HF_BENCH_TIMING=1` and did not change the default app.', '',
        '## Review-tag scalability', '',
        'Median client-observed aggregation latency (ms):', '',
        markdown_table(('Documents','Index phase','Local','Atlas'), scale_rows), '',
        'Indexed median change relative to baseline (negative means lower latency):', '',
        markdown_table(('Documents','Local','Atlas'), index_rows), '',
        'Each size used the Phase 4B fixed seed and independent reference count, one temporary collection per target, five warm-ups and 30 measured repetitions per phase. Baseline retained `_id`; indexed added `(run_id, rating, tags)`. At 10,000 documents, the measured Atlas fixture used 704,512 allocated collection-and-index bytes after indexing; this supported the 100,000 attempt. The 100,000 indexed fixture used 6,787,072 bytes. Storage was checked every 10,000 inserted documents against an 80% stop threshold of the 512 MiB allowance. These database-level allocations are not a complete Atlas billing/storage metric.', '',
        '## Plans, interpretation and limits', '',
        'The raw JSON files contain MongoDB `explain` with `executionStats`; `evidence/phase5d_plan_summary.csv` extracts scan stages, index names, documents/keys examined and one explain execution time where reported. Server execution times are separate one-off explain observations, not 30-run latency averages. `evidence/phase5d_statistics.csv` includes mean, median, nearest-rank P95 (`ceil(0.95 × 30)` = observation 29), sample standard deviation (n−1), minimum and maximum for every target/layer; `evidence/phase5d_raw_measurements.csv` contains every timed sample.', '',
        'Measured differences reflect network path, TLS/driver work, server version, replica-set write acknowledgement, cache state, shared-tier scheduling and local host load. They cannot be assigned exclusively to network distance. Indexing did not consistently reduce this aggregation latency, and neither deployment was faster for every workload or size. Tests ran sequentially for one client and one trial per configuration, so they do not establish concurrent throughput, cold-cache behavior or statistical significance across days.', '',
        '## Preservation and verification', '',
        'All temporary collections were dropped. Exact fingerprints of all three operational collections matched Phase 5C before and after every run on both targets. A separate final read-only audit (`phase5d_final_mongo.json`) again found local/Atlas equality at 40 reviews, 50 profiles and 1,000 external examples, with matching validators and indexes. The MariaDB and local MongoDB preservation audit (`phase5d_final_local.json`) found all 14 MariaDB tables and all three local MongoDB collections unchanged against the Phase 4C baseline. The default app fallback check (`phase5d_fallback.json`) passed with 40 local reviews. `phase5d_verification.json` records the independent report checks.', '',
        'The first operation attempt stopped at API equality comparison because unordered aggregation facet arrays appeared in different orders. It cleaned up its fixtures and preserved operational fingerprints. The comparison was corrected to sort facet members semantically; the complete rerun passed. This was a test-harness issue, not an application regression. Local MongoDB remains the default application database. No Atlas purchase, configuration change, or operational write was made.', '',
        '## Reproduction and artifacts', '',
        'Run `scripts/benchmark_local_atlas.py` with the opt-in Compose override and `--mode config`, `--mode operations`, or `--mode scale --rows {1000,10000,100000}`; exact PowerShell commands are in `docs/ATLAS_PERFORMANCE_EVALUATION.md`. Generate tables/charts with `python scripts/report_local_atlas.py`. Raw JSON: `phase5d_config.json`, `phase5d_operations.json`, and `phase5d_scale_{1000,10000,100000}.json`. Charts: `phase5d_{operations,api,scalability}.{png,svg}` at 300 DPI for PNG, editable SVG.', ''
    ]
    (EVIDENCE/'PHASE5D_COMPLETION.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'passed': True, 'checks': len(checks), 'raw_rows': len(raw),
                      'statistics_rows': len(stats), 'plan_rows': len(plans)}))


if __name__ == '__main__':
    main()
