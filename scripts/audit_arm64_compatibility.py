"""Read image manifests and PyPI metadata; never build images or access databases."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.error import HTTPError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]


def package_metadata(requirement):
    name, version = requirement.split('==', 1)
    url = f'https://pypi.org/pypi/{name}/{version}/json'
    record = {'name': name, 'version': version, 'source': url}
    try:
        with urlopen(Request(url, headers={'User-Agent': 'HawkerFlow-compatibility-audit'}), timeout=25) as response:
            metadata = json.load(response)
        universal, native = [], []
        for item in metadata['urls']:
            filename = item['filename']
            if not filename.endswith('.whl') or item.get('yanked'):
                continue
            python_tag, abi, platform = filename[:-4].rsplit('-', 3)[-3:]
            tags = python_tag.split('.')
            python_ok = any(tag in {'py3', 'py312', 'cp312'} for tag in tags)
            abi3_ok = abi == 'abi3' and any(
                tag.startswith('cp3') and tag[3:].isdigit() and int(tag[3:]) <= 12 for tag in tags)
            if platform == 'any' and abi == 'none' and python_ok:
                universal.append(filename)
            elif 'manylinux' in platform and 'aarch64' in platform and (python_ok or abi3_ok):
                native.append(filename)
        record.update(requires_python=metadata['info'].get('requires_python'),
                      requires_dist=metadata['info'].get('requires_dist'),
                      universal_wheels=universal, arm64_wheels=native,
                      status='wheel_available' if universal or native else 'no_matching_wheel',
                      has_source_distribution=any(item['packagetype'] == 'sdist' for item in metadata['urls']))
    except HTTPError as exc:
        record.update(status='metadata_unavailable', reason=f'HTTP {exc.code}')
    except Exception as exc:
        record.update(status='metadata_unavailable', reason=type(exc).__name__)
    return record


def image_manifest(name):
    command = ['docker', 'buildx', 'imagetools', 'inspect', '--raw', name]
    result = subprocess.run(command, capture_output=True, timeout=60)
    if result.returncode:
        return {'image': name, 'command': command, 'status': 'unavailable', 'exit_code': result.returncode}
    metadata = json.loads(result.stdout)
    platforms = [{'digest': item['digest'], 'platform': item.get('platform', {}),
                  'version': item.get('annotations', {}).get('org.opencontainers.image.version')}
                 for item in metadata.get('manifests', []) if item.get('platform', {}).get('os') == 'linux']
    return {'image': name, 'command': command, 'status': 'checked', 'platforms': platforms,
            'arm64_available': any(item['platform'].get('architecture') == 'arm64' for item in platforms),
            'manifest_sha256': hashlib.sha256(result.stdout.rstrip(b'\n')).hexdigest(),
            'source': f'https://hub.docker.com/_/{name.split(":")[0]}'}


def local_checks():
    sources = {name: (ROOT / name).read_text(encoding='utf-8') for name in (
        'Dockerfile.production', 'compose.production.yaml', 'app/routes.py', 'app/main.py',
        'app/auth.py', 'app/static/app.js', 'deployment/nginx/hawkerflow.conf.template')}
    routes, compose = sources['app/routes.py'], sources['compose.production.yaml']
    checks = {
        'production_environment_selected': 'APP_ENV: production' in compose,
        'production_cookie_secure': "secure=APP_ENV == 'production'" in routes,
        'production_cookie_httponly': 'httponly=True' in routes,
        'production_cookie_samesite_strict': "samesite='strict'" in routes,
        'cookie_api_path': "path='/api'" in routes,
        'frontend_restores_session': "api('auth/me'" in sources['app/static/app.js'],
        'nginx_overwrites_forwarded_scheme': 'proxy_set_header X-Forwarded-Proto $scheme;' in
                                             sources['deployment/nginx/hawkerflow.conf.template'],
        'backend_loopback_publish': '127.0.0.1:8080:8000' in compose,
        'no_forced_amd64_platform': 'linux/amd64' not in compose + sources['Dockerfile.production'],
    }
    manifest_path = ROOT / 'backups/phase7b_manifest_20261126T025814Z.json'
    backup = {'status': 'unavailable_on_this_machine', 'reference': str(manifest_path.relative_to(ROOT))}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
        backup = {'status': 'verified_existing_archive_files', 'reference': str(manifest_path.relative_to(ROOT)),
                  'finished_at_utc': manifest['finished_at_utc'], 'archives': {}}
        for kind in ('mariadb', 'mongodb'):
            entry = manifest[kind]
            path = ROOT / 'backups' / entry['file_name']
            backup['archives'][kind] = {
                'bytes': path.stat().st_size, 'sha256': entry['sha256'],
                'checksum_matches': hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']}
    preservation_path = ROOT / 'evidence/customer_emails_preservation.json'
    preservation = json.loads(preservation_path.read_text(encoding='utf-8')) if preservation_path.exists() else None
    return {'source_sha256': {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in sources},
            'static_checks': checks, 'post_email_backup': backup, 'existing_email_preservation_evidence': preservation}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    requirements = [line.strip() for line in (ROOT / 'requirements-lock.txt').read_text().splitlines()
                    if line.strip() and not line.startswith('#')]
    with ThreadPoolExecutor(max_workers=6) as pool:
        packages = list(pool.map(package_metadata, requirements))
        images = list(pool.map(image_manifest, ['python:3.12-slim', 'mariadb:11.4']))
    native_files = []
    for path in (ROOT / 'app').rglob('*'):
        if not path.is_file() or '__pycache__' in path.parts:
            continue
        with path.open('rb') as stream:
            magic = stream.read(4)
        if path.suffix.lower() in {'.so', '.dll', '.exe', '.whl', '.pyd', '.dylib'} or magic.startswith((b'\x7fELF', b'MZ')):
            native_files.append(str(path.relative_to(ROOT)))
    result = {'collected_at_utc': datetime.now(timezone.utc).isoformat(),
              'target': 'Ubuntu 24.04 arm64 host; CPython 3.12 glibc Linux container',
              'method': 'Docker registry manifests and PyPI JSON metadata only; no wheel download/build/runtime test',
              'requirements_lock_sha256': hashlib.sha256((ROOT / 'requirements-lock.txt').read_bytes()).hexdigest(),
              'images': images, 'packages': packages, 'app_native_binary_files': native_files,
              'local_checks': local_checks(),
              'summary': {'pinned_packages': len(packages),
                          'wheel_available': sum(item['status'] == 'wheel_available' for item in packages),
                          'unresolved': [item['name'] for item in packages if item['status'] != 'wheel_available']}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result['summary']))


if __name__ == '__main__':
    main()
