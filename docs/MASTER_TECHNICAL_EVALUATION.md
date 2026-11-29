# HawkerFlow: final database engineering evaluation

**Evidence cut-off:** 26 November 2026 (Singapore). This is the technical
evidence master for the INF2003 final report, not the university's ten-page
submission. The [final performance analysis](FINAL_PERFORMANCE_EVIDENCE.md),
[evidence catalogue](../evidence/EVIDENCE_INDEX.md) and
[academic audit](ACADEMIC_REQUIREMENTS_AUDIT.md) support selecting concise
figures for that report. Numbers below are measured or counted where stated;
architectural plans are explicitly labelled as proposals.

## System and database design

The browser uses FastAPI. MariaDB/InnoDB owns identities, catalogues, recipes,
branch stock, checkout, historical orders and loyalty ledgers. MongoDB owns
purchase reviews with embedded replies, customer preferences, and a separate
external Yelp collection. The [architecture diagram](diagrams/system-architecture.svg)
and [complete ERD](diagrams/relational-erd.svg) show the implemented design:
14 SQL tables, 88 columns, 25 foreign keys and three MongoDB application
collections. The [relational dictionary](RELATIONAL_DATA_DICTIONARY.md),
[MongoDB dictionary](MONGODB_DOCUMENT_DICTIONARY.md),
[cross-database diagram](diagrams/cross-database-relationships.svg),
[SQL query catalogue](ADVANCED_QUERIES.md) and
[exported MongoDB pipelines](../database/nosql/aggregation-pipelines.json)
provide the precise definitions. The SQLAlchemy models, six migrations and
`app/nosql.py` are authoritative; generated DDL and validator exports document
them. [Phase 2 verification](../evidence/DATABASE_DESIGN_VERIFICATION.md)
checked coverage and diagram rendering.

MariaDB gives checkout one atomic transaction across order lines, stock
deductions and points entries, with row locks, keys and CHECK constraints.
MongoDB accommodates optional review categories and bounded embedded replies.
The split is a modelling choice for these business invariants, not a claim that
either database cannot store the other data. A review's customer, order and
branch identifiers are checked by the FastAPI service against MariaDB before a
MongoDB write; there is **no cross-database foreign key or distributed
transaction**. A later SQL or MongoDB failure cannot be made globally atomic
by the current implementation. See [design and consistency notes](DATABASE_DESIGN.md).

Local development defaults to a Docker Compose app, MariaDB and MongoDB on
persistent volumes. The [Atlas integration experiment](ATLAS_APPLICATION_INTEGRATION.md)
used an explicit local Compose override. The later [Phase 7E release](../evidence/PHASE7E_COMPLETION.md)
records the separate public deployment with Nginx and MariaDB on Sydney EC2 and
Atlas reported in Singapore. It records the production security and recovery
checks available at release time. The [verified factsheet](FINAL_PROJECT_FACTSHEET.md)
states which observations came from Phase 8A and which remain historical.

## Real and synthetic data, sentiment and feedback analytics

The [source record](../data/README.md) identifies 107 historical NEA hawker
centre records (2016 reference data) and 1,000 UCI Yelp sentences. Five NEA
addresses locate **fictional** branches; 102 other NEA records remain reference
data. The UCI Yelp rows are preserved in `external_examples` with 500 negative
and 500 positive original labels and 1,000 unique source-row identities. The
source itself repeats four exact text/label pairs (996 unique texts). Yelp rows
do not have invented customer, order or branch relationships. Accounts, sales,
stock and the 40 operational feedback records are synthetic demonstration data.
The 24 manually authored sentiment examples are a separate regression set.
[Phase 1 evidence](../evidence/DATASET_INTEGRATION.md) records official source
comparisons, importer idempotency and operational preservation.

VADER 3.3.2 was applied without training or threshold tuning. MongoDB stores
original `sentiment` truth separately from `prediction`. For the 1,000 Yelp
rows, [the stored evaluation](../evidence/yelp_evaluation.json) gives 646
correct, **64.60% accuracy**, **87.69% two-class macro precision**,
**64.60% macro recall**, **72.23% macro F1** and **24.50% neutral prediction
rate**. Neutral predictions count as errors against the binary truth classes.

| Ground truth → prediction | Negative | Neutral | Positive |
|---|---:|---:|---:|
| Negative (500) | 235 | 171 | 94 |
| Positive (500) | 15 | 74 | 411 |

The [Feedback Insights implementation](FEEDBACK_INSIGHTS.md) exposes separate
Staff/Admin Yelp analytics and drill-down, with MongoDB aggregate counts and
the same six whole-word theme rules for external and operational feedback.
Actual Yelp theme counts are food quality 196, waiting time 57, customer service
137, cleanliness 13, portion size 18 and value 42. The corresponding synthetic
HawkerFlow counts are 24, 16, 24, 0, 0 and 0 out of 40. These are **mentions**,
not aspect sentiment or comparable business satisfaction rates. The balanced
English Yelp sentences are not representative of Singapore hawker customers.
[Phase 2A verification](../evidence/FEEDBACK_INSIGHTS_VERIFICATION.md)
reports backend, UI, HTTP and source cross-checks; a manual real-browser visual
pass remains advisable.

