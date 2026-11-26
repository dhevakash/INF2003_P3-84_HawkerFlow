"""Backed-up, insert-only migration of HawkerFlow's three MongoDB collections.

Run in a disposable app container attached to the normal Compose network. The
Atlas URI is read from an ignored file and is never included in output.
"""
import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from bson import json_util
from pymongo import MongoClient, errors
from pymongo.write_concern import WriteConcern

from app.config import MONGO_DATABASE, MONGO_URI
from app.nosql import EXTERNAL_SCHEMA, PROFILE_SCHEMA, REVIEW_SCHEMA, initialize_mongo
from scripts.check_atlas_connection import validate_atlas_uri


COLLECTIONS = ('reviews', 'profiles', 'external_examples')
SCHEMAS = {'reviews': REVIEW_SCHEMA, 'profiles': PROFILE_SCHEMA,
           'external_examples': EXTERNAL_SCHEMA}
EXPECTED_INDEX_NAMES = {
    'reviews': {'_id_', 'uq_review_order', 'ix_review_branch_time',
                'ix_review_rating_tags', 'ix_review_sentiment_time', 'ix_review_pages'},
    'profiles': {'_id_', 'customer_id_1'},
    'external_examples': {'_id_', 'source_1_source_row_1'},
}


def canonical(document):
    """Canonical Extended JSON retains BSON types and sorts object keys."""
    return json_util.dumps(document, json_options=json_util.CANONICAL_JSON_OPTIONS,
                           sort_keys=True, ensure_ascii=False).encode('utf-8')


def fingerprint(documents):
    digest = hashlib.sha256()
    for document in sorted(documents, key=lambda item: canonical(item['_id'])):
        encoded = canonical(document)
        digest.update(len(encoded).to_bytes(8, 'big'))
        digest.update(encoded)
    return digest.hexdigest()


def indexes(collection):
    relevant = ('unique', 'sparse', 'expireAfterSeconds', 'partialFilterExpression',
                'collation', 'hidden')
    result = []
    for index in collection.list_indexes():
        entry = {'name': index['name'], 'key': list(index['key'].items())}
        for key in relevant:
            if key in index:
                entry[key] = index[key]
        result.append(entry)
    return sorted(result, key=lambda item: item['name'])


def collection_snapshot(db, name, present):
    if not present:
        return {'exists': False, 'count': 0, 'fingerprint_sha256': fingerprint([]),
                'validator_matches_authoritative': False, 'indexes': [],
                'storage': None, 'storage_unavailable_reason': 'collection_absent'}
    collection = db[name]
    options = collection.options()
    documents = list(collection.find({}))
    validator = options.get('validator')
    result = {
        'exists': True, 'count': len(documents),
        'fingerprint_sha256': fingerprint(documents),
        'validator_sha256': hashlib.sha256(canonical(validator or {})).hexdigest(),
        'validator_matches_authoritative': (
            validator == {'$jsonSchema': SCHEMAS[name]}
            and options.get('validationLevel', 'strict') == 'strict'
            and options.get('validationAction', 'error') == 'error'),
        'validation_level': options.get('validationLevel', 'strict'),
        'validation_action': options.get('validationAction', 'error'),
        'indexes': indexes(collection),
    }
    result['required_index_names_present'] = EXPECTED_INDEX_NAMES[name].issubset(
        {index['name'] for index in result['indexes']})
    if name == 'external_examples':
        result['dataset_summary'] = {
            'unique_source_rows': len({(doc.get('source'), doc.get('source_row'))
                                       for doc in documents}),
            'source_counts': dict(sorted(Counter(doc.get('source') for doc in documents).items())),
            'ground_truth_counts': {str(key): value for key, value in
                                    sorted(Counter(doc.get('sentiment') for doc in documents).items())},
            'prediction_counts': dict(sorted(Counter(
                (doc.get('prediction') or {}).get('label', 'missing')
                for doc in documents).items())),
        }
    try:
        stats = db.command('collStats', name)
        result['storage'] = {key: stats.get(key) for key in
                             ('size', 'storageSize', 'totalIndexSize')}
        result['storage_unavailable_reason'] = None
    except errors.OperationFailure as exc:
        result['storage'] = None
        result['storage_unavailable_reason'] = type(exc).__name__
    return result


