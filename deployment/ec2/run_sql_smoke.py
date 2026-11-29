"""Run one small API write scenario in an isolated database, then remove its grant."""
from datetime import datetime,timezone
import json
from pathlib import Path
import re
import subprocess
import uuid

home=Path.home()
root=home/'hawkerflow'
name='hf_smoke_'+uuid.uuid4().hex[:12]
assert re.fullmatch(r'hf_smoke_[0-9a-f]{12}',name)
dc=['sudo','env','APP_UID='+str(__import__('os').getuid()),'PRODUCTION_SECRET_DIR='+str(home/'hawkerflow-private'),
    'COMPOSE_PROJECT_NAME=hawkerflow_production','docker','compose','-f','compose.production.yaml','-f','compose.ec2.yaml']


def call(command):
    result=subprocess.run(command,cwd=root,capture_output=True,text=True)
    if result.returncode:
        raise RuntimeError('Isolated smoke command failed; detailed payload/logs withheld.')
    return result.stdout.strip()


def sql(statement):
    return call(dc+['exec','-T','mariadb','sh','-c',
        'export MYSQL_PWD="$(cat /run/secrets/mariadb_root_password)"; exec mariadb -uroot --batch --skip-column-names -e "$1"',
        'sh',statement])


original_grants=sql("SHOW GRANTS FOR 'hawkerflow'@'%'")
created=granted=False
escaped=name.replace('_','\\_')
try:
    sql('CREATE DATABASE `'+name+'`')
    created=True
    sql("GRANT ALL PRIVILEGES ON `"+escaped+"`.* TO 'hawkerflow'@'%'")
    granted=True
    result=call(dc+['run','--rm','--no-deps','-v',str(root/'scripts')+':/code/scripts:ro',
                    '-v',str(root/'evidence')+':/code/evidence','app','python','-m','scripts.verify_release_sql_fixture',
                    '--database',name,'--output','evidence/phase7e_sql_fixture.json'])
    print(result)
finally:
    try:
        if granted: sql("REVOKE ALL PRIVILEGES ON `"+escaped+"`.* FROM 'hawkerflow'@'%'")
    finally:
        if created: sql('DROP DATABASE `'+name+'`')
    cleaned=sql("SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME='"+name+"'")== '0'
    same_grants=sql("SHOW GRANTS FOR 'hawkerflow'@'%'")==original_grants
    receipt={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'temporary_database_removed':cleaned,
             'original_application_grants_restored':same_grants,'operational_database_not_targeted':True}
    (root/'evidence/phase7e_sql_fixture_cleanup.json').write_text(json.dumps(receipt,indent=2)+'\n')
    assert cleaned and same_grants