## Migration and operational integrity

[Phase 3 before/after audits](SCHEMA_SYNCHRONISATION.md) show that migration
006's stock-planning/receipt fields and MongoDB review sentiment validator and
indexes were missing in the older running installation, then synchronised with
the authoritative source. The final audit reported zero declared SQL
differences, three matching MongoDB validators and no missing declared MongoDB
indexes. All original columns/documents in 14 SQL tables and three MongoDB
collections retained matching fingerprints. The [backup manifest](../database/documentation/phase3-backup-manifest.json)
records backup verification without packaging the sensitive archives. The
schema and [query documentation](ADVANCED_QUERIES.md) reflect the post-migration
implementation. A database index's existence is distinct from its use by a
particular plan.

## Configuration and performance

[Phase 4A](../database/documentation/SYSTEM_CONFIGURATION.md) collected host,
container, application and database baselines, including actual table/collection
counts and storage. The [performance evidence report](FINAL_PERFORMANCE_EVIDENCE.md)
recomputes and explains 2,460 saved timed **layer observations** across Phases
4B/4C/5D: 360 matched scalability calls, 780 individual-action/API layer
observations and 1,320 local/Atlas layer observations. Its unified
[82-row statistics table](../evidence/phase5e_latency_statistics.csv) contains
mean, median, P95 and sample SD, with the original raw JSON/CSV as authority.
Paired backend and HTTP timings are the same requests measured at two layers;
the 2,460 total is not an independent-request count. The 4C pilot is excluded.

Phase 4B compared identical generated review-tag inputs and independently
equivalent answers at 1,000, 10,000 and 100,000 rows/documents, baseline and
indexed, in both databases. At 100,000, baseline client median was 184.468 ms
for MariaDB and 157.905 ms for MongoDB; indexed medians were 168.190 and
155.401 ms. At 10,000, both indexed medians were **higher** than baseline.
EXPLAIN showed expected scan-to-index access-path changes, but reduced examined
records did not guarantee lower end-to-end latency. These figures are for one
normalized SQL versus array-document aggregation, not a general DBMS ranking.
[Phase 4B raw and report](../evidence/PHASE4B_COMPLETION.md).

Phase 4C measured CRUD, transactional checkout, sales analytics, inventory
forecasting, embedded replies, operational feedback and Yelp analytics on
isolated test databases. Client-observed direct database latency, backend
processing and HTTP response latency are separately reported. For example,
checkout medians were 8.717 ms direct-database, 16.530 ms backend and
17.996 ms HTTP; these came from different call paths and must not be subtracted
as a precise overhead decomposition. Seven one-off server plan diagnostics
remain separate. [Phase 4C raw and report](../evidence/PHASE4C_COMPLETION.md).

Phase 5D used one client environment and equivalent temporary fixtures to
compare local MongoDB with Atlas for representative database operations, four
API endpoints and review-tag aggregation at 1,000/10,000/100,000 documents.
For 100,000 baseline documents, median client latency was 224.656 ms local and
198.439 ms Atlas; at 1,000 it was 3.995 versus 18.863 ms. Ping was recorded
separately. Network path, TLS, replica acknowledgement, shared-tier scheduling,
versions and host state all contribute; Atlas was not universally faster or
slower. Atlas `executionStats` explain was available, while cluster-wide
`serverStatus` and monitoring history were unavailable to the scoped user.
[Phase 5D raw and report](../evidence/PHASE5D_COMPLETION.md).

All experiments used isolated temporary objects and recorded cleanup and
operational fingerprints. They do not establish concurrent throughput,
cold-cache behavior, multi-day significance or production capacity. The laptop
had low free RAM at baseline and later exhausted resources during Phase 5D;
no heavy experiment was rerun for this consolidation.

## Atlas alternative and handover

[Phase 5A](../evidence/PHASE5A_VERIFICATION.md) verified Atlas TLS,
authentication, database access and server compatibility without writes.
[Phase 5B](../evidence/PHASE5B_MIGRATION.md) copied the three collections with
original BSON/document IDs, validators and indexes; idempotency inserted zero
duplicates, and local/Atlas counts and fingerprints matched at 40/50/1,000.
[Phase 5C](../evidence/PHASE5C_VERIFICATION.md) exercised opt-in Atlas-connected
application routes, roles, ownership checks, temporary CRUD, controlled failure
and return to local. The temporary simulated MongoDB failure left the health
route at HTTP 200 with `mongo=unavailable`; clients must inspect its fields.
[Phase 5D final](../evidence/phase5d_final_mongo.json) and
[post-crash check](../evidence/phase5d_postcrash_mongo.json) again found
local/Atlas equality. **Subsequent writes are not automatically synchronised**;
any future switch requires a new consistency and write-reconciliation plan.

Use the [Compass inspection guide](MONGODB_COMPASS_GUIDE.md) to collect redacted
database screenshots for submission. The Phase 8C release candidate is for owner
review. See the [final report corrections](FINAL_REPORT_CORRECTIONS.md) and
[deployment handover](PHASE8C_DEPLOYMENT_HANDOVER.md). Exclude private backup
archives, credentials, connection settings and personal data from the package.
