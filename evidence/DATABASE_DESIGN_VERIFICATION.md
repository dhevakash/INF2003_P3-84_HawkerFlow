# Phase 2: database design and documentation verification

Date: 25 November 2026. Status: documentation ready for approval, with existing
installation drift explicitly recorded. No commit or push was performed.

## 1. Implemented

Inspected the SQLAlchemy model, generated DDL, migration scripts 001–006, MongoDB
validators/index declarations, SQL analytics and forecast builders, MongoDB
aggregations, review/profile/account write paths and the existing documentation.
Compared those declarations with read-only live schema metadata.

The authoritative relational model contains **14 tables, 88 columns and 25 foreign
keys**. The complete ERD now includes stock_adjustments and loyalty_adjustments,
all column/key information and relationship cardinalities. Two focused relational
views accompany it. Three document diagrams cover reviews, profiles and
external_examples, including separate Yelp ground truth and prediction fields.
Architecture and cross-database diagrams explain the application validation boundary.

The dictionaries distinguish SQL constraints from service invariants, ORM defaults
from SQL defaults, declared indexes from engine-generated indexes, and the current
model from this installation's older schema. Design notes justify the database
split and explicitly document the absence of cross-database FKs, cascades and
distributed atomic commit.

## 2. Files added or modified

| Files | Purpose |
|---|---|
| [docs/DATABASE_DESIGN.md](../docs/DATABASE_DESIGN.md) | Authority, relationships, invariants, split, consistency and migration assessment |
| [docs/RELATIONAL_DATA_DICTIONARY.md](../docs/RELATIONAL_DATA_DICTIONARY.md) | All 14 tables, fields, defaults, checks, PK/FK/unique/index definitions and descriptions |
| [docs/RELATIONAL_INDEXES.md](../docs/RELATIONAL_INDEXES.md) | Declared and observed index inventory |
| [docs/MONGODB_DOCUMENT_DICTIONARY.md](../docs/MONGODB_DOCUMENT_DICTIONARY.md) | Nested fields, validators and declared indexes for all three collections |
| [docs/ADVANCED_QUERIES.md](../docs/ADVANCED_QUERIES.md) | Current SQL and MongoDB analytics, calculations and limitations |
| [database/er_diagram.mmd](../database/er_diagram.mmd) | Complete editable Mermaid ERD |
| database/sql/schema.generated.sql; database/sql/queries.sql | Regenerated metadata DDL and eight current SQL statement exports |
| database/nosql/{reviews,profiles,external_examples}.schema.json | Validator exports from the initializer declarations |
| [database/nosql/aggregation-pipelines.json](../database/nosql/aggregation-pipelines.json) | Four exact pipeline exports, including Yelp evaluation |
| [docs/diagrams/README.md](../docs/diagrams/README.md) | Diagram catalogue, links, scope and reproduction commands |
| docs/diagrams/{relational-erd,relational-stock,relational-sales-points,mongo-reviews,mongo-profiles,mongo-external_examples,system-architecture,cross-database-relationships}.{dot,svg,png} | Eight editable DOT sources, eight SVGs and eight high-resolution PNGs |
| docs/diagrams/render-verification.json | Actual renderer version, dimensions and warnings |
| docs/diagram-tools/{package.json,package-lock.json,render.mjs,.gitignore} | Pinned documentation-only renderer; local node_modules excluded |
| scripts/{generate_database_docs,audit_database_documentation,verify_database_docs}.py | Offline generator, read-only live audit and offline coverage checks |
| database/documentation/{schema_inventory,generated-files,live_schema_audit,offline-verification,record-preservation}.json | Machine-readable source inventory, generated file manifest and verification evidence |
| README.md; docs/ARCHITECTURE.md; database/nosql/README.md | Navigation and corrected implementation descriptions |
| evidence/DATABASE_DESIGN_VERIFICATION.md | This verification report |

The [generated manifest](../database/documentation/generated-files.json) lists
the generator's 16 content outputs; the manifest itself is its 17th output.
The diagram catalogue lists each image individually. Existing application and
dataset changes from Phase 1 remain in the working tree and are not Phase 2 changes.

## 3. Tests performed and actual results

