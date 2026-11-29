"""Encrypt an existing verified backup with AES-256-GCM; keep key off the VPS.

Requires the local cryptography package, never added to the application lock.
No archive members or key values are printed. Decryption verifies the GCM tag.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import sys

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from scripts.phase7b_backup import restrict_file


HEADER = b'HAWKERFLOW-AES256GCM-v1\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--stdin-tar', action='store_true', help='Encrypt a TAR stream without storing its plaintext locally')
    parser.add_argument('--key-file', type=Path, default=Path('backups/phase7d_backup_recovery.key'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--decrypt-to', type=Path, help='Recover the authenticated TAR bytes to a new private file')
    args = parser.parse_args()
    if args.decrypt_to:
        encrypted = args.output.read_bytes()
        if not encrypted.startswith(HEADER):
            raise SystemExit('Unrecognised encrypted backup format.')
        key = args.key_file.read_bytes()
        plaintext = AESGCM(key).decrypt(encrypted[len(HEADER):len(HEADER) + 12], encrypted[len(HEADER) + 12:], HEADER)
        with args.decrypt_to.open('xb') as stream:
            restrict_file(args.decrypt_to)
            stream.write(plaintext)
        print('Authenticated backup recovered to the specified private TAR file.')
        return
    if bool(args.manifest) == bool(args.stdin_tar):
        parser.error('Choose one of --manifest or --stdin-tar.')
    if args.stdin_tar:
        plaintext = sys.stdin.buffer.read()
        with tarfile.open(fileobj=io.BytesIO(plaintext)) as archive:
            members = archive.getmembers()
            if not members or any(not member.isfile() or Path(member.name).name != member.name for member in members):
                raise SystemExit('Expected a nonempty TAR containing only plain files.')
    else:
        manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
        members = [args.manifest]
        for name in ('mariadb', 'mongodb'):
            item = manifest[name]
            path = args.manifest.parent / item['file_name']
            if path.name != item['file_name'] or hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
                raise SystemExit('Backup path/checksum mismatch; encryption stopped.')
            members.append(path)
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w') as archive:
            for path in members:
                archive.add(path, arcname=path.name, recursive=False)
        plaintext = buffer.getvalue()
    if not args.key_file.exists():
        with args.key_file.open('xb') as stream:
            restrict_file(args.key_file)
            stream.write(AESGCM.generate_key(bit_length=256))
    restrict_file(args.key_file)
    key = args.key_file.read_bytes()
    if len(key) != 32:
        raise SystemExit('Expected a 256-bit backup recovery key.')
    nonce = os.urandom(12)
    cipher = AESGCM(key)
    encrypted = HEADER + nonce + cipher.encrypt(nonce, plaintext, HEADER)
    assert cipher.decrypt(nonce, encrypted[len(HEADER) + 12:], HEADER) == plaintext
    corrupted = bytearray(encrypted[len(HEADER) + 12:])
    corrupted[-1] ^= 1
    try:
        cipher.decrypt(nonce, bytes(corrupted), HEADER)
        raise RuntimeError('Modified ciphertext unexpectedly authenticated.')
    except InvalidTag:
        pass
    with args.output.open('xb') as stream:
        restrict_file(args.output)
        stream.write(encrypted)
    result = {'encrypted_at_utc': datetime.now(timezone.utc).isoformat(),
              'algorithm': 'AES-256-GCM; random 96-bit nonce; 128-bit tag; version header authenticated',
              'archive_file': args.output.name, 'encrypted_bytes': len(encrypted),
              'encrypted_sha256': hashlib.sha256(encrypted).hexdigest(),
              'member_count': len(members), 'plaintext_bytes': len(plaintext),
              'authenticated_roundtrip_passed': True, 'tamper_rejection_passed': True,
              'recovery_key_retained_locally': True, 'recovery_key_uploaded': False}
    target = args.output.with_suffix(args.output.suffix + '.manifest.json')
    target.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    restrict_file(target)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
