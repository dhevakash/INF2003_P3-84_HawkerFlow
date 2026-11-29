"""Collect whitelisted deployment metadata; never emit Docker environments/log bodies."""
from datetime import datetime, timezone
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def command(args):
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError('Metadata command failed: ' + args[0])
    return result.stdout.strip()


home = Path.home()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',choices=('phase7d_runtime.json','phase7e_runtime.json'),default='phase7d_runtime.json')
args = parser.parse_args()
services = {}
for service in ('app', 'mariadb'):
    name = f'hawkerflow_production-{service}-1'
    info = json.loads(command(['sudo', 'docker', 'inspect', name]))[0]
    state, config = info['State'], info['HostConfig']
    image = json.loads(command(['sudo', 'docker', 'image', 'inspect', info['Image']]))[0]
    log_result = subprocess.run(['sudo', 'docker', 'logs', '--tail', '500', name], capture_output=True, text=True)
    logs = log_result.stdout + '\n' + log_result.stderr
    warning_patterns = ('io_uring', 'memory.pressure', 'Access denied', 'Aborted connection',
                        'proxies_priv', 'skip-name-resolve', 'O_TMPFILE', 'innodb', 'deprecated')
    warning_categories = {}
    for line in logs.splitlines():
        if re.search(r'\bWARN(?:ING)?\b|\[Warning\]', line, re.I):
            category = next((p for p in warning_patterns if p.lower() in line.lower()), 'other_unclassified')
            warning_categories[category] = warning_categories.get(category, 0) + 1
    services[service] = {
        'status': state['Status'], 'health': state.get('Health', {}).get('Status'),
        'oom_killed': state['OOMKilled'], 'restart_count': info['RestartCount'],
        'restart_policy': config['RestartPolicy']['Name'], 'memory_limit_bytes': config['Memory'],
        'memory_plus_swap_limit_bytes': config['MemorySwap'], 'nano_cpus': config['NanoCpus'],
        'readonly_rootfs': config['ReadonlyRootfs'], 'security_options': config['SecurityOpt'],
        'cap_drop': config['CapDrop'], 'user': info['Config']['User'],
        'ports': info['NetworkSettings']['Ports'], 'image_id': info['Image'],
        'image_architecture': image['Architecture'], 'image_repo_digests': image.get('RepoDigests', []),
        'log_lines_checked': len(logs.splitlines()),
        'error_or_traceback_lines': sum(bool(re.search(r'\bERROR\b|Traceback', line)) for line in logs.splitlines()),
        'warning_lines': sum(bool(re.search(r'\bWARN(?:ING)?\b|\[Warning\]', line, re.I)) for line in logs.splitlines()),
        'warning_categories': [label for label in ('io_uring', 'O_TMPFILE', 'memory.pressure') if label in logs],
        'warning_category_counts': warning_categories,
        'communication_warning_reason_counts': {
            reason: sum(reason in line for line in logs.splitlines())
            for reason in ('Got an error reading communication packets', 'Got timeout reading communication packets',
                           'This connection closed normally without authentication')},
        'log_contents_not_recorded': True,
    }
probe_code = '''import json,platform,os,importlib.metadata as m
from sqlalchemy import text
from app.database import engine,SessionLocal
from app.config import APP_ENV
from app.models import Customer,Order
from app.nosql import mongo_db
with engine.connect() as c:
    row=c.execute(text("SELECT VERSION(), @@innodb_buffer_pool_size, @@max_connections, @@transaction_isolation")).one()
with SessionLocal() as s:
    orders={row.id:(row.customer_id,row.branch_id) for row in s.query(Order).all()}
    customers={row.id for row in s.query(Customer).all()}
engine.dispose()
db=mongo_db()
reviews=list(db.reviews.find({}, {'customer_id':1,'branch_id':1,'order_id':1}))
missing=sum(doc.get('customer_id') not in customers or doc.get('order_id') not in orders or orders.get(doc.get('order_id'))!=(doc.get('customer_id'),doc.get('branch_id')) for doc in reviews)
profiles=sum(doc.get('customer_id') not in customers for doc in db.profiles.find({}, {'customer_id':1}))
print(json.dumps({'app_environment':APP_ENV,'python':platform.python_version(),'architecture':platform.machine(),'workers':os.getenv('WEB_CONCURRENCY','1'),'package_versions':{k:m.version(k) for k in ('fastapi','SQLAlchemy','PyMySQL','pymongo','vaderSentiment','uvicorn')},'mariadb':{'version':row[0],'innodb_buffer_pool_bytes':row[1],'max_connections':row[2],'transaction_isolation':row[3]},'invalid_cross_database_review_links':missing,'invalid_profile_customer_links':profiles,'atlas_version':db.client.admin.command('buildInfo').get('version')}))
'''
runtime = json.loads(command(['sudo', 'docker', 'exec', 'hawkerflow_production-app-1', 'python', '-c', probe_code]))
stats = command(['sudo', 'docker', 'stats', '--no-stream', '--format', '{{json .}}',
                 'hawkerflow_production-app-1', 'hawkerflow_production-mariadb-1'])
ufw = command(['sudo', 'ufw', 'status', 'verbose'])
firewall = {'active': ufw.startswith('Status: active'), 'default_deny_incoming': 'deny (incoming)' in ufw,
            'ssh_source_restricted_rule_present': 'HawkerFlow administrator SSH' in ufw,
            'administrator_source_address_redacted': True,
            'rollback_timer_active': subprocess.run(['systemctl', 'is-active', '--quiet', 'hawkerflow-firewall-rollback.timer']).returncode == 0}
encrypted = {}
for manifest_path in (home / 'hawkerflow-encrypted-backups').glob('*.manifest.json'):
    manifest = json.loads(manifest_path.read_text())
    path = manifest_path.parent / manifest['archive_file']
    encrypted[path.name] = {'bytes': path.stat().st_size,
                            'sha256_matches': hashlib.sha256(path.read_bytes()).hexdigest() == manifest['encrypted_sha256']}
result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'services': services, 'runtime': runtime,
          'point_in_time_docker_stats': [json.loads(line) for line in stats.splitlines()],
          'docker_version': command(['sudo', 'docker', 'version', '--format', '{{.Server.Version}}']),
          'compose_version': command(['sudo', 'docker', 'compose', 'version', '--short']),
          'nginx_version': subprocess.run(['nginx', '-v'],capture_output=True,text=True).stderr.strip(),
          'firewall': firewall, 'secret_directory_mode': oct((home/'hawkerflow-private').stat().st_mode & 0o777),
          'all_runtime_secret_file_modes_0600': all(path.stat().st_mode & 0o777 == 0o600 for path in (home/'hawkerflow-private').iterdir() if path.is_file()),
          'encrypted_off_host_backup_checks': encrypted,
          'public_holding_status': command(['curl','--silent','--output','/dev/null','--write-out','%{http_code}','http://127.0.0.1/']),
          'private_readiness_status': command(['curl','--silent','--output','/dev/null','--write-out','%{http_code}','http://127.0.0.1:8080/api/ready'])}
(home/'hawkerflow/evidence'/args.output).write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
