"""Verify and extract the allowlisted source bundle; generate new mounted secrets."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tarfile

home = Path.home()
staging, root, private = home / 'hawkerflow-staging', home / 'hawkerflow', home / 'hawkerflow-private'
manifest = json.loads((staging / 'phase7d_transfer_manifest.json').read_text())
archive = staging / manifest['archive']
assert hashlib.sha256(archive.read_bytes()).hexdigest() == manifest['sha256']
with tarfile.open(archive) as package:
    members = package.getmembers()
    assert len(members) == len(manifest['files'])
    for member in members:
        target = (root / member.name).resolve()
        assert member.isfile() and member.name in manifest['files'] and target.is_relative_to(root.resolve())
        data = package.extractfile(member).read()
        assert hashlib.sha256(data).hexdigest() == manifest['files'][member.name]
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with target.open('xb') as stream:
            target.chmod(0o600)
            stream.write(data)
(root / 'evidence').mkdir(mode=0o700, exist_ok=True)
spec = importlib.util.spec_from_file_location('production_secrets', root / 'deployment/create_production_secrets.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.DIRECTORY = private
module.main()
for path in private.iterdir():
    if path.is_file():
        path.chmod(0o600)
encrypted_directory = home / 'hawkerflow-encrypted-backups'
encrypted_manifest = json.loads((encrypted_directory / 'phase7d_deployment_20261129T061429Z.hfenc.manifest.json').read_text())
encrypted = encrypted_directory / encrypted_manifest['archive_file']
assert hashlib.sha256(encrypted.read_bytes()).hexdigest() == encrypted_manifest['encrypted_sha256']
for path in encrypted_directory.iterdir():
    if path.is_file():
        path.chmod(0o600)
result = {'allowlisted_source_files_verified': len(manifest['files']),
          'application_archive_sha256': manifest['sha256'], 'production_secrets_generated': True,
          'secret_files_outside_application_directory': True, 'secret_file_modes_0600': True,
          'encrypted_off_host_backup_checksum_matches': True,
          'backup_recovery_key_uploaded': False}
(staging / 'phase7d_transfer_verification.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
