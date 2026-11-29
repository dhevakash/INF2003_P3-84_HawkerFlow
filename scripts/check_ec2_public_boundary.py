"""Small external port/HTTP check, with no authentication or sensitive payloads."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
from urllib.error import HTTPError
from urllib.request import urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    ports = {}
    for port in (22, 80, 443, 8080, 3306, 27017):
        try:
            with socket.create_connection((args.host, port), timeout=3):
                ports[str(port)] = {'tcp_reachable_from_this_client': True}
        except OSError as exc:
            ports[str(port)] = {'tcp_reachable_from_this_client': False, 'error_class': type(exc).__name__}
    statuses = {}
    for path in ('/', '/api/ready', '/docs'):
        try:
            with urlopen('http://' + args.host + path, timeout=5) as response:
                statuses[path] = response.status
        except HTTPError as exc:
            statuses[path] = exc.code
    result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'ports': ports,
              'public_http_statuses': statuses,
              'passed': all(status == 503 for status in statuses.values()) and
                        not any(ports[str(port)]['tcp_reachable_from_this_client'] for port in (443,8080,3306,27017)),
              'scope': 'Point-in-time external reachability; not a comprehensive penetration test. HTTPS intentionally pending.'}
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
