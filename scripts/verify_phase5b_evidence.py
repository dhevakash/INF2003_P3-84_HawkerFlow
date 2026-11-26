"""Recompute Phase 5B completion checks from saved, redacted evidence."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'


def read(name):
    return json.loads((EVIDENCE / name).read_text(encoding='utf-8'))


def main():
    before = read('phase5b_before.json')
    probe = read('phase5b_write_probe.json')
    migration = read('phase5b_migration.json')
    rerun = read('phase5b_idempotency.json')
    final = read('phase5b_final_verify.json')
    local = read('phase5b_operational_preservation.json')
    names = ('reviews', 'profiles', 'external_examples')
    expected = {'reviews': 40, 'profiles': 50, 'external_examples': 1000}
    archive = ROOT / 'backups' / migration['backup']['file_name']
    yelp = final['destination_before']['collections']['external_examples']['dataset_summary']
    checks = {
        'backup_present_and_sha256_match': (archive.is_file() and archive.stat().st_size ==
                                             migration['backup']['bytes'] and
                                             hashlib.sha256(archive.read_bytes()).hexdigest() ==
                                             migration['backup']['sha256']),
        'before_audit_passed': before['status'] == 'passed',
        'atlas_initially_empty': before['destination_before']['collection_names'] == [],
        'probe_passed_and_cleaned': (probe['status'] == 'passed' and
                                     all(probe['write_probe'].values()) and
                                     probe['destination_before']['collection_names'] ==
                                     probe['destination_after']['collection_names'] == []),
        'first_copy_counts': (migration['status'] == 'passed' and
                              migration['inserted'] == expected),
        'idempotent_zero_insert': (rerun['status'] == 'passed' and
                                   rerun['idempotent_rerun'] and
                                   all(value == 0 for value in rerun['inserted'].values())),
        'source_unchanged_during_copy': migration['source_unchanged'],
        'final_verified': final['status'] == 'passed' and final['destination_matches_source'],
        'all_counts_and_fingerprints_equal': all(
            final['source_before']['collections'][name]['count'] == expected[name] and
            final['destination_before']['collections'][name]['count'] == expected[name] and
            final['comparison'][name]['fingerprint_equal']
            for name in names),
        'validators_and_indexes_equal': all(
            final['comparison'][name]['validator_equal'] and
            final['comparison'][name]['indexes_equal'] and
            final['comparison'][name]['destination_authoritative_validator'] and
            final['comparison'][name]['destination_required_indexes']
            for name in names),
        'all_yelp_source_rows_preserved': (yelp['unique_source_rows'] == 1000 and
                                            yelp['source_counts'] == {'UCI_YELP': 1000} and
                                            yelp == final['source_before']['collections']
                                            ['external_examples']['dataset_summary']),
        'local_operational_content_unchanged': (local['all_unchanged'] and
                                                 local['mariadb_tables_compared'] == 14 and
                                                 local['local_mongodb_collections_compared'] == 3),
        'no_uri_in_json_evidence': all(
            'mongodb+srv://' not in (EVIDENCE / name).read_text(encoding='utf-8')
            for name in ('phase5b_before.json', 'phase5b_write_probe.json',
                         'phase5b_migration.json', 'phase5b_idempotency.json',
                         'phase5b_final_verify.json', 'phase5b_operational_preservation.json')),
    }
    output = {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'checks': checks, 'passed': all(checks.values())}
    (EVIDENCE / 'phase5b_verification.json').write_text(
        json.dumps(output, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps({'passed': output['passed'], 'checks_passed': sum(checks.values()),
                      'checks_total': len(checks)}))
    raise SystemExit(0 if output['passed'] else 1)


if __name__ == '__main__':
    main()
