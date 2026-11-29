# HawkerFlow final database evidence index

The [final Phase 8 integration report](PHASE8_INTEGRATION_COMPLETION.md) records
combined Phase 8A–8C fixes including HF8B-06, Phase 8D infrastructure, merge checks
and the proposed app-only rollout. The subsequent [Phase 8F final release](PHASE8F_FINAL_PRODUCTION_RELEASE.md)
records its approved execution, fresh encrypted-backup verification, production API/
browser results, preservation checks and retained rollback assets.

Current website: **https://hawkerflow.app/** (Cloudflare), with **https://3.27.224.75/**
as direct fallback. [Phase 8D completion](PHASE8D_COMPLETION.md),
[sanitised read-only evidence](phase8d_inspection.json),
[configuration/renewal/rollback guide](../docs/PHASE8D_DOMAIN_CONFIGURATION.md) and
[editable/current architecture](../docs/diagrams/system-architecture.dot) record the
owner's manual infrastructure changes. Earlier phases remain historical evidence.

This is a **curated, non-sensitive index**, not a ZIP of the entire workspace.
Use [the master technical evaluation](../docs/MASTER_TECHNICAL_EVALUATION.md),
[final performance analysis](../docs/FINAL_PERFORMANCE_EVIDENCE.md),
[academic audit](../docs/ACADEMIC_REQUIREMENTS_AUDIT.md) and
[Compass inspection guide](../docs/MONGODB_COMPASS_GUIDE.md) as report-writing
entry points. All links below point to actual existing files; no screenshot
is claimed. The [Phase 5E verifier](phase5e_evidence_verification.json)
checks the saved measurement sources and statistics.

Teammates can use [the setup/presentation guide](../docs/TEAM_SETUP.md) and
[README](../README.md) to run the local demo. The [Phase 7D checkpoint](PHASE7D_DEPLOYMENT_STATUS.md)
records deployment preparation. The later [Phase 7E report](PHASE7E_COMPLETION.md)
records public HTTPS release. See [Phase 8A audit](PHASE8A_FACT_CHECK.md),
[Phase 8B bugs](PHASE8B_BUG_REGISTER.md), [Phase 8C regression](PHASE8C_REGRESSION_RESULTS.md)
and the [verified factsheet](../docs/FINAL_PROJECT_FACTSHEET.md) for subsequent checks.

## Eight database diagrams

| Figure | Report-ready vector | High-resolution raster | Editable source |
|---|---|---|---|
| Full 14-table relational ERD | [SVG](../docs/diagrams/relational-erd.svg) | [PNG](../docs/diagrams/relational-erd.png) | [DOT](../docs/diagrams/relational-erd.dot), [Mermaid](../database/er_diagram.mmd) |
| Sales and loyalty | [SVG](../docs/diagrams/relational-sales-points.svg) | [PNG](../docs/diagrams/relational-sales-points.png) | [DOT](../docs/diagrams/relational-sales-points.dot) |
| Stock and adjustments | [SVG](../docs/diagrams/relational-stock.svg) | [PNG](../docs/diagrams/relational-stock.png) | [DOT](../docs/diagrams/relational-stock.dot) |
| MongoDB reviews | [SVG](../docs/diagrams/mongo-reviews.svg) | [PNG](../docs/diagrams/mongo-reviews.png) | [DOT](../docs/diagrams/mongo-reviews.dot) |
| MongoDB profiles | [SVG](../docs/diagrams/mongo-profiles.svg) | [PNG](../docs/diagrams/mongo-profiles.png) | [DOT](../docs/diagrams/mongo-profiles.dot) |
| MongoDB external examples | [SVG](../docs/diagrams/mongo-external_examples.svg) | [PNG](../docs/diagrams/mongo-external_examples.png) | [DOT](../docs/diagrams/mongo-external_examples.dot) |
| System architecture | [SVG](../docs/diagrams/system-architecture.svg) | [PNG](../docs/diagrams/system-architecture.png) | [DOT](../docs/diagrams/system-architecture.dot) |
| Cross-database relationships | [SVG](../docs/diagrams/cross-database-relationships.svg) | [PNG](../docs/diagrams/cross-database-relationships.png) | [DOT](../docs/diagrams/cross-database-relationships.dot) |

[Render dimensions/checks](../docs/diagrams/render-verification.json) and
[diagram reproduction](../docs/diagrams/README.md) identify the renderer and
scope. The full ERD is best used enlarged; focused diagrams fit normal pages.

