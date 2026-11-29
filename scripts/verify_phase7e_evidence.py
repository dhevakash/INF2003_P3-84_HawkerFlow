"""Offline verification/consolidation of actual release evidence; no new experiments."""
import ast
from datetime import datetime,timezone
import hashlib,json
from pathlib import Path
import re,ssl,subprocess

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/'evidence'


def read(name): return json.loads((EVIDENCE/name).read_text(encoding='utf-8'))


def main():
    files=('phase7e_public_api.json','phase7e_api_checks.json','phase7e_atlas_api_checks.json',
           'phase7e_sql_fixture.json','phase7e_browser_checks.json','phase7e_preservation.json',
           'phase7e_restart_verification.json','phase7e_release_metadata.json',
           'phase7e_account_rotation.json','phase7e_sql_fixture_cleanup.json','phase7e_runtime.json')
    reports={name:read(name) for name in files}
    checks={}
    counts={}
    for name,expected in [('phase7e_public_api.json',72),('phase7e_api_checks.json',25),('phase7e_atlas_api_checks.json',59),
                          ('phase7e_sql_fixture.json',25),('phase7e_browser_checks.json',16)]:
        r=reports[name]
        counts[name]=len(r['checks'])
        checks[name]=r['passed'] and len(r['checks'])==expected and all(c['passed'] for c in r['checks'])
    checks['data_preservation']=reports['phase7e_preservation.json']['passed']
    checks['restart_persistence']=reports['phase7e_restart_verification.json']['passed']
    rotation=reports['phase7e_account_rotation.json']
    checks['all_rotated_passwords_verified_and_old_tokens_rejected']=rotation['passed'] and rotation['accounts_rotated']==rotation['unique_random_passwords']==rotation['new_password_hash_verification_count']==rotation['obsolete_tokens_rejected']==54
    local=read('phase7e_local_final.json')
    original=read('phase7d_source_before.json')
    checks['local_sql_unchanged']=local['mariadb']['tables']==original['mariadb']['tables'] and local['mariadb']['views']==original['mariadb']['views']
    checks['local_mongo_unchanged']=local['mongodb']['collections']==original['mongodb']['collections']
    metadata=reports['phase7e_release_metadata.json']
    checks['certificate_chain_ip_and_private_key_permissions']=metadata['certificate_chain_and_ip_verified'] and metadata['certificate_private_key_mode']=='600' and metadata['certificate_private_key_owner_uid']=='0'
    checks['renewal_timer_enabled_and_service_successful']=all(s in metadata['renew_timer'] for s in ('ActiveState=active','UnitFileState=enabled')) and all(s in metadata['renew_service'] for s in ('Result=success','ExecMainStatus=0'))
    issuance=read('phase7e_certificate_preparation.json')
    checks['issuance_and_simulated_renewal']=issuance['exit_code']==0 and 'all simulated renewals succeeded' in issuance['stdout']
    checks['source_matches_deployed_patch']=metadata['app_js_sha256']==hashlib.sha256((ROOT/'app/static/app.js').read_bytes()).hexdigest() and metadata['nginx_source_sha256']==hashlib.sha256((ROOT/'deployment/nginx/hawkerflow-ip.conf').read_bytes()).hexdigest()
    runtime=reports['phase7e_runtime.json']
    checks['containers_healthy_and_no_oom']=all(s['health']=='healthy' and not s['oom_killed'] for s in runtime['services'].values())
    checks['cross_database_links_valid']=runtime['runtime']['invalid_cross_database_review_links']==runtime['runtime']['invalid_profile_customer_links']==0
    checks['private_readiness_both_databases']=metadata['private_readiness']['sql']==metadata['private_readiness']['mongo']=='connected'
    backup_records={}
    for name in ('phase7e_runtime_secrets_20261129.hfenc','phase7e_production_sql_20261129.hfenc'):
        path=ROOT/'backups'/name
        manifest=json.loads(path.with_suffix(path.suffix+'.manifest.json').read_text())
        checks[name]=hashlib.sha256(path.read_bytes()).hexdigest()==manifest['encrypted_sha256'] and manifest['authenticated_roundtrip_passed'] and manifest['tamper_rejection_passed']
        backup_records[name]={key:manifest[key] for key in ('encrypted_bytes','encrypted_sha256','authenticated_roundtrip_passed','tamper_rejection_passed','recovery_key_uploaded')}
    paths=[ROOT/'scripts'/name for name in ('rotate_production_accounts.py','verify_public_release.py','verify_release_preservation.py','verify_release_sql_fixture.py','backup_production_sql.py','verify_phase7e_evidence.py','backup_ec2_runtime_secrets.py')]
    paths+=list((ROOT/'deployment/ec2').glob('*.py'))
    for path in paths: ast.parse(path.read_text(encoding='utf-8'),filename=str(path))
    checks['python_syntax']=True
    shells=list((ROOT/'deployment/ec2').glob('*.sh'))
    checks['bash_syntax']=all(subprocess.run(['C:/Program Files/Git/bin/bash.exe','-n',str(p)],capture_output=True).returncode==0 for p in shells)
    docs=('README.md','docs/TEAM_SETUP.md','docs/STATUS.md','docs/PHASE7E_SECURE_PUBLIC_RELEASE.md','evidence/PHASE7E_COMPLETION.md','evidence/EVIDENCE_INDEX.md')
    broken=[]
    for name in docs:
        for target in re.findall(r'\]\(([^)]+)\)',(ROOT/name).read_text(encoding='utf-8')):
            target=target.split('#')[0]
            if target and '://' not in target:
                resolved=(ROOT/Path(name).parent/target).resolve()
                if not resolved.exists() and resolved != EVIDENCE/'phase7e_release_evidence.json':
                    broken.append({'file':name,'target':target})
    checks['documentation_links']=not broken
    checks['private_files_git_ignored']=all(subprocess.run(['git','check-ignore','--quiet',str(ROOT/name)],capture_output=True).returncode==0 for name in ('secrets/production_demo_credentials.json','backups/phase7d_backup_recovery.key','backups/phase7e_runtime_secrets_20261129.hfenc','backups/phase7e_production_sql_20261129.hfenc'))
    result={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'passed':all(checks.values()),'checks':checks,
            'scope':'Saved release evidence; offline; no databases, SSH, benchmarks or password output',
            'task1_pushed_commit':'0bf40aa145bc9bdd49dd23c5faccce9c2e3fd34c','public_url':'https://3.27.224.75/',
            'functional_assertion_counts_by_layer':counts,'rotation':{k:rotation[k] for k in ('accounts_rotated','unique_random_passwords','password_entropy_bits','obsolete_tokens_rejected','only_password_hash_and_session_version_changed')},
            'sql_rows':sum(reports['phase7e_preservation.json']['sql_row_counts'].values()),'mongo_counts':reports['phase7e_preservation.json']['mongo_counts'],
            'certificate_issuer_and_dates':metadata['certificate_metadata'],'renewal_timer':metadata['renew_timer'],
            'point_in_time_docker_stats':runtime['point_in_time_docker_stats'],'app_image_digest':runtime['services']['app']['image_id'],
            'encrypted_backup_verification':backup_records,
            'source_sha256':{name:hashlib.sha256((EVIDENCE/name).read_bytes()).hexdigest() for name in files},
            'python_files_parsed':len(paths),'shell_files_parsed':len(shells),'broken_links':broken,
            'limitations':['Counts are functional assertions, not independent benchmark requests.','Source snapshots and private recovery material remain local and excluded from Git.','Certificate trust was tested at the evidence timestamp; future validity requires actual renewal.']}
    (EVIDENCE/'phase7e_release_evidence.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({'passed':result['passed'],'checks':len(checks),'failed':[k for k,v in checks.items() if not v],'broken_links':broken}))
    raise SystemExit(0 if result['passed'] else 1)


if __name__=='__main__': main()
