"""Restore both Phase 7B archives into disposable Docker containers only.

Requires an existing local Compose network and a Phase 7B backup manifest.
No source database or Atlas write is made. Temporary containers and their
anonymous volumes are removed in finally; backups are retained.
"""
import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]


def run(args, *, stdin=None):
    result = subprocess.run(args, cwd=ROOT, stdin=stdin, capture_output=True)
    if result.returncode:
        # Driver/CLI output may contain private data; never echo it.
        kinds = sorted(set(re.findall(r'\b[A-Za-z]+(?:Error|Exception)\b',
                                    result.stderr.decode('utf-8', errors='replace'))))
        stderr = result.stderr.decode('utf-8', errors='replace')
        codes = sorted(set(re.findall(r'\((10[0-9]{2}|20[0-9]{2}),|ERROR\s+(\d+)', stderr)))
        user_expected = "Access denied for user 'hawkerflow'" in result.stderr.decode('utf-8', errors='replace')
        raise RuntimeError(f'{args[0]} command failed with exit {result.returncode}; '
                           f'error classes: {kinds}; database codes: {codes}; '
                           f'expected temporary user: {user_expected}.')
    return result.stdout.decode('utf-8', errors='replace').strip()


def wait_healthy(container, expected, command=None):
    for _ in range(45):
        if command:
            if subprocess.run(command, cwd=ROOT, capture_output=True).returncode == 0:
                return
        elif run(['docker', 'inspect', '--format', '{{.State.Health.Status}}', container]) == expected:
            return
        time.sleep(2)
    raise RuntimeError('Temporary database did not become healthy within 90 seconds.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--sql-output', type=Path, required=True)
    parser.add_argument('--mongo-output', type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
    sql = ROOT / 'backups' / manifest['mariadb']['file_name']
    mongo = ROOT / 'backups' / manifest['mongodb']['file_name']
    if not sql.is_file() or not mongo.is_file():
        raise RuntimeError('Both backup files are required.')
    for kind, path in (('mariadb', sql), ('mongodb', mongo)):
        digest = hashlib.sha256()
        with path.open('rb') as archive:
            for block in iter(lambda: archive.read(1024 * 1024), b''):
                digest.update(block)
        if path.stat().st_size != manifest[kind]['bytes'] or digest.hexdigest() != manifest[kind]['sha256']:
            raise RuntimeError(f'{kind} backup checksum mismatch; restore aborted.')
    network = json.loads(run(['docker', 'inspect', '--format', '{{json .NetworkSettings.Networks}}',
                              run(['docker', 'compose', 'ps', '-q', 'mariadb'])]))
    if len(network) != 1:
        raise RuntimeError('Expected one local Compose network.')
    network_name = next(iter(network))
    suffix = uuid4().hex[:12]
    sql_container = 'hf_phase7b_sql_' + suffix
    mongo_container = 'hf_phase7b_mongo_' + suffix
    secret_file = ROOT / 'backups' / ('phase7b_temp_root_' + suffix)
    descriptor = os.open(secret_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    # Docker's *_PASSWORD_FILE reads bytes; CRLF on Windows would make the
    # server password differ from Python's stripped secret-file value.
    with os.fdopen(descriptor, 'w', encoding='utf-8', newline='\n') as secret_stream:
        secret_stream.write(secrets.token_urlsafe(48) + '\n')
    created = []
    started = datetime.now(timezone.utc).isoformat()
    try:
        run(['docker', 'run', '-d', '--name', sql_container, '--network', network_name,
             '-e', 'MARIADB_ROOT_PASSWORD_FILE=/run/secrets/root', '-e', 'MARIADB_DATABASE=hawkerflow',
             '-e', 'MARIADB_USER=hawkerflow', '-e', 'MARIADB_PASSWORD_FILE=/run/secrets/root',
             '-v', f'{secret_file}:/run/secrets/root:ro', 'mariadb:11.4'])
        created.append(sql_container)
        run(['docker', 'run', '-d', '--name', mongo_container, '--network', network_name, 'mongo:8.0'])
        created.append(mongo_container)
        wait_healthy(sql_container, None, ['docker', 'exec', sql_container,
                     'healthcheck.sh', '--connect', '--innodb_initialized'])
        wait_healthy(mongo_container, None, ['docker', 'exec', mongo_container,
                     'mongosh', '--quiet', '--eval', "db.adminCommand('ping').ok"])
        run(['docker', 'exec', sql_container, 'sh', '-c',
             'MYSQL_PWD="$(cat /run/secrets/root)" mariadb --host=127.0.0.1 '
             '--user=hawkerflow --batch --skip-column-names hawkerflow -e "SELECT 1"'])
        grants = run(['docker', 'exec', sql_container, 'sh', '-c',
                      'MYSQL_PWD="$(cat /run/secrets/root)" mariadb --user=root '
                      '--batch --skip-column-names mysql -e '
                      '"SELECT Host FROM mysql.user WHERE User=\'hawkerflow\'"'])
        if '%' not in grants.splitlines():
            raise RuntimeError('Temporary SQL user lacks a network login grant.')
        run(['docker', 'run', '--rm', '--network', network_name,
             '-v', f'{secret_file}:/run/secrets/root:ro', 'mariadb:11.4',
             'sh', '-c', 'MYSQL_PWD="$(cat /run/secrets/root)" mariadb '
             '--host="$1" --user=hawkerflow --batch --skip-column-names hawkerflow '
             '-e "SELECT 1"', 'phase7b', sql_container])

        with sql.open('rb') as stream:
            run(['docker', 'exec', '-i', sql_container, 'sh', '-c',
                 'MYSQL_PWD="$(cat /run/secrets/root)" mariadb --user=root hawkerflow'], stdin=stream)
        run(['docker', 'exec', sql_container, 'sh', '-c',
             'MYSQL_PWD="$(cat /run/secrets/root)" mariadb --host=127.0.0.1 '
             '--user=hawkerflow --batch --skip-column-names hawkerflow -e "SELECT 1"'])
        run(['docker', 'run', '--rm', '--network', network_name,
             '-v', f'{ROOT / "backups"}:/backup:ro', 'mongo:8.0', 'mongorestore',
             '--quiet', '--stopOnError', '--host', mongo_container,
             '--gzip', '--archive=/backup/' + mongo.name])

        base = ['docker', 'compose', 'run', '--rm', '--no-deps',
                '--volume', f'{ROOT}:/code']
        sql_app = base + ['--volume', f'{secret_file}:/run/secrets/phase7b_root:ro',
                          '-e', 'DATABASE_URL=', '-e', 'DATABASE_HOST=' + sql_container,
                          '-e', 'DATABASE_USER=hawkerflow', '-e', 'DATABASE_NAME=hawkerflow',
                          '-e', 'DATABASE_PASSWORD_FILE=/run/secrets/phase7b_root', 'app']
        run(sql_app + ['python', '-c',
            'from app.config import DATABASE_URL; from sqlalchemy.engine import make_url; '
            'from pathlib import Path; u=make_url(DATABASE_URL); '
            f'assert u.host=="{sql_container}"; assert u.username=="hawkerflow"; '
            'assert u.password==Path("/run/secrets/phase7b_root").read_text().strip()'])
        run(sql_app + ['python', '-c',
            'import pymysql; from pathlib import Path; '
            f'c=pymysql.connect(host="{sql_container}", user="hawkerflow", '
            'password=Path("/run/secrets/phase7b_root").read_text().strip(), '
            'database="hawkerflow"); c.close()'])
        run(sql_app + ['python', '-c',
            'from app.database import engine; from sqlalchemy import text; '
            'c=engine.connect(); assert c.execute(text("SELECT 1")).scalar_one()==1; c.close()'])
        run(sql_app + ['python', '-m', 'scripts.phase7b_snapshot', '--sql-only',
                    '--output', args.sql_output.as_posix()])
        run(base + ['-e', 'MONGO_URI=mongodb://' + mongo_container + ':27017',
                    'app', 'python', '-m', 'scripts.phase7b_snapshot', '--mongo-only',
                    '--output', args.mongo_output.as_posix()])

        def sql_query(statement):
            return run(['docker', 'exec', sql_container, 'sh', '-c',
                        'MYSQL_PWD="$(cat /run/secrets/root)" mariadb --user=root '
                        '--batch --skip-column-names hawkerflow -e "$1"', 'phase7b', statement])

        # These checks run only against the disposable restored MariaDB container.
        view_rows = {name: int(sql_query('SELECT COUNT(*) FROM ' + name))
                     for name in ('v_branch_sales', 'v_item_sales')}
        ranking_rows = len(sql_query('WITH totals AS (SELECT * FROM v_branch_sales) '
                      'SELECT branch_id FROM totals ORDER BY revenue DESC, branch_id').splitlines())
        original_max = int(sql_query('SELECT COALESCE(MAX(id),0) FROM branches'))
        inserted_id = int(sql_query("START TRANSACTION; INSERT INTO branches "
                         "(name,address,source_label) VALUES "
                         "('phase7b-auto-increment-probe','temporary','rehearsal'); "
                         'SELECT LAST_INSERT_ID(); ROLLBACK;').splitlines()[-1])
        if inserted_id <= original_max:
            raise RuntimeError('Restored auto-increment did not advance beyond existing keys.')
        if sql_query('SELECT COUNT(*) FROM branches WHERE name = '
                     "'phase7b-auto-increment-probe'") != '0':
            raise RuntimeError('Temporary auto-increment probe was not rolled back.')
        def rejects(statement):
            probe = subprocess.run(['docker', 'exec', sql_container, 'sh', '-c',
                'MYSQL_PWD="$(cat /run/secrets/root)" mariadb --user=root hawkerflow -e "$1"',
                'phase7b', statement], cwd=ROOT, capture_output=True)
            return probe.returncode != 0
        constraints = {
            'foreign_key': rejects('INSERT INTO recipe_components '
                                   '(menu_item_id,ingredient_id,quantity) VALUES (2147483647,2147483647,1)'),
            'check': rejects("INSERT INTO menu_items (name,price,active) "
                             "VALUES ('phase7b-invalid-check',-1,1)"),
            'unique': rejects("INSERT INTO branches (name,address,source_label) "
                              "SELECT name,'temporary','rehearsal' FROM branches LIMIT 1"),
        }
        if not all(constraints.values()):
            raise RuntimeError('A restored constraint probe was unexpectedly accepted.')
        result = {'started_at_utc': started, 'finished_at_utc': datetime.now(timezone.utc).isoformat(),
                  'restored_into_disposable_containers': True, 'sql_views_executed': view_rows,
                  'ranking_query_rows': ranking_rows, 'auto_increment_probe': {
                      'previous_max_id': original_max, 'generated_id': inserted_id,
                      'row_rolled_back': True}, 'constraint_rejection': constraints,
                  'sql_snapshot': args.sql_output.name, 'mongo_snapshot': args.mongo_output.name}
        path = ROOT / 'evidence' / 'phase7b_restore_runtime.json'
        path.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        print(json.dumps({'restoration': 'passed', 'sql_views': len(view_rows),
                          'constraint_rejections': len(constraints)}))
    finally:
        for container in reversed(created):
            if container.startswith('hf_phase7b_'):
                subprocess.run(['docker', 'rm', '-f', '-v', container], cwd=ROOT, capture_output=True)
        secret_file.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
