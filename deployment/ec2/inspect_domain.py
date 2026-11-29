"""Read-only Phase 8D collection; run locally with the authorised SSH identity.

No login requests, renewal commands, database queries or remote writes.
Only the three public Nginx configuration files and selected metadata are read.
"""
import argparse
import hashlib
import http.client
import ipaddress
import json
from pathlib import Path
import re
import socket
import ssl
import subprocess
from datetime import datetime, timezone

import certifi


REMOTE = r'''
import hashlib, json, subprocess
from pathlib import Path
files = {}
for path in ['/etc/nginx/sites-available/hawkerflow', '/etc/nginx/sites-available/hawkerflow-domain', '/etc/nginx/conf.d/cloudflare-realip.conf']:
    value = subprocess.check_output(['sudo', 'cat', path], text=True)
    files[path] = value
def run(args):
    p = subprocess.run(args, text=True, capture_output=True)
    return {'exit_code': p.returncode, 'stdout': p.stdout.strip(), 'stderr': p.stderr.strip()}
print(json.dumps({'files': files,
    'enabled_sites': {p.name: str(p.resolve()) for p in Path('/etc/nginx/sites-enabled').iterdir() if p.is_symlink()},
    'nginx_test': run(['sudo','nginx','-t']),
    'services': run(['systemctl','is-active','nginx','hawkerflow-certbot-renew.timer']),
    'timer': run(['systemctl','cat','hawkerflow-certbot-renew.timer']),
    'renew_service': run(['systemctl','cat','hawkerflow-certbot-renew.service']),
    'deploy_hook': run(['sudo','cat','/etc/letsencrypt/renewal-hooks/deploy/hawkerflow-nginx']),
    'certbot_version': run(['/opt/hawkerflow-certbot/bin/certbot','--version']),
    'certificates': {name: run(['sudo','openssl','x509','-in','/etc/letsencrypt/live/'+name+'/cert.pem','-noout','-dates','-subject','-issuer','-fingerprint','-sha256']) for name in ['hawkerflow-ip','hawkerflow-domain']},
    'private_readiness_status': run(['curl','--silent','--output','/dev/null','--write-out','%{http_code}','http://127.0.0.1:8080/api/ready'])
}))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--identity', required=True)
    args = parser.parse_args()
    result = subprocess.run(['ssh', '-i', args.identity, '-o', 'BatchMode=yes', '-o',
        'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=12', 'ubuntu@3.27.224.75',
        'python3', '-'], input=REMOTE.encode(), capture_output=True, check=True)
    remote = json.loads(result.stdout)
    mapping = {'/etc/nginx/sites-available/hawkerflow': 'hawkerflow-ip.conf',
        '/etc/nginx/sites-available/hawkerflow-domain': 'hawkerflow-domain.conf',
        '/etc/nginx/conf.d/cloudflare-realip.conf': 'cloudflare-realip.conf'}
    config_hashes = {}
    for source, value in remote.pop('files').items():
        # Never export credentials or key material, even if unexpectedly inserted.
        if re.search(r'BEGIN .*PRIVATE KEY|mongodb(?:\+srv)?://|password\s*[=:]|Bearer\s+[\w.-]+', value, re.I):
            raise ValueError('Unexpected sensitive configuration; export refused')
        target = Path('deployment/nginx') / mapping[source]
        target.write_text(value, encoding='utf-8', newline='\n')
        config_hashes[source] = {'repository_path': target.as_posix(),
            'sha256': hashlib.sha256(value.encode()).hexdigest()}
    context = ssl.create_default_context(cafile=certifi.where())
    records = []
    for host in ['hawkerflow.app', '3.27.224.75']:
        for path in ['/', '/api/ready', '/api/health', '/docs', '/redoc', '/openapi.json']:
            conn = http.client.HTTPSConnection(host, context=context, timeout=20)
            conn.request('GET', path)
            response = conn.getresponse()
            headers = {k.lower(): v for k,v in response.getheaders()}
            records.append({'host': host, 'path': path, 'status': response.status,
                'http_version': response.version / 10,
                'headers': {k: headers[k] for k in ['server','cf-ray','strict-transport-security',
                    'x-content-type-options','referrer-policy','x-frame-options','location'] if k in headers}})
            response.read()
            conn.close()
        conn = http.client.HTTPConnection(host, timeout=20)
        conn.request('GET', '/')
        response = conn.getresponse()
        records.append({'host': host, 'scheme': 'http', 'path': '/', 'status': response.status,
            'location': response.getheader('Location')})
        response.read()
        conn.close()
    tls = {}
    for label, hostname in [('edge','hawkerflow.app'), ('domain_origin','hawkerflow.app'), ('ip_fallback','3.27.224.75')]:
        destination = '3.27.224.75' if label != 'edge' else hostname
        with socket.create_connection((destination,443), timeout=20) as raw:
            with context.wrap_socket(raw, server_hostname=hostname) as stream:
                cert = stream.getpeercert()
                tls[label] = {'hostname_validated': hostname, 'protocol': stream.version(),
                    'issuer': cert['issuer'], 'not_before': cert['notBefore'], 'not_after': cert['notAfter'],
                    'sha256': hashlib.sha256(stream.getpeercert(binary_form=True)).hexdigest()}
                if label == 'domain_origin':
                    stream.sendall(b'GET / HTTP/1.1\r\nHost: hawkerflow.app\r\nConnection: close\r\n\r\n')
                    tls[label]['http_status_line'] = stream.recv(1024).split(b'\r\n')[0].decode()
    ranges = []
    for family in ['v4','v6']:
        conn = http.client.HTTPSConnection('www.cloudflare.com', context=context, timeout=20)
        conn.request('GET', '/ips-'+family)
        response = conn.getresponse()
        assert response.status == 200
        ranges.extend(str(ipaddress.ip_network(line)) for line in response.read().decode().splitlines() if line)
        conn.close()
    configured = re.findall(r'set_real_ip_from\s+([^;]+);', Path('deployment/nginx/cloudflare-realip.conf').read_text())
    evidence = {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'Read-only SSH, anonymous HTTP GET and verified TLS; no authentication or database writes',
        'base_commit': subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        'configuration_files': config_hashes, 'server': remote, 'http': records, 'tls': tls,
        'cloudflare_ranges': {'official_sources': ['https://www.cloudflare.com/ips-v4','https://www.cloudflare.com/ips-v6'],
            'configured_count': len(configured), 'matches_official': set(configured)==set(ranges)},
        'owner_reported_not_reexecuted': ['Cloudflare Full (strict), DNS A origin, Proxied / Auto settings',
            'domain purchase/renewal settings and prices', 'both renewal dry runs and deploy hooks passed',
            'HTTP/2 200 via SYD edge', 'browser authentication', 'unchanged AWS and database configurations'],
        'not_verified': ['actual visitor IP restoration', 'future unattended certificate renewal',
            'Cloudflare dashboard/account settings', 'Phase 8C application deployment revision']}
    output = Path('evidence/phase8d_inspection.json')
    output.write_text(json.dumps(evidence, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps({'evidence': str(output), 'requests': len(records), 'tls_checks': len(tls),
        'ranges_match': evidence['cloudflare_ranges']['matches_official'],
        'endpoint_statuses': [r['status'] for r in records]}))


if __name__ == '__main__':
    main()
