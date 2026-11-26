"""Create local production secret files without printing their values.

Run on the Ubuntu VPS as the deployment user. Existing files are never replaced.
The Atlas URI is transferred separately after IP allowlisting and is untouched.
"""
import os
import secrets
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / 'secrets'
FILES = {
    'production_mariadb_root_password': lambda: secrets.token_urlsafe(48),
    'production_mariadb_app_password': lambda: secrets.token_urlsafe(48),
    'production_jwt_secret': lambda: secrets.token_hex(48),
}


def main():
    old_umask = os.umask(0o077)
    try:
        DIRECTORY.mkdir(mode=0o700, exist_ok=True)
        if any((DIRECTORY / name).exists() for name in FILES):
            raise SystemExit('Production secret files already exist; no files were changed.')
        for name, generate in FILES.items():
            path = DIRECTORY / name
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
                stream.write(generate() + '\n')
        print('Created three restricted production secret files. Values were not displayed.')
    finally:
        os.umask(old_umask)


if __name__ == '__main__':
    main()
