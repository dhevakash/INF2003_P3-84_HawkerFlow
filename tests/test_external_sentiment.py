from collections import Counter
from pathlib import Path
import pytest
from app.services.external_sentiment import load_yelp, metrics

YELP = Path(__file__).resolve().parents[1]/'data/raw/uci_yelp_labelled.txt'


def test_complete_source_retains_original_repeated_sentences():
    rows = load_yelp(YELP)
    assert len(rows) == len({r['source_row'] for r in rows}) == 1000
    assert Counter(r['sentiment'] for r in rows) == {0: 500, 1: 500}
    assert len({r['text'] for r in rows}) == 996
    assert all(not {'order_id', 'customer_id', 'branch_id'} & r.keys() for r in rows)


@pytest.mark.parametrize('content', ['bad row', 'text\t2', '\t1', 'text\t1\n'])
def test_rejects_invalid_or_incomplete_source(tmp_path, content):
    path = tmp_path/'invalid.txt'
    path.write_text(content)
    with pytest.raises(ValueError):
        load_yelp(path)


def test_metrics_include_neutral_errors_and_zero_denominators():
    result = metrics({'negative': {'negative': 3, 'neutral': 1, 'positive': 1},
                      'positive': {'negative': 2, 'neutral': 1, 'positive': 2}})
    assert result['accuracy'] == .5
    assert result['neutral_prediction_rate'] == .2
    assert result['per_class']['positive']['precision'] == pytest.approx(2/3)
    assert result['per_class']['positive']['recall'] == .4
    assert result['per_class']['positive']['f1'] == .5
    neutral = metrics({label: {'negative': 0, 'neutral': 5, 'positive': 0} for label in ['negative', 'positive']})
    assert neutral['accuracy'] == 0 and neutral['neutral_prediction_rate'] == 1
    assert neutral['macro_average'] == dict(precision=0, recall=0, f1=0)


@pytest.mark.integration
def test_real_external_import_evaluation_and_validation():
    import os
    from uuid import uuid4
    if os.getenv('RUN_DATASET_INTEGRATION') != '1':
        pytest.skip('Explicit opt-in; creates and drops only a unique temporary collection.')
    from app.nosql import mongo_db, EXTERNAL_SCHEMA
    from app.services.external_sentiment import import_yelp, evaluate_yelp
    from pymongo.errors import DuplicateKeyError, WriteError
    db = mongo_db()
    name = 'test_external_' + uuid4().hex
    collection = db.create_collection(name, validator={'$jsonSchema': EXTERNAL_SCHEMA})
    try:
        assert import_yelp(collection, YELP)['inserted'] == 1000
        report = evaluate_yelp(collection, YELP)
        assert report['rows'] == 1000 and report['predictions_updated'] == 1000
        before = list(collection.find({}).sort('source_row', 1))
        assert import_yelp(collection, YELP)['inserted'] == 0
        assert evaluate_yelp(collection, YELP)['predictions_updated'] == 0
        assert before == list(collection.find({}).sort('source_row', 1))
        assert report['aggregation']['duplicate_identities'] == []
        assert sum(r['count'] - 1 for r in report['aggregation']['duplicate_texts']) == 4
        row = load_yelp(YELP)[0]
        with pytest.raises(DuplicateKeyError):
            collection.insert_one(row)
        with pytest.raises(WriteError):
            collection.update_one({'source_row': 1}, {'$set': {'prediction.label': 'invalid'}})
        # Refuse conflicting truth, preserve it rather than silently replace it.
        collection.update_one({'source_row': 1}, {'$set': {'sentiment': 0}})
        with pytest.raises(ValueError):
            import_yelp(collection, YELP)
        assert collection.find_one({'source_row': 1})['sentiment'] == 0
    finally:
        db.drop_collection(name)


@pytest.mark.integration
def test_external_validator_upgrade_preserves_legacy_rows():
    import os
    import copy
    from uuid import uuid4
    if os.getenv('RUN_DATASET_INTEGRATION') != '1':
        pytest.skip('Explicit opt-in; uses a unique temporary database.')
    from app.nosql import mongo_db, EXTERNAL_SCHEMA, initialize_external_examples
    client = mongo_db().client
    name = 'hf_external_' + uuid4().hex + '_test'
    db = client[name]
    legacy = copy.deepcopy(EXTERNAL_SCHEMA)
    del legacy['properties']['prediction']
    try:
        db.create_collection('external_examples', validator={'$jsonSchema': legacy})
        db.external_examples.insert_one(load_yelp(YELP)[0])
        before = list(db.external_examples.find({}))
        initialize_external_examples(db)
        initialize_external_examples(db)
        assert list(db.external_examples.find({})) == before
        options = db.external_examples.options()
        assert options['validator']['$jsonSchema'] == EXTERNAL_SCHEMA
        assert options['validationLevel'] == 'strict'
        assert options['validationAction'] == 'error'
        assert any(i.get('unique') and list(i['key'].items()) == [('source', 1), ('source_row', 1)]
                   for i in db.external_examples.list_indexes())
    finally:
        client.drop_database(name)
