import os
import stat
import subprocess
import sys

import pytest


def _production_config(tmp_path, uri='mongodb+srv://test.invalid/', jwt='x' * 48, password='test-only-secret'):
    paths = {}
    for name, value in {'mongo': uri, 'jwt': jwt, 'sql': password}.items():
        path = tmp_path / name
        path.write_text(value, encoding='utf-8')
        paths[name] = str(path)
    env = os.environ.copy()
    env.update(APP_ENV='production', DATABASE_URL='', MONGO_URI='', JWT_SECRET='',
               DATABASE_HOST='mariadb', DATABASE_USER='hawkerflow', DATABASE_NAME='hawkerflow',
               DATABASE_PASSWORD_FILE=paths['sql'], MONGO_URI_FILE=paths['mongo'],
               JWT_SECRET_FILE=paths['jwt'])
    return env


def _run_config(env):
    return subprocess.run([sys.executable, '-c',
                           "from app.config import DATABASE_URL; from app.main import app; "
                           "assert app.openapi_url is None; assert app.docs_url is None; "
                           "assert app.redoc_url is None; assert DATABASE_URL.startswith('mysql+pymysql://')"],
                          env=env, capture_output=True, text=True)


def test_production_config_requires_secret_files_and_disables_docs(tmp_path):
    env = _production_config(tmp_path)
    assert _run_config(env).returncode == 0
    del env['JWT_SECRET_FILE']
    failed = _run_config(env)
    assert failed.returncode != 0
    assert 'Production requires' in failed.stderr


@pytest.mark.parametrize('uri', ['mongodb://test.invalid/',
                                  'mongodb+srv://test.invalid/?tls=false',
                                  'mongodb+srv://test.invalid/?tls=true&tlsInsecure=true'])
def test_production_config_rejects_insecure_mongo_settings(tmp_path, uri):
    assert _run_config(_production_config(tmp_path, uri=uri)).returncode != 0


def test_production_config_rejects_short_jwt_and_dual_secret(tmp_path):
    assert _run_config(_production_config(tmp_path, jwt='short')).returncode != 0
    env = _production_config(tmp_path)
    env['JWT_SECRET'] = 'another-secret-value'
    assert _run_config(env).returncode != 0


def test_secret_generator_is_non_overwriting(tmp_path, monkeypatch, capsys):
    from deployment import create_production_secrets

    monkeypatch.setattr(create_production_secrets, 'DIRECTORY', tmp_path / 'isolated')
    create_production_secrets.main()
    names = create_production_secrets.FILES
    before = {name: (tmp_path / 'isolated' / name).read_bytes() for name in names}
    assert len(set(before.values())) == len(before)
    if os.name != 'nt':
        assert all(stat.S_IMODE((tmp_path / 'isolated' / name).stat().st_mode) == 0o600 for name in names)
    with pytest.raises(SystemExit):
        create_production_secrets.main()
    assert before == {name: (tmp_path / 'isolated' / name).read_bytes() for name in names}
    output = capsys.readouterr().out
    assert all(value.decode().strip() not in output for value in before.values())


@pytest.mark.parametrize('command', ['seed', 'refresh-demo-data', 'fill-review-months', 'seed-forecast-demo'])
def test_demo_commands_are_blocked_in_production(command, monkeypatch):
    from app import cli

    monkeypatch.setattr(cli, 'APP_ENV', 'production')
    monkeypatch.setattr(sys, 'argv', ['hawkerflow', command])
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code == 2
