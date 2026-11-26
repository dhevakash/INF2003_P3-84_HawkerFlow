"""Read-only Atlas connection check. Never print a URI, user name or exception text."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit
from uuid import uuid4

from pymongo import MongoClient, errors


def validate_atlas_uri(uri):
    """Require an authenticated SRV URI without insecure TLS overrides."""
    parts = urlsplit(uri)
    if parts.scheme != 'mongodb+srv' or not parts.hostname or not parts.username or not parts.password:
        raise ValueError('An authenticated mongodb+srv URI is required.')
    if not parts.hostname.endswith('.mongodb.net'):
        raise ValueError('An Atlas mongodb.net host is required.')
    options = [(key.lower(), value.lower()) for key, value in parse_qsl(parts.query)]
    if any(key in ('tls', 'ssl') and value == 'false' for key, value in options):
        raise ValueError('TLS cannot be disabled.')
    if any(key in ('tlsinsecure', 'tlsallowinvalidcertificates', 'tlsallowinvalidhostnames')
           and value == 'true' for key, value in options):
        raise ValueError('TLS certificate and hostname verification must remain enabled.')


def check(uri, database):
    validate_atlas_uri(uri)
    result = {
        'checked_at_utc': datetime.now(timezone.utc).isoformat(),
        'target': 'atlas', 'database_name': database, 'read_only_commands':
        ['ping', 'hello', 'connectionStatus', 'listCollections', 'find', 'buildInfo'],
        'tls_requested': True, 'tls_certificate_validation': True,
        'tls_handshake_verified': False, 'database_access_ok': False,
        'database_collection_count': None, 'database_access_error_code': None,
        'database_access_error_name': None,
        'authenticated_role_count': 0, 'any_role_on_database': False,
        'readwrite_role_on_database': False, 'readwrite_role_on_other_database': False,
        'database_read_access_ok': False,
        'ping_ok': False, 'authenticated': False, 'server_version': None,
        'max_wire_version': None, 'compatible_with_current_pymongo': None,
    }
    with MongoClient(uri, tls=True,
                     tlsAllowInvalidCertificates=False, tlsAllowInvalidHostnames=False,
                     serverSelectionTimeoutMS=10000, connectTimeoutMS=10000) as client:
        result['ping_ok'] = client.admin.command('ping').get('ok') == 1
        result['tls_handshake_verified'] = result['ping_ok']
        hello = client.admin.command('hello')
        result['max_wire_version'] = hello.get('maxWireVersion')
        status = client.admin.command('connectionStatus', showPrivileges=False)
        result['authenticated'] = bool(status.get('authInfo', {}).get('authenticatedUsers'))
        roles = status.get('authInfo', {}).get('authenticatedUserRoles', [])
        result['authenticated_role_count'] = len(roles)
        result['any_role_on_database'] = any(role.get('db') == database for role in roles)
        result['readwrite_role_on_database'] = any(
            role.get('role') == 'readWrite' and role.get('db') == database for role in roles)
        result['readwrite_role_on_other_database'] = any(
            role.get('role') == 'readWrite' and role.get('db') != database for role in roles)
        try:
            result['database_collection_count'] = len(client[database].list_collection_names())
            result['database_access_ok'] = True
        except errors.OperationFailure as exc:
            result['database_access_error_code'] = exc.code
            result['database_access_error_name'] = (exc.details or {}).get('codeName')
        try:
            # A randomly named, nonexistent collection ensures no document is read.
            client[database].command('find', '__phase5a_probe_' + uuid4().hex,
                                     filter={}, batchSize=0)
            result['database_read_access_ok'] = True
        except errors.OperationFailure:
            pass
        try:
            result['server_version'] = client.admin.command('buildInfo').get('version')
        except errors.OperationFailure:
            pass  # Some restricted users cannot read buildInfo.
        # PyMongo 4.19 validates wire compatibility during server selection.
        result['compatible_with_current_pymongo'] = result['ping_ok'] and result['authenticated']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--secret-file', type=Path, default=Path('secrets/mongo_atlas_uri'))
    parser.add_argument('--database', default='hawkerflow_current')
    parser.add_argument('--output', type=Path, help='Write redacted UTF-8 JSON evidence.')
    args = parser.parse_args()
    result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'target': 'atlas', 'ping_ok': False, 'authenticated': False}
    try:
        uri = args.secret_file.read_text(encoding='utf-8').strip()
        result = check(uri, args.database)
    except FileNotFoundError:
        result['status'] = 'secret_file_missing'
    except ValueError:
        result['status'] = 'invalid_or_insecure_uri'
    except errors.PyMongoError as exc:
        result['status'] = 'connection_failed'
        result['error_type'] = type(exc).__name__
    except OSError:
        result['status'] = 'secret_file_unreadable'
    else:
        result['status'] = ('passed' if result['ping_ok'] and result['authenticated']
                            and result['database_access_ok'] and result['database_read_access_ok']
                            and result['readwrite_role_on_database']
                            and result['tls_handshake_verified'] else 'failed')
    payload = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(payload, encoding='utf-8')
    print(payload, end='')
    raise SystemExit(0 if result['status'] == 'passed' else 1)


if __name__ == '__main__':
    main()
