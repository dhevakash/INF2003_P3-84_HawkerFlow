"""Compare production data with pre-release evidence, allowing only approved auth changes."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
from collections import Counter

from sqlalchemy import select
from app.database import engine
from app.models import User
from scripts.phase7b_snapshot import snapshot


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-directory',type=Path,required=True)
    parser.add_argument('--evidence-directory',type=Path,required=True)
    args=parser.parse_args()
    directory=args.evidence_directory
    before=json.loads((directory/'phase7e_before.json').read_text())
    # Persisted JSON represents index-key pairs as lists; normalise fresh tuples
    # before comparing with the saved baseline (without ignoring any fields).
    after=json.loads(json.dumps(snapshot(),default=str))
    checks={}
    checks['all_thirteen_non_auth_table_records_and_metadata_preserved']=all(
        before['mariadb']['tables'][name]==after['mariadb']['tables'][name]
        for name in before['mariadb']['tables'] if name!='users')
    checks['users_schema_and_indexes_preserved']={k:v for k,v in before['mariadb']['tables']['users'].items() if k!='content'}=={k:v for k,v in after['mariadb']['tables']['users'].items() if k!='content'}
    checks['both_views_preserved']=before['mariadb']['views']==after['mariadb']['views']
    checks['mongo_records_validators_indexes_preserved']=before['mongodb']['collections']==after['mongodb']['collections']
    original=json.loads((args.private_directory/'phase7e_auth_before_rotation.json').read_text())['accounts']
    old={row['id']:row for row in original}
    with engine.connect() as connection:
        current=[dict(row) for row in connection.execute(select(User)).mappings()]
    protected=lambda row:{k:v for k,v in row.items() if k not in ('password_hash','session_version')}
    checks['all_fifty_four_account_identities_roles_and_links_preserved']=len(current)==len(old)==54 and all(protected(row)==protected(old[row['id']]) for row in current)
    checks['only_password_hash_and_session_version_changed']=all(
        row['password_hash']!=old[row['id']]['password_hash'] and row['password_hash'].startswith('pbkdf2_sha256$600000$')
        and row['session_version']>=old[row['id']]['session_version']+1 for row in current)
    checks['isolated_sql_schema_and_grants_cleaned_up']=all(json.loads((directory/'phase7e_sql_fixture_cleanup.json').read_text())[key] for key in ('temporary_database_removed','original_application_grants_restored'))
    checks['restart_preservation_passed']=json.loads((directory/'phase7e_restart_verification.json').read_text())['passed']
    result={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'passed':all(checks.values()),'checks':checks,
            'account_session_version_increments':dict(Counter(row['session_version']-old[row['id']]['session_version'] for row in current)),
            'sql_row_counts':{n:t['content']['count'] for n,t in after['mariadb']['tables'].items()},
            'mongo_counts':{n:c['count'] for n,c in after['mongodb']['collections'].items()},
            'intentional_security_changes':'All 54 password hashes replaced; session versions incremented for rotation and explicit test logouts.'}
    (directory/'phase7e_final.json').write_text(json.dumps(after,indent=2,default=str)+'\n')
    (directory/'phase7e_preservation.json').write_text(json.dumps(result,indent=2)+'\n')
    engine.dispose()
    print(json.dumps(result))
    raise SystemExit(0 if result['passed'] else 1)


if __name__=='__main__': main()
