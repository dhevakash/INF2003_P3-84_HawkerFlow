"""Verify Phase 4C raw measurements, cleanup and operational preservation."""
import csv
import json
import math
import re
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_benchmark_actions import root_sql
EVIDENCE = ROOT/'evidence'
DOCS = ROOT/'database'/'documentation'
files = list(EVIDENCE.glob('phase4c_raw_hf_perf_*.json'))
runs = [json.loads(path.read_text(encoding='utf-8')) for path in files]
finals = [run for run in runs if 'test_integrity' in run]
if not finals:
    raise SystemExit('No integrity-checked final run found')
run = max(finals, key=lambda item: item['completed_at_utc'])
baseline = json.loads((DOCS/'system_configuration.json').read_text(encoding='utf-8'))
checks = {}
checks['twenty_operations_30_repetitions'] = len(run['operations']) == 20 and run['repetitions'] == 30 and run['warmups'] == 5
direct = {k:v for k,v in run['operations'].items() if v['scope'] == 'database_client'}
api = {k:v for k,v in run['operations'].items() if v['scope'] == 'real_loopback_http'}
checks['operation_coverage'] = len(direct) == 14 and len(api) == 6 and all(
    f'{database}_{action}' in direct for database in ('mariadb','mongodb')
    for action in ('create','read','update','delete'))
checks['positive_complete_samples'] = all(len(v['samples_ms']) == 30 and all(x > 0 for x in v['samples_ms'])
                                          for v in direct.values()) and all(
    len(v['http_samples_ms']) == len(v['backend_samples_ms']) == 30 and
    all(x > 0 for x in v['http_samples_ms']+v['backend_samples_ms']) for v in api.values())
checks['backend_below_http_each_request'] = all(
    all(backend <= http + .003 for backend, http in zip(v['backend_samples_ms'], v['http_samples_ms']))
    for v in api.values())
def stats_ok(values, saved):
    ordered = sorted(values)
    return all(math.isclose(saved[key], actual) for key, actual in {
        'mean_ms': statistics.mean(values), 'median_ms': statistics.median(values),
        'p95_ms': ordered[math.ceil(.95*len(values))-1],
        'sample_stddev_ms': statistics.stdev(values),
        'min_ms': ordered[0], 'max_ms': ordered[-1]}.items())
checks['statistics_recomputed'] = all(stats_ok(v['samples_ms'], v['statistics']) for v in direct.values()) and all(
    stats_ok(v['http_samples_ms'], v['http_statistics']) and
    stats_ok(v['backend_samples_ms'], v['backend_statistics']) for v in api.values())
integrity = run['test_integrity']
checks['transactional_fixture_integrity'] = all(v == 140 for v in integrity['sql_counts'].values()) and \
    integrity['stock_quantity'] == '9720.000' and integrity['customer_points'] == 700 and \
    integrity['replied_reviews'] == integrity['review_count'] == 70 and integrity['yelp_count'] == 1000
checks['server_plans_present'] = len(run['server_execution_evidence']['mariadb']) == 5 and \
    len(run['server_execution_evidence']['mongodb']) == 2 and all(
        'analyze_format_json' in item for item in run['server_execution_evidence']['mariadb'].values()) and all(
        'stages' in item for item in run['server_execution_evidence']['mongodb'].values())
checks['operational_fingerprints_unchanged'] = all(r['operational_before'] == r['operational_after'] and
    r['operational_preserved'] for r in runs)
checks['operational_fingerprints_consistent_between_runs'] = all(
    r['operational_before'] == run['operational_before'] for r in runs)
checks['phase4a_counts_match'] = all(run['operational_before']['sql'][name]['count'] == value['exact_rows']
    for name,value in baseline['mariadb']['tables'].items()) and all(
    run['operational_before']['mongo'][name]['count'] == value['exact_documents']
    for name,value in baseline['mongodb']['collections'].items())
checks['temporary_cleanup_recorded'] = all(all(r['cleanup'].values()) for r in runs)
names = [r['isolated_database_id'] for r in runs]
if not all(re.fullmatch(r'hf_perf_[0-9a-f]{12}', name) for name in names):
    raise SystemExit('Unexpected temporary database identifier')
def count(sql):
    return int(root_sql(sql).splitlines()[-1].strip())
list_sql = ','.join(f"'{name}'" for name in names)
checks['temporary_sql_databases_absent_live'] = count(
    f'SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME IN ({list_sql})') == 0
checks['temporary_grants_revoked_live'] = count(
    f'SELECT COUNT(*) FROM mysql.db WHERE Db IN ({list_sql})') == 0
checks['csv_row_counts'] = len(list(csv.DictReader((EVIDENCE/'phase4c_raw_measurements.csv').open(encoding='utf-8')))) == 780 and \
    len(list(csv.DictReader((EVIDENCE/'phase4c_latency_statistics.csv').open(encoding='utf-8')))) == 26 and \
    len(list(csv.DictReader((EVIDENCE/'phase4c_server_plans.csv').open(encoding='utf-8')))) == 7
charts = [EVIDENCE/f'phase4c_{kind}.{ext}' for kind in ('crud','analytics','api') for ext in ('png','svg')]
checks['report_and_charts_present'] = (DOCS/'APPLICATION_LATENCY_ANALYSIS.md').stat().st_size > 0 and all(
    path.exists() and path.stat().st_size > 0 for path in charts)
texts = '\n'.join(path.read_text(encoding='utf-8') for path in [
    *files, *EVIDENCE.glob('phase4c_*.csv'), DOCS/'APPLICATION_LATENCY_ANALYSIS.md'])
checks['no_secret_or_personal_patterns'] = re.search(
    r'(?i)(password|passwd|jwt_secret|database_url|mongo_uri|connection_string|'
    r'://[^\s"\\]+@|[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})', texts) is None
result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'checks': checks,
          'passed': all(checks.values()), 'final_run': run['isolated_database_id'],
          'notes': 'Live SQL database/grant cleanup checked with root inside MariaDB container; root password not exported.'}
(EVIDENCE/'phase4c_verification.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
print(f"{sum(checks.values())}/{len(checks)} checks passed")
if not result['passed']:
    raise SystemExit(1)
