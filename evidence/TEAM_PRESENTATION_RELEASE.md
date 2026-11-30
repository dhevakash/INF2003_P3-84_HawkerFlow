# Team presentation source and evidence release

Prepared 29 November 2026 (Asia/Singapore) for `https://github.com/dhevakash/INF2003_P3-84_HawkerFlow`, shared branch `main`. The previously approved application/database work was consolidated in `23f34c3`; this release adds the remaining deployment preparation, reviewed evidence files and teammate setup instructions. The release commit is available with `git log -1 --oneline` after pulling. No application feature or database record was changed for this release.

## Coverage and presentation entry points

| Topic | Implementation / documentation / evidence |
| --- | --- |
| Application and authentication | `app/`, `tests/`, `docs/PHASE7B1_PREDEPLOYMENT.md`, `evidence/PHASE7B1_COMPLETION.md` |
| Real-world datasets and sentiment | `data/raw/`, `data/README.md`, `app/services/external_sentiment.py`, `evidence/DATASET_INTEGRATION.md`, `evidence/yelp_evaluation.json` |
| SQL/MongoDB and advanced queries | `app/models.py`, `app/nosql.py`, `database/migrations/`, `docs/ADVANCED_QUERIES.md`, `database/sql/queries.sql`, `database/nosql/aggregation-pipelines.json` |
| Feedback/theme analytics | `app/services/feedback_insights.py`, `docs/FEEDBACK_INSIGHTS.md`, `database/documentation/feedback-insights-results.json` |
| Eight diagrams and dictionaries | `docs/diagrams/README.md`, `database/er_diagram.mmd`, `docs/RELATIONAL_DATA_DICTIONARY.md`, `docs/RELATIONAL_INDEXES.md`, `docs/MONGODB_DOCUMENT_DICTIONARY.md` |
| Benchmarks and charts | Phase 4B/4C/5D raw JSON/CSV, chart PNG/SVG and plan/statistics CSVs under `evidence/`; `docs/FINAL_PERFORMANCE_EVIDENCE.md` |
| Atlas and backup/restoration | `compose.atlas.yaml`, `docs/ATLAS_*.md`, `docs/PHASE7B_BACKUP_RESTORATION.md`, `scripts/phase7b_*.py`; reviewed migration/API/fingerprint summaries under `evidence/` |
| Production preparation | `Dockerfile.production`, `compose.production.yaml`, `deployment/`, `docs/PRODUCTION_DEPLOYMENT_READINESS.md`, `docs/PHASE7C_ARM64_DEPLOYMENT.md` |
| Customer reconciliation | Guarded `scripts/reconcile_demo_customer_names.py` / `reconcile_demo_customer_emails.py`, corresponding tests and `evidence/CUSTOMER_*_RECONCILIATION.md`, redacted email preservation/verification summaries |
| Master, academic audit and index | `docs/MASTER_TECHNICAL_EVALUATION.md`, `docs/ACADEMIC_REQUIREMENTS_AUDIT.md`, `evidence/EVIDENCE_INDEX.md` |
| Teammate instructions | `README.md`, `docs/TEAM_SETUP.md` |

## Verification performed for this release

The offline Phase 5E verifier recomputed statistics from the existing raw measurements and checked equality with the published CSVs: **2,460 measurement-layer observations, 82 statistical rows, passed**. No benchmark was rerun. The eight diagrams each have editable DOT, SVG and PNG; the eight performance chart pairs are present. All curated links resolve against the Git index, including the previously ignored Phase 5D raw measurements and migration/integration summaries. An isolated export of that index independently passed both Phase 5E evidence/documentation verifiers.

The source-file audit independently counted 1,000 Yelp rows, 500 labels in each ground-truth class and 996 distinct exact texts, plus 50 fictional customer names and 50 unique name-based seed emails. These are source-file checks, not a new live-database verification. CSV and JSON evidence now use LF Git checkout rules so byte hashes reproduce across Windows/Linux; measurement values were not changed. The frontend authentication persistence regression passed (1 test). Python syntax and staged whitespace checks passed. The prior 448-passed/9-skipped backend suite is historical evidence, not a new test result from this release.

## Security and package boundary

`scripts/audit_presentation_package.py` checks all Git-index blobs directly, rather than relying solely on ignore rules. It checks forbidden secret/backup/cache paths, private-key material, literal JWT/AWS-key candidates, non-example connection URIs, private scalar fields in JSON, and exact matches for locally available runtime secret values. Findings are reported by filename/type only. The final result is `evidence/team_release_audit.json`.

AWS SSH keys, Atlas runtime URI/password, local/production environment secrets, database/JWT secret files, database backup archives, operational row exports, private virtual environments/caches and temporary database files are excluded. Metadata, aggregate counts, validators/index definitions, one-way content fingerprints and public-dataset measurements are included. Existing publicly documented development defaults and fixed test examples remain local-demo fixtures; they are not production secrets and must never be used in production. This scoped scan is not a comprehensive vulnerability audit of every dependency or past Git revision.

## Deployment state and collaboration

AWS EC2 is the selected ARM64 target. Phase 7D only verified SSH, the host and Atlas DNS/TCP/TLS; the TLS handshake failed pending an Atlas network-access check. No app, secrets or operational data were transferred to the VPS. Production application/HTTPS deployment is incomplete and **explicitly paused by the user**. An Atlas allowlist change alone does not authorise resuming it.

Before the release, fetching `origin` showed no incoming commits relative to `23f34c3`. Fetch again before commit/push; use an ordinary fast-forward push, stop on a merge conflict, and do not force-push or rewrite teammate history. Teammates should save their local changes and use `git pull --ff-only origin main`. Existing databases need backup/schema review and guarded enhancement commands from the README; fresh clones use the separate empty-installation path. Git does not synchronise database volumes or loyalty balances.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `23f34c3` | `065d716a059f2e6a242b7e29ad5d02309aef3f02` |
