"""Create a dedicated benchmark database with temporary grants, run, and clean up.

Run from the repository root: python scripts/run_benchmark_actions.py
The MariaDB root password stays inside the MariaDB container environment.
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def call(args, *, input_text=None):
    result = subprocess.run(args, cwd=ROOT, input=input_text, text=True, capture_output=True,
                            encoding='utf-8', errors='replace', timeout=1200)
    if result.returncode:
        raise RuntimeError(f'{args[0]} command failed with exit {result.returncode}; details withheld')
    return result.stdout.strip()


def root_sql(sql):
    return call(['docker', 'compose', 'exec', '-T', 'mariadb', 'sh', '-c',
                 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb -uroot -e "$1"', 'sh', sql])


def main():
    name = 'hf_perf_' + uuid4().hex[:12]
    user = call(['docker', 'compose', 'exec', '-T', 'mariadb', 'sh', '-c', 'printf %s "$MARIADB_USER"'])
    if not re.fullmatch(r'hf_perf_[0-9a-f]{12}', name) or not re.fullmatch(r'[A-Za-z0-9_]+', user):
        raise RuntimeError('Unsafe generated database identifier or application user')
    created = False
    granted = False
    try:
        root_sql(f'CREATE DATABASE `{name}`')
        created = True
        root_sql(f"GRANT ALL PRIVILEGES ON `{name}`.* TO '{user}'@'%'")
        granted = True
        source = (ROOT/'scripts'/'benchmark_actions.py').read_text(encoding='utf-8')
        result = call(['docker', 'compose', 'exec', '-T', 'app', 'python', '-', '--database-name', name],
                      input_text=source)
        receipt = json.loads(result)
        remote = receipt['evidence']
        if remote != f'/code/evidence/phase4c_raw_{name}.json':
            raise RuntimeError('Unexpected benchmark evidence path')
        local = ROOT/'evidence'/f'phase4c_raw_{name}.json'
        call(['docker', 'compose', 'cp', 'app:' + remote, str(local)])
        evidence = json.loads(local.read_text(encoding='utf-8'))
        if not evidence['operational_preserved'] or not all(evidence['cleanup'].values()):
            raise RuntimeError('Benchmark cleanup or preservation failed')
        print(json.dumps({'evidence': str(local.relative_to(ROOT)), 'operations': len(evidence['operations']),
                          'preserved': True, 'cleanup': evidence['cleanup']}))
    finally:
        try:
            if granted:
                root_sql(f"REVOKE ALL PRIVILEGES ON `{name}`.* FROM '{user}'@'%'")
        finally:
            if created:
                root_sql(f'DROP DATABASE IF EXISTS `{name}`')


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired, ValueError, KeyError) as exc:
        print(f'Phase 4C runner failed: {type(exc).__name__}; details withheld', file=sys.stderr)
        raise SystemExit(1)