## Performance charts and statistical data

| Phase | Chart vectors (matching PNGs in the same directory) | Saved data and plans |
|---|---|---|
| 4B | [Scalability](phase4b_scalability.svg), [index effect](phase4b_index_effect.svg) | [360 raw samples](phase4b_raw_measurements.csv), [12 statistical rows](phase4b_statistics.csv), [plans/storage](phase4b_plan_summary.csv), [verification](phase4b_verification.json), three `benchmark_{1000,10000,100000}_*.json` raw runs |
| 4C | [CRUD](phase4c_crud.svg), [analytics](phase4c_analytics.svg), [API latency](phase4c_api.svg) | [780 layer observations](phase4c_raw_measurements.csv), [26 statistical rows](phase4c_latency_statistics.csv), [seven server diagnostics](phase4c_server_plans.csv), [final raw JSON](phase4c_raw_hf_perf_2e5752c29707.json), [verification](phase4c_verification.json) |
| 5D | [Operations](phase5d_operations.svg), [API latency](phase5d_api.svg), [scalability](phase5d_scalability.svg) | [1,320 layer observations](phase5d_raw_measurements.csv), [44 statistical rows](phase5d_statistics.csv), [18 plan rows](phase5d_plan_summary.csv), [operations raw JSON](phase5d_operations.json), [1k](phase5d_scale_1000.json)/[10k](phase5d_scale_10000.json)/[100k](phase5d_scale_100000.json) raw scalability runs, [verification](phase5d_verification.json) |
| 5E consolidation | Existing figures reused | [82-row normalized statistics](phase5e_latency_statistics.csv), [2,460-observation cross-check and source hashes](phase5e_evidence_verification.json) |

The three detailed methods/results reports are
[4B](../database/documentation/PERFORMANCE_EVALUATION.md),
[4C](../database/documentation/APPLICATION_LATENCY_ANALYSIS.md) and
[5D](../docs/ATLAS_PERFORMANCE_EVALUATION.md). See the
[consolidated interpretation](../docs/FINAL_PERFORMANCE_EVIDENCE.md) before
quoting or comparing timings. Server execution diagnostics are not additional
client samples; backend/HTTP layers are paired observations.

## Configuration, schemas and analytical definitions

- [Machine-readable Phase 4A baseline](../database/documentation/system_configuration.json),
  [human-readable configuration](../database/documentation/SYSTEM_CONFIGURATION.md),
  [report-ready tables](../database/documentation/CONFIGURATION_SUMMARY_TABLES.md),
  [verification](phase4a-configuration-verification.json).
- [Atlas Phase 5D configuration](phase5d_config.json) and
  [Atlas deployment/performance notes](../docs/ATLAS_PERFORMANCE_EVALUATION.md).
- [SQLAlchemy model](../app/models.py),
  [six migration scripts](../database/migrations/),
  [generated SQL DDL](../database/sql/schema.generated.sql),
  [relational dictionary](../docs/RELATIONAL_DATA_DICTIONARY.md),
  [observed indexes](../docs/RELATIONAL_INDEXES.md).
- [MongoDB initializer/validators/indexes](../app/nosql.py),
  [document dictionary](../docs/MONGODB_DOCUMENT_DICTIONARY.md),
  validator exports for [reviews](../database/nosql/reviews.schema.json),
  [profiles](../database/nosql/profiles.schema.json) and
  [external examples](../database/nosql/external_examples.schema.json).
- [Advanced SQL catalogue](../docs/ADVANCED_QUERIES.md),
  [SQL statement export](../database/sql/queries.sql),
  [MongoDB pipeline export](../database/nosql/aggregation-pipelines.json),
  [feedback theme rules/results](../docs/FEEDBACK_INSIGHTS.md).

## Datasets, sentiment and operational preservation

