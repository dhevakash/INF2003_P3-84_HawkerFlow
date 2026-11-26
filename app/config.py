import os
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlsplit
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')
APP_ENV = os.getenv('APP_ENV', 'development')


def _secret_file(file_variable, value_variable):
    path = os.getenv(file_variable, '')
    if not path:
        return None
    if os.getenv(value_variable, ''):
        raise RuntimeError(f'Set only one of {value_variable} and {file_variable}.')
    value = Path(path).read_text(encoding='utf-8').strip()
    if not value:
        raise RuntimeError(f'{file_variable} points to an empty file.')
    return value


def _database_url():
    password = _secret_file('DATABASE_PASSWORD_FILE', 'DATABASE_URL')
    if password is None:
        return os.getenv('DATABASE_URL', 'sqlite:///./preview.sqlite')
    host = os.getenv('DATABASE_HOST', '')
    user = os.getenv('DATABASE_USER', '')
    name = os.getenv('DATABASE_NAME', '')
    if not all((host, user, name)):
        raise RuntimeError('DATABASE_HOST, DATABASE_USER and DATABASE_NAME are required.')
    return f'mysql+pymysql://{quote(user, safe="")}:{quote(password, safe="")}@{host}:3306/{quote(name, safe="")}'


DATABASE_URL = _database_url()
def _mongo_uri():
    return _secret_file('MONGO_URI_FILE', 'MONGO_URI') or os.getenv('MONGO_URI', '')


MONGO_URI = _mongo_uri()
MONGO_DATABASE = os.getenv('MONGO_DATABASE', 'hawkerflow')
JWT_SECRET = (_secret_file('JWT_SECRET_FILE', 'JWT_SECRET') or
              os.getenv('JWT_SECRET', 'local-demo-only-change-before-sharing-123456789'))
if APP_ENV == 'production' and not all(os.getenv(name) for name in
        ('DATABASE_PASSWORD_FILE', 'MONGO_URI_FILE', 'JWT_SECRET_FILE')):
    raise RuntimeError('Production requires database, MongoDB and JWT secret files.')
if APP_ENV != 'development' and (JWT_SECRET.startswith('local-demo') or len(JWT_SECRET) < 32):
    raise RuntimeError('Set a random JWT_SECRET of at least 32 characters outside development.')
if APP_ENV == 'production':
    if not MONGO_URI.startswith('mongodb+srv://'):
        raise RuntimeError('Production MongoDB must use a TLS-enabled Atlas SRV URI.')
    options = [(key.lower(), value.lower()) for key, value in
               parse_qsl(urlsplit(MONGO_URI).query, keep_blank_values=True)]
    if any((key in {'tls', 'ssl'} and value != 'true') or
           (key in {'tlsinsecure', 'tlsallowinvalidcertificates',
                    'tlsallowinvalidhostnames'} and value != 'false')
           for key, value in options):
        raise RuntimeError('Production MongoDB TLS verification must remain enabled.')
