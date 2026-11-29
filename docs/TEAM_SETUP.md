# Teammate setup and presentation preparation

Current shared branch: `main` in `dhevakash/INF2003_P3-84_HawkerFlow`. The shared demonstration is **https://hawkerflow.app/**; direct fallback: **https://3.27.224.75/**. Ask the project owner privately for a designated Customer, Staff or Admin account. Production passwords differ from the public local-demo defaults; never put them in slides, Git, screenshots or group documents. Phase 8A–8D work is integrated into main; the approved application was deployed in [Phase 8F](../evidence/PHASE8F_FINAL_PRODUCTION_RELEASE.md). See [current domain configuration](PHASE8D_DOMAIN_CONFIGURATION.md). Teammates may use the shared website; independent local Docker installations below do not synchronise with production.

## Get and run the code

Start Docker Desktop. In an existing clone, save or commit your own work before updating:

```powershell
git status
git switch main
git pull --ff-only origin main
docker compose up -d --build
```

This last command is sufficient for an already-current database. If your schema is older, follow the upgrade steps below before starting the new app. If `git pull --ff-only` fails, stop and reconcile the branch with the team; do not reset, discard changes, or force-push.

For a new clone:

```powershell
git clone https://github.com/dhevakash/INF2003_P3-84_HawkerFlow.git
cd INF2003_P3-84_HawkerFlow
```

Follow the **fresh installation** commands in the [README](../README.md), which initialise the authoritative schema, prompt for your own Admin credentials, create the synthetic demo/forecast fixtures, import all 1,000 Yelp source rows and evaluate VADER. Open **http://localhost:8080**. `http://localhost:8080/api/ready` must return 200 for both databases to be ready. Existing sign-ins use the account details stored in your volume; rebuilding does not change passwords.

## Preserve and enhance an existing dataset

1. Build the new app image, stop only the application and use `scripts/phase7b_backup.py` to back up the running local MariaDB/MongoDB services. Review/verify the backup target, checksums and recovery instructions in [Phase 7B](PHASE7B_BACKUP_RESTORATION.md). The supplied helper expects the standard local `hawkerflow` SQL database and `hawkerflow_current` MongoDB database. Keep a separate protected copy. Never delete Docker volumes or reseed a customised operational database to obtain new display names.
2. Review the live schema against [the model](../app/models.py) and [six migrations](../database/migrations/). The read-only schema auditor is `scripts/audit_database_documentation.py`. Older installations may require the coordinated account/role upgrade (002 includes the legacy role transition), stock adjustments (003), loyalty adjustments (004), customer birthday (005) and stock planning (006). Follow their target/backup guards; do not run every migration blindly. `init-db` does not alter existing columns. See [account rollout](ACCOUNT_ACTIVATION_AND_ROLLOUT.md), [stock management](STOCK_MANAGEMENT.md), [points corrections](POINTS_CORRECTIONS.md), [schema synchronisation](SCHEMA_SYNCHRONISATION.md) and the migration source.
3. After the SQL schema is current, initialise MongoDB validators/indexes, preview the recognised generic customer names, and apply only the intended fictional-name changes. Then preview/apply the paired customer/user email reconciliation. The exact ordered commands are in the [README upgrade section](../README.md#teammates-obtain-and-update-the-application). A dry run is the default. The email apply rejects customised identities or collisions; investigate rather than forcing it. Missing/custom customer records are not an instruction to reseed.
4. Import Yelp with `python -m app.cli import-uci --file data/raw/uci_yelp_labelled.txt` inside the app image, then run `python scripts/evaluate_sentiment.py --dataset yelp`. The importer rejects unexpected existing source records and uses unique source-row identities; evaluation records predictions separately. It neither creates operational purchases nor changes their balances. Preserve original evidence when regenerating evaluation output for your own installation.
5. Start the app, verify readiness and sign in. Name-based customer emails include `alicia.tan@hawkerflow.local` and `priya.menon@hawkerflow.local`. Password hashes and customer IDs remain unchanged; renamed login identities invalidate old customer sessions. Confirm the customer list, orders, points history, feedback and external Yelp insights. Your balances/history may differ from another teammate's independently used database.

The base synthetic seed creates 50 named fictional customers and 200 historical orders. Optional forecast fixtures create additional labelled synthetic operational records; run them only on a dedicated demonstration dataset you intend to extend. Git distributes these generators, not your existing volumes. Exact copies of a teammate's balances/history require a separately authorised, securely transferred backup and isolated restoration; no operational backup is published here.

The real-world reference inputs are 107 NEA hawker-centre rows and 1,000 UCI Yelp source rows (500 positive/500 negative; four repeated text/label rows in the official source). Yelp rows remain separate from synthetic purchase reviews. See [provenance/licences](../data/README.md).

## Slides: use measured evidence

Start with [the evidence index](../evidence/EVIDENCE_INDEX.md), [master technical report](MASTER_TECHNICAL_EVALUATION.md), [performance synthesis](FINAL_PERFORMANCE_EVIDENCE.md) and [academic audit](ACADEMIC_REQUIREMENTS_AUDIT.md).

- Eight figures, each with editable DOT and PNG/SVG exports: `docs/diagrams/`; the complete 14-table ERD also has Mermaid source at `database/er_diagram.mmd`.
- Eight performance chart pairs: `evidence/phase4b_*.png/svg`, `phase4c_*.png/svg`, `phase5d_*.png/svg`. Use the corresponding statistics/raw CSVs and the saved methodology reports, not new benchmark runs.
- Offline consolidation checks 2,460 measurement-layer observations and 82 statistical rows. Backend and HTTP timings are paired layers of the same requests, not independent requests. P95 is nearest rank; SD is the sample SD.
- Query definitions: `docs/ADVANCED_QUERIES.md`, `database/sql/queries.sql`, `database/nosql/aggregation-pipelines.json`, `docs/FEEDBACK_INSIGHTS.md`.
- Data dictionaries: `docs/RELATIONAL_DATA_DICTIONARY.md`, `docs/RELATIONAL_INDEXES.md`, `docs/MONGODB_DOCUMENT_DICTIONARY.md`.
- VADER evaluation/confusion matrix: `evidence/yelp_evaluation.json`, `evidence/DATASET_INTEGRATION.md`. Results are an English benchmark, not estimates of actual HawkerFlow customer sentiment.
- Deployment: `evidence/PHASE7C_COMPATIBILITY_AUDIT.md`, `evidence/PHASE7D_COMPLETION.md`, `evidence/PHASE7E_COMPLETION.md` and `docs/PHASE7E_SECURE_PUBLIC_RELEASE.md`. Phase 7D records the restricted initial restoration; Phase 7E records the actual public HTTPS release and credential rotation.

To recheck the saved numerical evidence without contacting databases or rerunning benchmarks:

```powershell
python scripts/verify_phase5e_evidence.py
python scripts/verify_phase5e_docs.py
```

No AWS key, Atlas URI, private environment file, database dump, JWT signing material or operational row export is needed to prepare slides or run the standard local demo. The repository's existing local-only demonstration defaults and test placeholders are public examples; never reuse them for production. Production requires separately generated mounted secrets.
