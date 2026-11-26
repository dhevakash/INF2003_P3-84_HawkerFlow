from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from bson import ObjectId

from app.nosql import EXTERNAL_SCHEMA, PROFILE_SCHEMA, REVIEW_SCHEMA, initialize_mongo
from scripts.migrate_mongo_atlas import canonical, fingerprint, preflight


def test_canonical_fingerprint_preserves_bson_types_and_is_order_independent():
    identifier = ObjectId()
    first = {'_id': identifier, 'created_at': datetime(2026, 1, 1, tzinfo=timezone.utc),
             'nested': {'value': 3}}
    second = {'_id': ObjectId(), 'text': 'example'}
    assert fingerprint([first, second]) == fingerprint([second, first])
    assert canonical(first) != canonical({'_id': str(identifier),
                                           'created_at': '2026-01-01', 'nested': {'value': 3}})
    assert fingerprint([first]) != fingerprint([{'_id': identifier, 'nested': {'value': 4},
                                                'created_at': first['created_at']}])


def test_preflight_rejects_unrelated_destination_document():
    source = {'reviews': MagicMock()}
    destination = {'reviews': MagicMock()}
    source['reviews'].find.return_value = [{'_id': ObjectId(), 'text': 'source'}]
    destination['reviews'].find.return_value = [{'_id': ObjectId(), 'text': 'unrelated'}]
    source_before = {'collections': {name: {'exists': True, 'validator_matches_authoritative': True}
                                     for name in ('reviews', 'profiles', 'external_examples')}}
    destination_before = {'collection_names': ['reviews'],
                          'collections': {'reviews': {'validator_matches_authoritative': True}}}
    with pytest.raises(ValueError, match='unrelated or conflicting'):
        preflight(source, destination, source_before, destination_before)


def test_existing_authoritative_validators_do_not_require_collmod():
    schemas = {'reviews': REVIEW_SCHEMA, 'profiles': PROFILE_SCHEMA,
               'external_examples': EXTERNAL_SCHEMA}
    db = MagicMock()
    db.list_collection_names.return_value = list(schemas)
    db.__getitem__.side_effect = lambda name: collections[name]
    collections = {}
    for name, schema in schemas.items():
        collection = MagicMock()
        collection.options.return_value = {'validator': {'$jsonSchema': schema},
                                           'validationLevel': 'strict',
                                           'validationAction': 'error'}
        collections[name] = collection
    db.reviews = collections['reviews']
    db.profiles = collections['profiles']
    db.external_examples = collections['external_examples']
    initialize_mongo(db, skip_unchanged_validators=True)
    db.command.assert_not_called()
    db.create_collection.assert_not_called()
    assert collections['reviews'].create_index.call_count == 5
