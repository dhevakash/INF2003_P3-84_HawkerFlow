# MongoDB schema exports

See the [document dictionary](../../docs/MONGODB_DOCUMENT_DICTIONARY.md),
[editable document diagrams](../../docs/diagrams/README.md),
[advanced query catalogue](../../docs/ADVANCED_QUERIES.md) and generated
`aggregation-pipelines.json`. Validators and index declarations are captured using
an in-memory recorder; exporting documentation does not initialise any database.

Generated from app/nosql.py for inspection. The Python module is authoritative. Initialize real validators and indexes using python -m app.cli init-db. API/Pydantic validation alone is not server validation.

For the opt-in Atlas copy and verification procedure, see
[Phase 5B migration](../../docs/ATLAS_DATA_MIGRATION.md). Local Compose defaults
to local MongoDB. The separate [Phase 7E deployment](../../evidence/PHASE7E_COMPLETION.md)
uses Atlas. Phase 8C verified the initializer and legacy validator upgrade on a
disposable local MongoDB; the deployed validator was outside that check.

## External examples upgrade and analytics

`sentiment` remains the UCI ground-truth integer (0 negative, 1 positive).
The optional `prediction` object stores label, score, method, text hash and timestamp.
The exported schema is generated from `EXTERNAL_SCHEMA` in `app/nosql.py`.

`initialize_external_examples(db)` is the scoped migration: `collMod` updates an
existing validator, or creates the collection if absent, and ensures the unique
`(source, source_row)` index. Import commands invoke it. Documents are retained;
prediction is optional for compatibility. No SQL migration or reset is needed.
Conflicting source records or duplicate identities require inspection, not deletion.

`yelp_pipeline()` in `app/services/external_sentiment.py` is authoritative. Run
`python scripts/evaluate_sentiment.py --dataset yelp` after import to refresh
missing/stale predictions, aggregate, and verify results against Python counts.
Calling the pipeline alone does not refresh predictions. Saved analytics include
misclassified source rows; retrieve their text with
`external_examples.findOne({source: 'UCI_YELP', source_row: <row>})`.
