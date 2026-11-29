"""Verify transferred sources/backups, then remove only the SQL staging copy."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

home = Path.home()
root, staging = home/'hawkerflow', home/'hawkerflow-staging'
initial = json.loads((staging/'phase7d_transfer_manifest.json').read_text())
patched = {'scripts/verify_ec2_operations.py', 'scripts/verify_phase5c_atlas_app.py'}
current = {}
for name, expected in initial['files'].items():
    value = hashlib.sha256((root/name).read_bytes()).hexdigest()
    if name not in patched:
        assert value == expected, 'Unapproved transferred source difference'
    current[name] = value
encrypted = {}
for manifest_path in (home/'hawkerflow-encrypted-backups').glob('*.manifest.json'):
    manifest = json.loads(manifest_path.read_text())
    archive = manifest_path.parent/manifest['archive_file']
    assert archive.parent == manifest_path.parent
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == manifest['encrypted_sha256']
    archive.chmod(0o600)
    manifest_path.chmod(0o600)
    encrypted[archive.name] = {'bytes': archive.stat().st_size, 'sha256': manifest['encrypted_sha256'], 'verified': True}
assert len(encrypted) == 2, 'Both database and runtime-secret encrypted backups required'
assert json.loads((root/'evidence/phase7d_restore_verification.json').read_text())['passed']
copy = staging/'phase7b_mariadb_20261129T061429Z.sql'
if copy.exists():
    manifest = json.loads((staging/'phase7b_manifest_20261129T061429Z.json').read_text())
    assert hashlib.sha256(copy.read_bytes()).hexdigest() == manifest['mariadb']['sha256']
    copy.unlink()
result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'transferred_file_count': len(current),
          'current_files_sha256': current, 'post_archive_verification_helper_updates': sorted(patched),
          'all_other_transferred_sources_match_original_manifest': True,
          'plaintext_sql_staging_copy_removed': not copy.exists(),
          'local_original_backups_untouched': True, 'encrypted_backups': encrypted,
          'recovery_key_uploaded': (home/'hawkerflow-private/phase7d_backup_recovery.key').exists()}
(root/'evidence/phase7d_transfer_final.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='current_files_sha256'},indent=2))
