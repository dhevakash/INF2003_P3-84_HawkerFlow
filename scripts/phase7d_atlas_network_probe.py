"""Read-only DNS/TLS probe from the VPS; sends only Atlas hostname, never a URI."""
import argparse
import json
from pathlib import Path
import subprocess
from urllib.parse import urlsplit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--identity', type=Path, required=True)
    parser.add_argument('--host', required=True)
    parser.add_argument('--secret-file', type=Path, default=Path('secrets/mongo_atlas_uri'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    parts = urlsplit(args.secret_file.read_text(encoding='utf-8').strip())
    if parts.scheme != 'mongodb+srv' or not parts.hostname or not parts.hostname.endswith('.mongodb.net'):
        raise SystemExit('Expected the approved Atlas SRV secret file.')
    code = '''import json,re,socket,ssl,subprocess
from datetime import datetime,timezone
host = HOST_VALUE
query = subprocess.run(['resolvectl','query','--type=SRV','_mongodb._tcp.'+host], capture_output=True,text=True)
nodes = sorted(set((name.rstrip('.'),int(port)) for port,name in re.findall(r'\\b\\d+\\s+\\d+\\s+(\\d+)\\s+([a-zA-Z0-9.-]+)',query.stdout)))
checks=[]
for name,port in nodes:
    item={'tcp_ok':False,'verified_tls_ok':False}
    try:
        with socket.create_connection((name,port),timeout=8) as sock:
            item['tcp_ok']=True
            with ssl.create_default_context().wrap_socket(sock,server_hostname=name) as tls:
                item['verified_tls_ok']=True
                item['tls_version']=tls.version()
    except Exception as exc:
        item['error_class']=type(exc).__name__
        if isinstance(exc,ssl.SSLError):
            item['tls_error_reason']=getattr(exc,'reason',None)
        if isinstance(exc,ssl.SSLCertVerificationError):
            item['certificate_verify_code']=exc.verify_code
    checks.append(item)
print(json.dumps({'checked_at_utc':datetime.now(timezone.utc).isoformat(),'srv_query_exit_code':query.returncode,'discovered_nodes':len(nodes),'node_checks':checks,'all_nodes_tls_ok':bool(checks) and all(c['verified_tls_ok'] for c in checks),'read_only':True}))
'''.replace('HOST_VALUE', repr(parts.hostname))
    command = ['ssh', '-i', str(args.identity), '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=12',
               '-o', 'StrictHostKeyChecking=yes', args.host, 'python3', '-']
    result = subprocess.run(command, input=code.encode(), capture_output=True)
    if result.returncode:
        raise SystemExit('SSH network probe failed; no credential or exception text displayed.')
    payload = json.loads(result.stdout)
    args.output.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(payload))


if __name__ == '__main__':
    main()