| Check | Actual result |
|---|---|
| `python scripts/generate_database_docs.py --check` in the existing app container | PASS: 17 generated artifacts match declarations; 14 tables, 88 columns, 25 FKs, three collections; no database access |
| `python scripts/verify_database_docs.py` on the host | PASS: table/column coverage, 25 DOT FK edges, dictionary fields, three schema exports, eight valid SVG/PNG pairs with matching dimensions |
| `npm.cmd run render --prefix docs/diagram-tools` | PASS: all eight DOT diagrams rendered; zero Graphviz warnings |
| Visual inspection of all eight PNG exports | Completed; fields, nested documents and architecture labels visible. Full ERD needs enlarged viewing; focused figures provided |
| Read-only live metadata audit | Completed; expected 14 tables and two views present; drift recorded below |
| Full-record before/after fingerprint comparison | PASS: all 14 SQL tables, reviews, profiles and external_examples unchanged; Yelp remains 1,000 documents |

The initial offline verification run failed because the checker expected backticks
around dictionary column names. The dictionary uses plain table cells. The checker
was corrected to validate each field in its own table section; the rerun passed.
This was a verification-script error, not an application regression.

No application regression suite, write-path tests, migrations, seeders or benchmark
experiments were run in this documentation-only phase. Thus this report does not
claim that application functionality or migration execution was revalidated.

## 4. Evidence and reproduction

- [Offline results](../database/documentation/offline-verification.json).
- [Live schema audit](../database/documentation/live_schema_audit.json), including actual types/defaults, validators and indexes.
- [Record preservation](../database/documentation/record-preservation.json), containing counts and SHA-256 fingerprints, never row contents.
- [Renderer results](../docs/diagrams/render-verification.json): complete ERD 6,400 × 10,490 pixels; other PNGs 3,600 pixels wide; SVGs are resolution-independent.
- [Reproduction instructions](../docs/diagrams/README.md).

Record preservation used the existing `operational_snapshot` and `fingerprint`
helpers in scripts/integrate_datasets.py. At phase start and finish, read all SQL
tables and MongoDB collections, include external_examples explicitly, and compare
the canonical counts/hashes. The saved evidence contains both snapshots. Importing
these helpers does not invoke the integration command; do not run the integration
script to repeat a read-only check.

## 5. Discrepancies corrected and remaining limitations

Documentation corrections include omitted adjustment tables/relationships,
optional one-to-one user/customer links, SQL's zero-or-more order-line cardinality,
exclusive nullable movement origins, composite uniqueness, separate loyalty audit
records, nested MongoDB sentiment/prediction structures and application-validated
references. Query notes now distinguish net branch revenue from gross item totals,
rating-based complaint tags from text sentiment, SQL aggregates from Python
forecast calculations, and Python reply-array edits with compare-and-set from
MongoDB aggregation updates. Sentiment backfill checks the original text in its
update predicate; its hash is used for staleness detection.

The inspected installation has these **unfixed, pre-existing** differences:

- branch_stock lacks reorder_level and ck_stock_reorder_level.
- stock_receipts lacks reference, request_key, request_hash, balance_after and the
  unique request-key constraint. These changes are declared by migration 006.
- The reviews validator lacks sentiment_analysis, and reviews lacks
  ix_review_sentiment_time and ix_review_pages. Extra top-level fields are allowed,
  so existing sentiment objects can be stored without that property's validation.
- Profiles and external_examples validators and declared indexes match the code.

These differences can affect stock-planning/receipt operations and sentiment query
validation/performance. No repair was attempted because this phase forbids database
changes. The audit compares column presence/nullability, keys, checks and indexes;
it records types/defaults without automatically asserting semantic equivalence.
Mermaid is retained as editable source but was not rendered; delivered images use
DOT. Dense ERD endpoint labels may require zooming; the data dictionary is the
unambiguous relationship reference. No cross-store transaction/orphan-repair
mechanism is implied by the diagrams.

## 6. Approval readiness

**Ready for approval as Phase 2 documentation.** Application functionality,
database records and Docker volumes were not modified. Existing live schema drift
remains a separate implementation task. Nothing has been committed or pushed.
