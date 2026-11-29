"""Collect certificate/renewal metadata without reading private key contents."""
from datetime import datetime,timezone
import hashlib,json
from pathlib import Path
import subprocess


def command(args):
    result=subprocess.run(args,capture_output=True,text=True)
    if result.returncode: raise RuntimeError('Release metadata command failed: '+args[0])
    return result.stdout.strip()


root=Path.home()/'hawkerflow'
command(['sudo','systemctl','start','hawkerflow-certbot-renew.service'])
result={'checked_at_utc':datetime.now(timezone.utc).isoformat(),
        'certbot_version':command(['sudo','/opt/hawkerflow-certbot/bin/certbot','--version']),
        'certificate_metadata':command(['sudo','openssl','x509','-in','/etc/letsencrypt/live/hawkerflow-ip/cert.pem','-noout','-issuer','-dates','-ext','subjectAltName','-fingerprint','-sha256']),
        'certificate_chain_and_ip_verified':subprocess.run(['sudo','openssl','verify','-CApath','/etc/ssl/certs','-untrusted','/etc/letsencrypt/live/hawkerflow-ip/chain.pem','-purpose','sslserver','-verify_ip','3.27.224.75','/etc/letsencrypt/live/hawkerflow-ip/cert.pem'],capture_output=True).returncode==0,
        'renew_timer':command(['systemctl','show','hawkerflow-certbot-renew.timer','-p','ActiveState','-p','UnitFileState','-p','NextElapseUSecRealtime','-p','LastTriggerUSec']),
        'renew_service':command(['systemctl','show','hawkerflow-certbot-renew.service','-p','Result','-p','ExecMainStatus']),
        'nginx_configuration_valid':subprocess.run(['sudo','nginx','-t'],capture_output=True).returncode==0,
        'nginx_source_sha256':hashlib.sha256((root/'deployment/nginx/hawkerflow-ip.conf').read_bytes()).hexdigest(),
        'app_js_sha256':hashlib.sha256((root/'app/static/app.js').read_bytes()).hexdigest(),
        'certificate_private_key_mode':command(['sudo','stat','-Lc','%a','/etc/letsencrypt/live/hawkerflow-ip/privkey.pem']),
        'certificate_private_key_owner_uid':command(['sudo','stat','-Lc','%u','/etc/letsencrypt/live/hawkerflow-ip/privkey.pem']),
        'private_readiness':json.loads(command(['curl','--fail','--silent','http://127.0.0.1:8080/api/ready'])),
        'api_docs_disabled':command(['curl','--silent','--output','/dev/null','--write-out','%{http_code}','https://3.27.224.75/docs'])=='404'}
(root/'evidence/phase7e_release_metadata.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