def snapshot(db):
    names = sorted(db.list_collection_names())
    return {'database': db.name, 'collection_names': names,
            'collections': {name: collection_snapshot(db, name, name in names)
                            for name in COLLECTIONS}}


def doc_map(collection):
    return {canonical(doc['_id']): canonical(doc) for doc in collection.find({})}


def preflight(source, destination, source_before, destination_before):
    for name in COLLECTIONS:
        if not source_before['collections'][name]['exists']:
            raise ValueError('A required source collection is missing.')
        if not source_before['collections'][name]['validator_matches_authoritative']:
            raise ValueError('A source validator differs from the authoritative schema.')
        if name in destination_before['collection_names']:
            if not destination_before['collections'][name]['validator_matches_authoritative']:
                raise ValueError('An existing Atlas validator differs; collMod privilege is required.')
            source_docs = doc_map(source[name])
            destination_docs = doc_map(destination[name])
            if any(key not in source_docs or source_docs[key] != value
                   for key, value in destination_docs.items()):
                raise ValueError('Atlas contains an unrelated or conflicting target document.')


def probe_write_access(db):
    """Create, read, delete and drop one isolated temporary collection."""
    name = '__hf_phase5b_probe_' + uuid4().hex
    db.create_collection(name)
    try:
        collection = db[name].with_options(write_concern=WriteConcern(w='majority'))
        probe_id = uuid4().hex
        collection.insert_one({'_id': probe_id, 'phase': '5B',
                               'created_at': datetime.now(timezone.utc)})
        if collection.find_one({'_id': probe_id}, {'_id': 1}) is None:
            raise ValueError('Temporary write probe was not readable.')
        if collection.delete_one({'_id': probe_id}).deleted_count != 1:
            raise ValueError('Temporary write probe could not be removed.')
    finally:
        db.drop_collection(name)
    if name in db.list_collection_names():
        raise ValueError('Temporary probe collection was not removed.')
    return {'created': True, 'read': True, 'deleted': True, 'collection_dropped': True}


def copy_missing(source, destination):
    inserted = {}
    for name in COLLECTIONS:
        source_docs = list(source[name].find({}))
        destination_docs = doc_map(destination[name])
        missing = [doc for doc in source_docs if canonical(doc['_id']) not in destination_docs]
        collection = destination[name].with_options(write_concern=WriteConcern(w='majority'))
        for start in range(0, len(missing), 100):
            collection.insert_many(missing[start:start + 100], ordered=True)
        inserted[name] = len(missing)
    return inserted


def compare(source_snapshot, destination_snapshot):
    return {name: {
        'count_equal': (source_snapshot['collections'][name]['count'] ==
                        destination_snapshot['collections'][name]['count']),
        'fingerprint_equal': (source_snapshot['collections'][name]['fingerprint_sha256'] ==
                              destination_snapshot['collections'][name]['fingerprint_sha256']),
        'validator_equal': (source_snapshot['collections'][name].get('validator_sha256') ==
                            destination_snapshot['collections'][name].get('validator_sha256')),
        'indexes_equal': (source_snapshot['collections'][name]['indexes'] ==
                          destination_snapshot['collections'][name]['indexes']),
        'destination_authoritative_validator':
            destination_snapshot['collections'][name]['validator_matches_authoritative'],
        'destination_required_indexes':
            destination_snapshot['collections'][name].get('required_index_names_present', False),
    } for name in COLLECTIONS}


def safe_error(exc):
    result = {'type': type(exc).__name__}
    if isinstance(exc, errors.OperationFailure):
        result['code'] = exc.code
        result['code_name'] = (exc.details or {}).get('codeName')
    if isinstance(exc, ValueError):
        # Only our fixed, non-sensitive messages reach this branch.
        result['reason'] = str(exc)
    return result


