"""SSH-stream runtime secrets directly into an encrypted local backup, never logs."""
import argparse
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--identity', type=Path, required=True)
    parser.add_argument('--host', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--include-demo-credentials', action='store_true', help='Also encrypt the approved production credential rotation output')
    args = parser.parse_args()
    command = ['ssh', '-i', str(args.identity), '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=12',
               '-o', 'StrictHostKeyChecking=yes', args.host,
               'tar -C "$HOME/hawkerflow-private" -cf - production_mariadb_root_password production_mariadb_app_password production_jwt_secret mongo_atlas_uri']
    if args.include_demo_credentials:
        command[-1] += ' phase7e_demo_credentials.json'
    result = subprocess.run(command, capture_output=True)
    if result.returncode:
        raise SystemExit('Runtime secret backup SSH stream failed; no secret/error contents displayed.')
    encrypted = subprocess.run([sys.executable, '-m', 'scripts.encrypt_deployment_backup', '--stdin-tar',
                                '--output', str(args.output)], input=result.stdout, capture_output=True)
    if encrypted.returncode:
        raise SystemExit('Runtime secret encryption failed; no plaintext displayed or stored locally.')
    print(encrypted.stdout.decode(), end='')


if __name__ == '__main__':
    main()
