"""Validate Phase 4A artifacts against the Phase 3 preserved-count baseline."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'database' / 'documentation'
configuration = json.loads((DOCS / 'system_configuration.json').read_text(encoding='utf-8'))
baseline = json.loads((DOCS / 'phase3-preservation.json').read_text(encoding='utf-8'))
files = ('system_configuration.json', 'SYSTEM_CONFIGURATION.md', 'CONFIGURATION_SUMMARY_TABLES.md')
content = '\n'.join((DOCS / name).read_text(encoding='utf-8') for name in files)
checks = {
    'all_artifacts_nonempty': all((DOCS / name).stat().st_size > 0 for name in files),
    'fourteen_sql_tables': len(configuration['mariadb']['tables']) == 14,
    'three_mongo_collections': set(configuration['mongodb']['collections']) == {'reviews', 'profiles', 'external_examples'},
    'sql_counts_match_phase3': all(
        configuration['mariadb']['tables'][name]['exact_rows'] == item['after_on_original_columns']['count']
        for name, item in baseline['sql'].items()),
    'mongo_counts_match_phase3': all(
        configuration['mongodb']['collections'][name]['exact_documents'] == item['after']['count']
        for name, item in baseline['mongo'].items()),
    'sql_indexes_present_for_every_table': all(name in configuration['mariadb']['indexes']
                                                for name in configuration['mariadb']['tables']),
    'mongo_indexes_and_validators_present': all(
        item['indexes'] and isinstance(item['validator'], dict) and '$jsonSchema' in item['validator']
        for item in configuration['mongodb']['collections'].values()),
    'timestamps_present': bool(configuration['collected_at_utc'] and configuration['runtime_collected_at_utc']),
    'no_secret_or_email_patterns_in_artifacts': not re.search(
        r'(?i)(password|passwd|jwt_secret|database_url|mongo_uri|connection_string|'
        r'://[^\s"\\]+@|[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})', content),
}
evidence = {
    'checked_at_utc': datetime.now(timezone.utc).isoformat(),
    'configuration_collected_at_utc': configuration['collected_at_utc'],
    'baseline': 'database/documentation/phase3-preservation.json',
    'checks': checks,
    'passed': all(checks.values()),
    'note': 'Count equality supports preservation; this phase did not compute fresh record-content hashes.'
}
path = ROOT / 'evidence' / 'phase4a-configuration-verification.json'
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
print(f"{sum(checks.values())}/{len(checks)} checks passed; evidence: {path.relative_to(ROOT)}")
if not evidence['passed']:
    raise SystemExit(1)