def run(args):
    if urlsplit(MONGO_URI).hostname != 'mongo' or MONGO_DATABASE != 'hawkerflow_current':
        raise ValueError('Run from the default Docker Compose app configuration.')
    uri = args.secret_file.read_text(encoding='utf-8').strip()
    validate_atlas_uri(uri)
    backup = args.backup
    if args.mode in ('probe', 'migrate') and (
            not backup or not backup.is_file() or backup.stat().st_size == 0):
        raise ValueError('A completed local mongodump backup is required before writes.')
    result = {'started_at_utc': datetime.now(timezone.utc).isoformat(),
              'mode': args.mode, 'status': 'started', 'source_database': MONGO_DATABASE,
              'destination_database': args.database,
              'backup': ({'file_name': backup.name, 'bytes': backup.stat().st_size,
                          'sha256': hashlib.sha256(backup.read_bytes()).hexdigest()}
                         if backup and backup.is_file() else None),
              'fingerprint_method': 'SHA-256 of length-prefixed, sorted canonical Extended JSON documents including _id'}
    with MongoClient(MONGO_URI, serverSelectionTimeoutMS=10000) as local_client, \
            MongoClient(uri, tls=True, tlsAllowInvalidCertificates=False,
                        tlsAllowInvalidHostnames=False, serverSelectionTimeoutMS=10000) as atlas_client:
        local_client.admin.command('ping')
        atlas_client.admin.command('ping')
        local_hello = local_client.admin.command('hello')
        atlas_hello = atlas_client.admin.command('hello')
        result['source_server'] = {
            'version': local_client.admin.command('buildInfo').get('version'),
            'max_wire_version': local_hello.get('maxWireVersion'),
            'replica_set': bool(local_hello.get('setName')),
        }
        result['destination_server'] = {
            'version': atlas_client.admin.command('buildInfo').get('version'),
            'max_wire_version': atlas_hello.get('maxWireVersion'),
            'replica_set': bool(atlas_hello.get('setName')),
            'tls_certificate_validation': True,
        }
        source = local_client[MONGO_DATABASE]
        destination = atlas_client[args.database]
        result['source_before'] = snapshot(source)
        result['destination_before'] = snapshot(destination)
        if args.mode == 'audit':
            result['status'] = 'passed'
        elif args.mode == 'probe':
            result['write_probe'] = probe_write_access(destination)
            result['destination_after'] = snapshot(destination)
            if result['destination_before'] != result['destination_after']:
                raise ValueError('Temporary probe changed persistent destination state.')
            result['status'] = 'passed'
        elif args.mode == 'migrate':
            preflight(source, destination, result['source_before'], result['destination_before'])
            initialize_mongo(destination, skip_unchanged_validators=True)
            result['inserted'] = copy_missing(source, destination)
            result['source_after'] = snapshot(source)
            result['destination_after'] = snapshot(destination)
            result['comparison'] = compare(result['source_after'], result['destination_after'])
            result['source_unchanged'] = result['source_before'] == result['source_after']
            result['destination_matches_source'] = all(all(values.values()) for values in
                                                       result['comparison'].values())
            result['idempotent_rerun'] = (sum(result['inserted'].values()) == 0 and
                                          result['destination_before'] == result['destination_after'])
            if not result['source_unchanged'] or not result['destination_matches_source']:
                raise ValueError('Post-migration verification failed.')
            result['status'] = 'passed'
        elif args.mode == 'verify':
            result['comparison'] = compare(result['source_before'], result['destination_before'])
            result['destination_matches_source'] = all(all(values.values()) for values in
                                                       result['comparison'].values())
            if not result['destination_matches_source']:
                raise ValueError('Source and destination do not match.')
            result['status'] = 'passed'
    result['finished_at_utc'] = datetime.now(timezone.utc).isoformat()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('audit', 'probe', 'migrate', 'verify'), required=True)
    parser.add_argument('--secret-file', type=Path, default=Path('secrets/mongo_atlas_uri'))
    parser.add_argument('--database', default='hawkerflow_current')
    parser.add_argument('--backup', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = run(args)
    except (OSError, ValueError, errors.PyMongoError) as exc:
        result = {'finished_at_utc': datetime.now(timezone.utc).isoformat(),
                  'mode': args.mode, 'status': 'failed', 'error': safe_error(exc)}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + '\n',
                           encoding='utf-8')
    print(json.dumps({'mode': result['mode'], 'status': result['status'],
                      'output': str(args.output), 'error': result.get('error')}, sort_keys=True))
    raise SystemExit(0 if result['status'] == 'passed' else 1)


if __name__ == '__main__':
    main()
