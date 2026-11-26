"""Read-only, redacted local/Atlas document-level difference counts."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from pymongo import MongoClient

from app.config import MONGO_DATABASE, MONGO_URI
from scripts.check_atlas_connection import validate_atlas_uri
from scripts.migrate_mongo_atlas import COLLECTIONS, doc_map, snapshot, compare


def equal_content_and_schema(left, right):
    return all(all(left['collections'][name].get(key) == right['collections'][name].get(key)
                   for key in ('count', 'fingerprint_sha256', 'validator_sha256', 'indexes'))
               for name in COLLECTIONS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--secret-file', type=Path, default=Path('secrets/mongo_atlas_uri'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    uri = args.secret_file.read_text(encoding='utf-8').strip()
    validate_atlas_uri(uri)
    if MONGO_DATABASE != 'hawkerflow_current' or urlsplit(MONGO_URI).hostname != 'mongo':
        raise RuntimeError('Unexpected local MongoDB database.')
    with MongoClient(MONGO_URI, serverSelectionTimeoutMS=10000) as local_client, \
            MongoClient(uri, tls=True, tlsAllowInvalidCertificates=False,
                        tlsAllowInvalidHostnames=False, serverSelectionTimeoutMS=10000) as atlas_client:
        local = local_client[MONGO_DATABASE]
        atlas = atlas_client[MONGO_DATABASE]
        before_local, before_atlas = snapshot(local), snapshot(atlas)
        differences = {}
        for name in COLLECTIONS:
            source, target = doc_map(local[name]), doc_map(atlas[name])
            common = source.keys() & target.keys()
            differences[name] = {
                'local_only': len(source.keys() - target.keys()),
                'atlas_only': len(target.keys() - source.keys()),
                'same_id_different_content': sum(source[key] != target[key] for key in common),
                'matching_documents': sum(source[key] == target[key] for key in common),
            }
        after_local, after_atlas = snapshot(local), snapshot(atlas)
    result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'read_only': True,
              'source_unchanged_during_check': equal_content_and_schema(before_local, after_local),
              'atlas_unchanged_during_check': equal_content_and_schema(before_atlas, after_atlas),
              'local_snapshot': before_local, 'atlas_snapshot': before_atlas,
              'comparison': compare(before_local, before_atlas), 'document_differences': differences}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + '\n', encoding='utf-8')
    print(json.dumps({'local_unchanged': result['source_unchanged_during_check'],
                      'atlas_unchanged': result['atlas_unchanged_during_check'],
                      'differences': differences}))


if __name__ == '__main__':
    main()
