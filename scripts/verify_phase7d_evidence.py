"""Recheck saved Phase 7D evidence without connecting to databases or benchmarking."""
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT/'evidence'


def read(name):
    return json.loads((EVIDENCE/name).read_text(encoding='utf-8'))


def mongo_equal(a, b):
    return set(a['collections']) == set(b['collections']) and all(
        a['collections'][name][key] == b['collections'][name][key]
        for name in a['collections']
        for key in ('count','fingerprint_sha256','validator_sha256','indexes','validation_level','validation_action'))


def main():
    checks = {}
    before = read('phase7d_source_before.json')
    local = read('phase7d_source_final.json')
    restored = read('phase7d_restored.json')
    final = read('phase7d_production_final.json')
    for label, target in [('local_final',local), ('restored',restored), ('production_final',final)]:
        checks[label+'_all_sql_content_and_metadata'] = before['mariadb']['tables'] == target['mariadb']['tables'] and before['mariadb']['views'] == target['mariadb']['views']
        checks[label+'_mongo_content_validators_and_indexes'] = mongo_equal(before['mongodb'],target['mongodb'])
    checks['fourteen_tables_two_views'] = len(final['mariadb']['tables']) == 14 and len(final['mariadb']['views']) == 2
    checks['expected_mongo_counts'] = {n:v['count'] for n,v in final['mongodb']['collections'].items()} == {'reviews':40,'profiles':50,'external_examples':1000}
    customers = read('phase7d_customers_restored.json')['customers']
    checks['fifty_reconciled_names_and_emails_preserved'] = customers == read('phase7d_customers_before.json')['customers'] and len(customers) == 50 and all(c['desired_email_pair'] and c['expected_name'] for c in customers.values())
    for file, count in [('phase7d_api_checks.json',25),('phase7d_atlas_api_checks.json',59)]:
        report = read(file)
        checks[file] = report['passed'] and len(report['checks']) == count and all(c['passed'] for c in report['checks'])
    runtime = read('phase7d_runtime.json')
    checks['healthy_arm64_without_oom_or_restarts'] = all(s['health']=='healthy' and s['image_architecture']=='arm64' and not s['oom_killed'] and s['restart_count']==0 for s in runtime['services'].values())
    checks['cross_database_links_valid'] = runtime['runtime']['invalid_cross_database_review_links'] == runtime['runtime']['invalid_profile_customer_links'] == 0
    checks['public_boundary'] = read('phase7d_public_boundary.json')['passed']
    transfer = read('phase7d_transfer_final.json')
    checks['all_sixty_one_transferred_files_match_local'] = len(transfer['current_files_sha256']) == 61 and all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==value for name,value in transfer['current_files_sha256'].items())
    checks['temporary_plaintext_transfer_removed'] = transfer['plaintext_sql_staging_copy_removed']
    checks['recovery_key_not_uploaded'] = not transfer['recovery_key_uploaded']
    for name in transfer['encrypted_backups']:
        path = ROOT/'backups'/name
        manifest = json.loads(path.with_suffix(path.suffix+'.manifest.json').read_text())
        checks[name+'_authenticated_roundtrip_and_tamper_rejection'] = manifest['authenticated_roundtrip_passed'] and manifest['tamper_rejection_passed']
        checks[name+'_local_and_remote_checksums'] = hashlib.sha256(path.read_bytes()).hexdigest() == manifest['encrypted_sha256'] == transfer['encrypted_backups'][name]['sha256']
    key = ROOT/'backups/phase7d_backup_recovery.key'
    checks['recovery_key_present_32_bytes_and_git_ignored'] = key.stat().st_size == 32 and subprocess.run(['git','check-ignore','--quiet',str(key)],cwd=ROOT).returncode == 0
    patterns = [r'mongodb(?:\+srv)?://[^\s"<>]+:[^\s"<>]+@', r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----', r'eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}']
    json_files = sorted(EVIDENCE.glob('phase7d_*.json'))
    checks['saved_phase7d_json_has_no_credential_uri_private_key_or_jwt_pattern'] = not any(re.search(pattern,path.read_text(encoding='utf-8')) for path in json_files for pattern in patterns)
    paths = [ROOT/'scripts'/name for name in ('phase7d_remote.py','encrypt_deployment_backup.py','backup_ec2_runtime_secrets.py','package_ec2_application.py','verify_ec2_operations.py','verify_phase5c_atlas_app.py','check_ec2_public_boundary.py','verify_phase7d_evidence.py')]
    paths += list((ROOT/'deployment/ec2').glob('*.py'))
    for path in paths:
        ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
    checks['python_syntax'] = True
    bash = Path('C:/Program Files/Git/bin/bash.exe')
    shell_files = list((ROOT/'deployment/ec2').glob('*.sh'))
    checks['bash_syntax'] = all(subprocess.run([str(bash),'-n',str(path)],capture_output=True).returncode==0 for path in shell_files)
    checks['production_compose_config'] = subprocess.run(['docker','compose','-f','compose.production.yaml','-f','compose.ec2.yaml','config','--quiet'],cwd=ROOT,capture_output=True).returncode == 0
    result = {'checked_at_utc':datetime.now(timezone.utc).isoformat(), 'passed':all(checks.values()),'checks':checks,
              'counts':{'sql_tables':len(final['mariadb']['tables']),'sql_rows':sum(t['content']['count'] for t in final['mariadb']['tables'].values()),'sql_views':len(final['mariadb']['views']), 'api_checks':84,'python_files_parsed':len(paths),'shell_files_parsed':len(shell_files),'json_evidence_files_scanned':len(json_files)},
              'limitations':['Pattern scan is not a complete security audit.','Snapshots demonstrate equality at their recorded times; subsequent writes require reconciliation.']}
    (EVIDENCE/'phase7d_verification.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