- [Dataset provenance and licences](../data/README.md),
  [official source comparisons](dataset_sources.json),
  [import, NEA mappings and preservation](dataset_integration.json),
  [Phase 1 report](DATASET_INTEGRATION.md). Cite the
  [NEA data.gov.sg dataset](https://data.gov.sg/datasets/d_68a42f09f350881996d83f9cd73ab02f/view)
  under the [Singapore Open Data Licence](https://data.gov.sg/open-data-licence)
  and [Kotzias's UCI Sentiment Labelled Sentences](https://archive.ics.uci.edu/dataset/331/sentiment+labelled+sentences)
  ([DOI](https://doi.org/10.24432/C57604),
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
- [Yelp evaluation JSON](yelp_evaluation.json),
  [confusion matrix and metric definitions](DATASET_INTEGRATION.md),
  [live dashboard aggregate cross-check](../database/documentation/feedback-insights-results.json),
  [Phase 2A tests](FEEDBACK_INSIGHTS_VERIFICATION.md).
- [Phase 3 before/after schema audits](../docs/SCHEMA_SYNCHRONISATION.md),
  [backup manifest without archives](../database/documentation/phase3-backup-manifest.json),
  [14-table/three-collection preservation](../database/documentation/phase3-preservation.json).
- [Atlas pre-migration statistics](phase5b_before.json),
  [migration](phase5b_migration.json),
  [idempotency](phase5b_idempotency.json),
  [validator/index/fingerprint comparison](phase5b_final_verify.json),
  [Phase 5B report](PHASE5B_MIGRATION.md).
- [Phase 5C local/Atlas final comparison](phase5c_final_mongo.json),
  [roles, ownership and CRUD API checks](phase5c_api.json),
  [failure/fallback checks](PHASE5C_VERIFICATION.md).
- [Phase 5D preservation](phase5d_final_local.json),
  [local/Atlas comparison](phase5d_final_mongo.json),
  [post-crash local preservation](phase5d_postcrash_local.json) and
  [post-crash Atlas comparison](phase5d_postcrash_mongo.json).

## Test and phase reports

The phase completion/verification reports are
[1](DATASET_INTEGRATION.md),
[2](DATABASE_DESIGN_VERIFICATION.md),
[2A](FEEDBACK_INSIGHTS_VERIFICATION.md),
[3](SCHEMA_SYNCHRONISATION.md),
[4A](PHASE4A_CONFIGURATION_AUDIT.md),
[4B](PHASE4B_COMPLETION.md),
[4C](PHASE4C_COMPLETION.md),
[5A](PHASE5A_VERIFICATION.md),
[5B](PHASE5B_MIGRATION.md),
[5C](PHASE5C_VERIFICATION.md),
[5D](PHASE5D_COMPLETION.md) and
[5E](PHASE5E_COMPLETION.md). Exact test outputs include
[Phase 3 backend](phase3-backend-tests.txt),
[Feedback Insights backend](feedback-insights-backend-tests.txt),
[Feedback Insights UI](feedback-insights-ui-tests.txt) and
[Phase 5C backend](phase5c_pytest.txt). Read each report's skipped-test and
environment limitations; a passed suite is not a production deployment test.

Later preparation and intentional dataset changes:
[7A production security](PHASE7A_COMPLETION.md),
[7B backup rehearsal](PHASE7B_COMPLETION.md),
[7B.1 authentication](PHASE7B1_COMPLETION.md),
[customer names](CUSTOMER_NAME_RECONCILIATION.md),
[customer emails](CUSTOMER_EMAIL_RECONCILIATION.md),
[email preservation summary](customer_emails_preservation.json),
[field-level email verification](customer_emails_verification.json),
[ARM64 compatibility](PHASE7C_COMPATIBILITY_AUDIT.md),
[ARM64 metadata](phase7c_arm64_compatibility.json),
[ARM64 verification](phase7c_verification.json),
[AWS deployment status](PHASE7D_DEPLOYMENT_STATUS.md),
[AWS deployment completion and verification](PHASE7D_COMPLETION.md),
[AWS reproduction and recovery runbook](../docs/PHASE7D_AWS_DEPLOYMENT.md).

Secure public release: [Phase 7E completion](PHASE7E_COMPLETION.md),
[certificate and operations runbook](../docs/PHASE7E_SECURE_PUBLIC_RELEASE.md),
[public HTTPS/API checks](phase7e_public_api.json),
[real-browser checks](phase7e_browser_checks.json),
[isolated SQL write checks](phase7e_sql_fixture.json),
[preservation](phase7e_preservation.json),
[restart preservation](phase7e_restart_verification.json),
[sanitized release evidence](phase7e_release_evidence.json).

**Package boundary:** Do not include the actual `backups/` archives,
`secrets/`, `.env`, Docker volumes, credentials, passwords, JWT material,
complete connection strings, private account details or unredacted Compass
connection screens. The `compose.yaml` development file contains local-only
credentials and should not be placed in a public evidence bundle without
separate secret remediation. This index links to implementation for review;
it does not declare the entire working tree safe to publish.
