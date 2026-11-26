"""Stream consistent local database backups into ignored files; never print data."""
import hashlib
import csv
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKUPS = ROOT / 'backups'


def restrict_file(path):
    if os.name != 'nt':
        path.chmod(0o600)
        return
    identity = subprocess.run(['whoami', '/user', '/fo', 'csv', '/nh'],
                              capture_output=True, text=True, check=True)
    sid = next(csv.reader(identity.stdout.splitlines()))[1]
    result = subprocess.run(['icacls', str(path), '/inheritance:r', '/grant:r',
                             f'*{sid}:F'], capture_output=True)
    if result.returncode:
        raise RuntimeError('Could not restrict backup file ACL; stop before transfer.')


def stream_backup(command, path):
    with path.open('xb') as output:
        process = subprocess.run(command, cwd=ROOT, stdout=output, stderr=subprocess.PIPE)
    if process.returncode or path.stat().st_size == 0:
        path.unlink(missing_ok=True)
        raise RuntimeError(f'Backup command failed: {command[0]} exit {process.returncode}.')
    restrict_file(path)
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return {'file_name': path.name, 'bytes': path.stat().st_size,
            'sha256': digest.hexdigest()}


def main():
    old_umask = os.umask(0o077)
    try:
        BACKUPS.mkdir(mode=0o700, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        sql = BACKUPS / f'phase7b_mariadb_{stamp}.sql'
        mongo = BACKUPS / f'phase7b_mongo_{stamp}.archive.gz'
        started = datetime.now(timezone.utc).isoformat()
        sql_record = stream_backup(['docker', 'compose', 'exec', '-T', 'mariadb', 'sh', '-c',
            'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb-dump --user=root --single-transaction '
            '--quick --routines --triggers --events --hex-blob --default-character-set=utf8mb4 hawkerflow'], sql)
        mongo_record = stream_backup(['docker', 'compose', 'exec', '-T', 'mongo',
            'mongodump', '--quiet', '--db=hawkerflow_current', '--gzip', '--archive'], mongo)
        result = {'started_at_utc': started, 'finished_at_utc': datetime.now(timezone.utc).isoformat(),
                  'method': {'mariadb': 'mariadb-dump --single-transaction --quick, schema and data',
                             'mongodb': 'mongodump --archive --gzip'},
                  'mariadb': sql_record, 'mongodb': mongo_record}
        target = BACKUPS / f'phase7b_manifest_{stamp}.json'
        target.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        restrict_file(target)
        print(json.dumps({'manifest': target.name, 'mariadb_bytes': sql_record['bytes'],
                          'mongodb_bytes': mongo_record['bytes']}))
    finally:
        os.umask(old_umask)


if __name__ == '__main__':
    main()
