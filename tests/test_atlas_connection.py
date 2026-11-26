from unittest.mock import MagicMock

import pytest

from app import config
from scripts import check_atlas_connection as atlas


def test_local_uri_unchanged_without_file(monkeypatch):
    monkeypatch.delenv('MONGO_URI_FILE', raising=False)
    monkeypatch.setenv('MONGO_URI', 'mongodb://mongo:27017')
    assert config._mongo_uri() == 'mongodb://mongo:27017'


def test_secret_file_selected_only_when_uri_empty(monkeypatch, tmp_path):
    secret = tmp_path / 'uri'
    secret.write_text('mongodb+srv://user:password@cluster.mongodb.net/\n')
    monkeypatch.setenv('MONGO_URI_FILE', str(secret))
    monkeypatch.setenv('MONGO_URI', '')
    assert config._mongo_uri().startswith('mongodb+srv://')
    monkeypatch.setenv('MONGO_URI', 'mongodb://mongo:27017')
    with pytest.raises(RuntimeError, match='only one'):
        config._mongo_uri()


@pytest.mark.parametrize('uri', [
    'mongodb://user:password@localhost:27017',
    'mongodb+srv://cluster.mongodb.net',
    'mongodb+srv://user:password@cluster.mongodb.net/?tls=false',
    'mongodb+srv://user:password@cluster.mongodb.net/?tlsInsecure=true',
    'mongodb+srv://user:password@cluster.mongodb.net/?tlsAllowInvalidCertificates=true',
    'mongodb+srv://user:password@cluster.mongodb.net/?tlsAllowInvalidHostnames=true',
    'mongodb+srv://user:password@cluster.mongodb.net/?tls=false&tls=true',
])
def test_rejects_non_atlas_or_insecure_uri(uri):
    with pytest.raises(ValueError):
        atlas.validate_atlas_uri(uri)


def test_check_issues_read_only_commands(monkeypatch):
    admin = MagicMock()
    admin.command.side_effect = [
        {'ok': 1}, {'maxWireVersion': 21},
        {'authInfo': {'authenticatedUsers': [{'user': 'hidden'}],
                      'authenticatedUserRoles': [{'role': 'readWrite', 'db': 'test_db'}]}},
        {'version': '8.0.0'},
    ]
    client = MagicMock()
    client.__enter__.return_value.admin = admin
    client.__enter__.return_value.__getitem__.return_value.list_collection_names.return_value = []
    factory = MagicMock(return_value=client)
    monkeypatch.setattr(atlas, 'MongoClient', factory)
    result = atlas.check('mongodb+srv://user:password@cluster.mongodb.net/', 'test_db')
    assert result['ping_ok'] and result['authenticated']
    assert result['database_access_ok'] and result['database_collection_count'] == 0
    assert result['readwrite_role_on_database'] and result['database_read_access_ok']
    assert result['tls_handshake_verified']
    assert result['server_version'] == '8.0.0'
    assert [call.args[0] for call in admin.command.call_args_list] == [
        'ping', 'hello', 'connectionStatus', 'buildInfo']
    client.__enter__.return_value.__getitem__.return_value.list_collection_names.assert_called_once()
    assert factory.call_args.kwargs['tls'] is True
    assert factory.call_args.kwargs['tlsAllowInvalidCertificates'] is False
    assert 'user' not in str(result)
