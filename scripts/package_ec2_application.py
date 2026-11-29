"""Package current local production sources from a strict allowlist, never secrets."""
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile

from scripts.phase7b_backup import restrict_file


ROOT = Path(__file__).resolve().parents[1]
FILES = ['Dockerfile.production', 'compose.production.yaml', 'compose.ec2.yaml',
         '.dockerignore', 'requirements-lock.txt', 'deployment/create_production_secrets.py',
         'deployment/restore_mariadb_backup.sh', 'deployment/nginx/hawkerflow.conf.template']
FILES += ['scripts/' + name + '.py' for name in (
    'phase7b_snapshot', 'integrate_datasets', 'migrate_mongo_atlas', 'check_atlas_connection',
    'audit_customer_email_reconciliation', 'verify_phase5c_atlas_app', 'verify_ec2_operations')]


def main():
    files = [ROOT / name for name in FILES]
    for directory in ('app', 'database/migrations'):
        files.extend(path for path in (ROOT / directory).rglob('*') if path.is_file()
                     and '__pycache__' not in path.parts and path.suffix not in {'.pyc', '.pyo'})
    files = sorted(set(files))
    bad = {'.pem', '.key', '.pfx', '.p12', '.sqlite', '.archive', '.gz'}
    for path in files:
        if path.suffix in bad or path.name.startswith('.env') or not path.is_file():
            raise SystemExit('Forbidden/missing production package member.')
    target = ROOT / 'backups/phase7d_application_20261129.tar.gz'
    with target.open('xb') as stream:
        restrict_file(target)
        with tarfile.open(fileobj=stream, mode='w:gz') as archive:
            for path in files:
                archive.add(path, arcname=path.relative_to(ROOT).as_posix(), recursive=False)
    result = {'base_git_revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip(),
              'source': 'Current local files; includes uncommitted deployment changes',
              'archive': target.name, 'bytes': target.stat().st_size,
              'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
              'files': {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in files},
              'private_secrets_backups_benchmarks_reports_excluded': True}
    (ROOT / 'evidence/phase7d_transfer_manifest.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in result.items() if key != 'files'}))


if __name__ == '__main__':
    main()
