"""One-time approved production credential rotation; private output, redacted evidence."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets

import httpx
from sqlalchemy import select

from app.auth import hash_password, issue_token, verify_password
from app.config import APP_ENV
from app.database import SessionLocal, engine
from app.models import User
from scripts.phase7b_snapshot import sql_snapshot


def protected(row):
    return {key: value for key, value in row.items() if key not in ('password_hash','session_version')}


def private_write(path, value):
    with path.open('x', encoding='utf-8') as stream:
        path.chmod(0o600)
        json.dump(value,stream,indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--private-directory',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    if APP_ENV != 'production' or not args.apply:
        raise SystemExit('Requires production mode and explicit --apply; no accounts changed.')
    directory = args.private_directory.resolve()
    if directory.stat().st_mode & 0o077:
        raise SystemExit('Private output directory must be owner-only.')
    target = directory/'phase7e_demo_credentials.json'
    backup = directory/'phase7e_auth_before_rotation.json'
    if target.exists() or backup.exists():
        raise SystemExit('Rotation material already exists; inspect without overwriting or rotating again.')
    before = sql_snapshot()
    with engine.connect() as connection:
        rows = [dict(row) for row in connection.execute(select(User)).mappings()]
    if len(rows) != 54 or {row['role'] for row in rows} != {'admin','staff','customer'}:
        raise SystemExit('Account set differs from the approved 54-account deployment; inspect first.')
    tokens, generated = {}, []
    with SessionLocal() as session, session.begin():
        accounts = list(session.scalars(select(User).order_by(User.id).with_for_update()))
        if {row['id']:row['password_hash'] for row in rows} != {row.id:row.password_hash for row in accounts}:
            raise RuntimeError('Concurrent account change; no rotation applied.')
        for account in accounts:
            tokens[account.id] = issue_token(account)
            password = secrets.token_urlsafe(24)
            encoded = hash_password(password)
            assert verify_password(password,encoded)
            generated.append({'id':account.id,'email':account.email,'role':account.role,
                              'customer_id':account.customer_id,'active':account.active,'password':password})
            account.password_hash = encoded
            account.session_version += 1
        # Save recoverable credentials before commit; never print any field values.
        private_write(backup,{'recorded_at_utc':datetime.now(timezone.utc).isoformat(),'accounts':rows})
        private_write(target,{'created_at_utc':datetime.now(timezone.utc).isoformat(),
                              'website':'https://3.27.224.75','accounts':generated})
    after = sql_snapshot()
    assert all(before['tables'][name] == after['tables'][name] for name in before['tables'] if name != 'users')
    assert before['views'] == after['views']
    with engine.connect() as connection:
        current = [dict(row) for row in connection.execute(select(User)).mappings()]
    original = {row['id']:row for row in rows}
    assert len(current) == len(original)
    assert all(protected(row)==protected(original[row['id']]) and
               row['password_hash'] != original[row['id']]['password_hash'] and
               row['session_version']==original[row['id']]['session_version']+1 and
               row['password_hash'].startswith('pbkdf2_sha256$600000$') for row in current)
    with httpx.Client(base_url='http://app:8000',timeout=15) as client:
        revoked=sum(client.get('/api/auth/me',headers={'Authorization':'Bearer '+token}).status_code==401 for token in tokens.values())
    assert revoked == len(rows)
    result={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'passed':True,
            'accounts_rotated':len(rows),'unique_random_passwords':len({row['password'] for row in generated}),
            'password_entropy_bits':192,'hash_scheme':'PBKDF2-HMAC-SHA256, 600000 iterations, independent random salts',
            'new_password_hash_verification_count':len(generated),'obsolete_tokens_rejected':revoked,
            'only_password_hash_and_session_version_changed':True,'all_other_tables_and_views_preserved':True,
            'private_output_mode_0600':target.stat().st_mode & 0o777 == 0o600,
            'private_credentials_file_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    engine.dispose()
    print(json.dumps(result))


if __name__=='__main__':
    main()
