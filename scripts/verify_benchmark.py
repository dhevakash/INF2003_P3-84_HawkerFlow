"""Independent Phase 4B artifact and result-integrity checks."""
import csv
import json
import math
import random
import re
import statistics
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'
DOCS = ROOT / 'database' / 'documentation'
SIZES = (1000, 10000, 100000)
PHASES = ('baseline', 'indexed')
DBS = ('mariadb_ms', 'mongodb_ms')


def expected_for(size, seed):
    rng = random.Random(seed)
    tags = ('food', 'service', 'waiting-time', 'value', 'cleanliness')
    counts = {}
    for _ in range(size):
        rating = rng.randrange(1, 6)
        selected = rng.sample(tags, 2)
        if rating <= 2:
            for tag in selected:
                counts[tag] = counts.get(tag, 0) + 1
    return counts


runs = {}
for size in SIZES:
    files = list(EVIDENCE.glob(f'benchmark_{size}_*.json'))
    if len(files) != 1:
        raise SystemExit(f'Expected one raw run for {size}')
    runs[size] = json.loads(files[0].read_text(encoding='utf-8'))

checks = {}
checks['sizes_and_configurations'] = all(
    run['rows'] == size and set(run['phases']) == set(PHASES) and run['repetitions'] >= 30
    for size, run in runs.items())
checks['independent_reference'] = all(run['expected'] == expected_for(size, run['seed'])
                                      for size, run in runs.items())
checks['all_results_equivalent'] = all(
    phase['equivalent_results'] and phase['result'] == run['expected']
    for run in runs.values() for phase in run['phases'].values())
checks['all_30_samples_and_alternation'] = all(
    all(len(phase['samples_ms'][db]) == run['repetitions'] and
        all(isinstance(value, (int, float)) and value > 0 for value in phase['samples_ms'][db])
        for db in DBS) and
    all(order == (['mariadb_ms', 'mongodb_ms'] if i % 2 == 0 else ['mongodb_ms', 'mariadb_ms'])
        for i, order in enumerate(phase['execution_order']))
    for run in runs.values() for phase in run['phases'].values())
checks['statistics_recomputed'] = all(
    math.isclose(phase['statistics'][db]['mean_ms'], statistics.mean(phase['samples_ms'][db])) and
    math.isclose(phase['statistics'][db]['median_ms'], statistics.median(phase['samples_ms'][db])) and
    math.isclose(phase['statistics'][db]['p95_ms'], sorted(phase['samples_ms'][db])[math.ceil(.95*run['repetitions'])-1]) and
    math.isclose(phase['statistics'][db]['sample_stddev_ms'], statistics.stdev(phase['samples_ms'][db]))
    for run in runs.values() for phase in run['phases'].values() for db in DBS)
checks['plans_and_storage_present'] = all(
    phase['plans']['mariadb_explain'] and phase['plans']['mariadb_analyze_format_json'] and
    phase['plans']['mongodb_execution_stats'] and phase['storage']['mariadb'] and phase['storage']['mongodb']
    for run in runs.values() for phase in run['phases'].values())
checks['temporary_objects_removed'] = all(all(run['cleanup'].values()) for run in runs.values())
checks['operational_fingerprints_unchanged'] = all(
    run['operational_records_preserved'] and run['preservation_before'] == run['preservation_after']
    for run in runs.values())
first = runs[1000]['preservation_before']
checks['fingerprints_consistent_across_sizes'] = all(run['preservation_before'] == first for run in runs.values())
baseline = json.loads((DOCS/'system_configuration.json').read_text(encoding='utf-8'))
checks['phase4a_counts_preserved'] = all(
    first['sql'][name]['count'] == item['exact_rows'] for name, item in baseline['mariadb']['tables'].items()) and all(
    first['mongo'][name]['count'] == item['exact_documents'] for name, item in baseline['mongodb']['collections'].items())
checks['csv_row_counts'] = len(list(csv.DictReader((EVIDENCE/'phase4b_raw_measurements.csv').open(encoding='utf-8')))) == 360 and \
    len(list(csv.DictReader((EVIDENCE/'phase4b_statistics.csv').open(encoding='utf-8')))) == 12 and \
    len(list(csv.DictReader((EVIDENCE/'phase4b_plan_summary.csv').open(encoding='utf-8')))) == 12
checks['charts_and_report_present'] = all(path.exists() and path.stat().st_size > 0 for path in [
    DOCS/'PERFORMANCE_EVALUATION.md', *(EVIDENCE/f'phase4b_{name}.{ext}' for name in ('scalability', 'index_effect')
                                      for ext in ('png', 'svg'))])
text = '\n'.join(path.read_text(encoding='utf-8') for path in [
    *EVIDENCE.glob('benchmark_*.json'), *EVIDENCE.glob('phase4b_*.csv'), DOCS/'PERFORMANCE_EVALUATION.md'])
checks['no_secret_or_email_patterns'] = re.search(
    r'(?i)(password|passwd|jwt_secret|database_url|mongo_uri|connection_string|'
    r'://[^\s"\\]+@|[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})', text) is None
result = {'verified_at_utc': datetime.now(timezone.utc).isoformat(), 'checks': checks,
          'passed': all(checks.values()), 'sizes': SIZES, 'measured_samples': 360,
          'note': 'Fingerprints cover all 14 operational SQL tables and all three application MongoDB collections.'}
path = EVIDENCE/'phase4b_verification.json'
path.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
print(f"{sum(checks.values())}/{len(checks)} verification checks passed")
if not result['passed']:
    raise SystemExit(1)
