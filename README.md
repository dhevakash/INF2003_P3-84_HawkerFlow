# HawkerFlow

**INF2003 Database Systems | Singapore Institute of Technology (SIT) | Group P3-84**

HawkerFlow is a database-focused application for a fictional multi-branch hawker
business. It connects cash sales, ingredient stock, loyalty points and purchase-linked
feedback, addressing fragmented records and the difficulty of tracing operational
changes across branches.

**Live application: [hawkerflow.app](https://hawkerflow.app/)**

Direct HTTPS fallback: [3.27.224.75](https://3.27.224.75/).

### Lecturer demonstration accounts

Use the following accounts at the live application for lecturer and team testing.
These publicly shared demo accounts access the live application, including Staff
and Admin actions that can change records. Please preserve existing demonstration
data.

| Role | Sign-in email | Password |
|---|---|---|
| Customer | alicia.tan@hawkerflow.local | `L134_Hgu0qeNnumqVwSskCoJuTiBgDPj` |
| Staff | manager@hawkerflow.local | `LGz7aPYVv917BxvCEG3DjdsvEkvnAdLF` |
| Admin | admin@hawkerflow.local | `MbeOgyKQ4VDLnOlufCG0VBTKV8U7SYaf` |

The deployed application commit is
`3f914e21e79dab8333672c883da3f5ac4afd08fd`. [Phase 8F release evidence](evidence/PHASE8F_FINAL_PRODUCTION_RELEASE.md)
records the completed deployment, encrypted-backup verification and data preservation.
Later documentation/test-only commits do not imply another application deployment.

## Architecture and technology

![HawkerFlow system architecture](docs/diagrams/system-architecture.png)

[Vector diagram](docs/diagrams/system-architecture.svg) | [Editable source](docs/diagrams/system-architecture.dot) | [Architecture notes](docs/ARCHITECTURE.md)

| Layer | Implementation |
|---|---|
| Frontend | HTML, CSS and vanilla JavaScript; locally served Three.js and fonts; no frontend build required |
| Backend | Python / FastAPI, SQLAlchemy, PyMySQL and PyMongo |
| Relational database | MariaDB / InnoDB, self-managed on AWS EC2 in Sydney |
| Document database | MongoDB Atlas in Singapore |
| Runtime | Docker Compose on an ARM64 Ubuntu EC2 instance |
| Reverse proxy | Host Nginx; FastAPI exposed only on loopback, MariaDB has no public port |
| Public edge | Cloudflare DNS and reverse proxy, with Full (strict) HTTPS to the origin |
| Certificates | Cloudflare-managed edge TLS; separate Let's Encrypt domain and IP certificates at Nginx, with scheduled Certbot renewal |

Local development uses **local MariaDB and MongoDB containers**. Production uses
EC2 MariaDB and Atlas. The historical benchmarks used separate local/Atlas test
fixtures; their timings are not measurements of the current Cloudflare-hosted website.
Git distributes source and generators, not records in independent Docker volumes.
There is no automatic database synchronisation between installations.

## Features by role

| Role | Main workflows |
|---|---|
| Customer | Browse the menu; view own purchases, receipts and loyalty history; manage own purchase-verified reviews and preferences; read anonymous shared feedback |
| Staff | Process multi-item cash sales and points redemption; maintain menu availability and customer contact records; receive stock, inspect movements/recipes and forecasts; reply to reviews; inspect sales, operational feedback and external Yelp analytics |
| Admin | Staff workflows plus account/role administration, recipe editing, audited stock/points corrections, review/reply moderation and customer preference administration |

Permissions and purchase ownership are enforced by the API. Browser sessions use
HttpOnly cookies, Secure under production HTTPS, SameSite=Strict and server-side
session-version validation; valid sessions survive refresh, and logout revokes the
account's sessions. See the [role matrix](docs/ROLE_PERMISSIONS.md).

## Database engineering

**MariaDB:** 14 tables, two views and 25 foreign-key relationships cover accounts,
branches, customers, dishes, recipes, ingredients, stock, sales and loyalty ledgers.
Checkout uses one SQL transaction, row locking, foreign-key/CHECK/UNIQUE constraints
and a unique request key plus payload digest to prevent duplicate sales on retries.
Order lines retain historical prices. Stock and loyalty corrections preserve audit
history. Advanced SQL includes joins, views, CTEs, window rankings and nested queries.
Stock forecasting estimates coverage from historical ingredient usage; it is not a
trained prediction model. [Design and ERD](docs/DATABASE_DESIGN.md) |
[SQL dictionary](docs/RELATIONAL_DATA_DICTIONARY.md) | [Advanced queries](docs/ADVANCED_QUERIES.md)

**MongoDB:** `reviews`, `profiles` and `external_examples` use BSON-aware validators
and indexes. Reviews embed business replies; preferences allow optional arrays.
Aggregation pipelines provide sentiment distributions, complaint tags, monthly
ratings, branch comparisons, Yelp confusion counts and shared keyword-based themes.
Ground-truth Yelp labels remain separate from VADER predictions. Food quality,
waiting time, service, cleanliness, portions and value use documented keyword rules.
[Document dictionary](docs/MONGODB_DOCUMENT_DICTIONARY.md) | [Feedback analytics](docs/FEEDBACK_INSIGHTS.md)

SQL customer/order/branch identifiers in documents are validated by the application.
There are **no cross-database foreign keys or distributed transactions**: a failed
review write cannot roll back an already committed sale.

## Data provenance and sentiment evaluation

| Dataset | Scope and actual use |
|---|---|
| Historical NEA reference data | 107 genuine hawker-centre records; five addresses anchor fictional branches. The source describes January-September 2016, not a current census. Singapore Open Data Licence 1.0. |
| UCI Yelp labelled sentences | All 1,000 source rows, balanced 500 positive/500 negative, in `external_examples`. There are 996 distinct texts; four repeated source rows are retained. CC BY 4.0. |
| Synthetic operational data | Fictional customers, staff, transactions, stock and purchase reviews. The base seed defines five branches, 50 named customers, 20 dishes, 15 ingredients and 200 historical orders. These are not real trading statistics. |

VADER 3.3.2 achieved **64.6% accuracy** on the 1,000 Yelp sentences, with a **24.5%
neutral prediction rate** and **72.23% two-class macro F1**. Neutral predictions count as errors
against binary ground truth. Evaluation does not train or tune VADER; stars are not
classifier input and compound polarity is not confidence. This selected English
corpus does not establish accuracy on Singlish, sarcasm or actual hawker feedback.

[Sources, citations and licences](data/README.md) | [Evaluation and confusion matrix](evidence/DATASET_INTEGRATION.md) | [Machine-readable results](evidence/yelp_evaluation.json)

## Verified performance evidence

The consolidated evidence contains **2,460 timing observations across 82 statistical
configuration/layer rows**, using five warm-ups and 30 measured repetitions per
configuration. Backend and HTTP timings can describe the same request: this is
**not 2,460 independent requests**. P95 uses nearest rank; standard deviation is
sample SD. Raw JSON/CSV, execution plans and charts are retained.

Selected historical **client-observed database medians**, in milliseconds:

| Experiment | Baseline | Indexed |
|---|---:|---:|
| Phase 4B: MariaDB review-tag aggregation, 100,000 reviews | 184.468 | 168.190 |
| Phase 4B: MongoDB review-tag aggregation, 100,000 reviews | 157.905 | 155.401 |

At that size, indexing reduced medians by 8.8% and 1.6%, respectively; smaller
workloads sometimes became slower. Phase 5D's 1,000-document baseline medians were
3.995 ms on local MongoDB and 18.863 ms on Atlas. These are workload-specific results,
not evidence that either database is universally faster or that all Atlas overhead
is network latency.

Experiments used isolated synthetic fixtures and a Windows laptop client; the
Phase 4A baseline records an i7-1165G7 and 15.79 GiB RAM, MariaDB 11.4.13 and local
MongoDB 8.0.34. Production's Phase 8F readings were MariaDB 11.4.14 and Atlas 8.0.39.
Driver/client latency, backend processing, HTTP response latency and server execution
statistics are distinct. No production capacity/load claim is made.

[Full methodology and results](docs/FINAL_PERFORMANCE_EVIDENCE.md) | [82-row statistics](evidence/phase5e_latency_statistics.csv) | [Configuration baseline](database/documentation/SYSTEM_CONFIGURATION.md) | [Charts and raw evidence index](evidence/EVIDENCE_INDEX.md)

## Local installation

Prerequisites: Git and Docker with Compose (Docker Desktop on Windows/macOS).
Python 3.12 and Node.js 22 support the host-side test commands below; Python also
runs the optional backup helper. The application runs inside Docker. Use this
setup locally, not on production.

### Fresh installation

```sh
git clone https://github.com/dhevakash/INF2003_P3-84_HawkerFlow.git
cd INF2003_P3-84_HawkerFlow
docker compose up -d --build
docker compose exec app python -m app.cli init-db
docker compose exec app python -m app.cli init-admin
docker compose exec app python -m app.cli seed
docker compose exec app python -m app.cli analyse-reviews
docker compose exec app python -m app.cli import-uci --file data/raw/uci_yelp_labelled.txt
docker compose exec app python scripts/evaluate_sentiment.py --dataset yelp
```

`init-admin` interactively requests your own Admin email and hidden password and
preserves an existing Admin. Sign in at **http://localhost:8080** using that account.
Fresh customer seeds have fictional Singaporean names and name-based emails.
Use Admin Accounts for local account management; production credentials are separate.

Local readiness: **http://localhost:8080/api/ready** (200 when both databases connect).
Local API explorer: **http://localhost:8080/docs**. Production diagnostics/docs are
restricted. No npm build or external CDN is needed to run the application.

For an optional, dedicated synthetic forecasting demonstration:

```sh
docker compose exec app python -m app.cli seed-forecast-demo
```

This adds labelled fixtures and transactions; it is not required for normal startup.
Stop a local installation with `docker compose stop`; retain its volumes.

### Teammates: obtain and update the application

Save local work, then use `git pull --ff-only origin main`; stop on divergence.
For an already-current schema, `docker compose up -d --build` is sufficient.
For older installations, back up first and review applicable [migrations](database/migrations/)
and the [safe upgrade guide](docs/TEAM_SETUP.md). `init-db` does not alter existing
columns, and seeding is not a migration. Never delete volumes or reseed to match a teammate.

```sh
docker compose up -d mariadb mongo
docker compose stop app
python scripts/phase7b_backup.py
```

The backup helper expects the standard local databases; review custom targets first.
After required SQL migrations, initialise MongoDB metadata and preview name changes:

```sh
docker compose run --rm --no-deps app python -c "from app.nosql import initialize_mongo; initialize_mongo()"
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_names
```

Only for recognised synthetic customers you intend to enhance, apply names and
preview emails; inspect that preview before running the email apply command:

```sh
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_names --apply
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_emails
```

```sh
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_emails --apply
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_emails
docker compose run --rm --no-deps app python -m app.cli import-uci --file data/raw/uci_yelp_labelled.txt
docker compose run --rm --no-deps app python scripts/evaluate_sentiment.py --dataset yelp
docker compose up -d --no-deps app
```

These guarded enhancements preserve IDs, passwords, balances, orders and ledgers;
email changes revoke the affected customers' old sessions. Repeated reconciliation
adds no changes. Stop on customised identities or conflicts. Yelp import preserves
source-row identities and predictions remain separate from labels. Do not run the
entire seed process against an existing operational dataset.

## Testing and verification status

With Python 3.12, create a virtual environment using `python -m venv .venv`.
Activate it with `.\.venv\Scripts\Activate.ps1` in PowerShell or
`source .venv/bin/activate` in a Linux/macOS shell, then run:

```sh
python -m pip install -r requirements-lock.txt
python -m pytest -m "not integration" -q
npm ci --prefix tests/ui
npm test --prefix tests/ui
node --test tests/ui/private-health.test.mjs
```

On Windows PowerShell, use `npm.cmd` if script execution policy blocks `npm.ps1`.
Opt-in database/HTTP tests require isolated fixtures: follow [testing instructions](docs/TESTING.md).
Do not point destructive fixtures or benchmarks at production.

| Evidence | Verified status |
|---|---|
| [GitHub Actions run 46273022732](https://github.com/dhevakash/INF2003_P3-84_HawkerFlow/actions/runs/46273022732), commit `228eb943...`, checked 29 November 2026 | Completed successfully: Python tests, dependency installation and npm UI tests |
| [CI fixture correction](evidence/CI_UI_CAPABILITY_FIX.md) | 105/105 local UI tests passed; CPU capability is explicitly controlled in the fixture |
| [Phase 8C isolated regression](evidence/PHASE8C_REGRESSION_RESULTS.md) | Dated real-engine, HTTP and browser evidence; opt-in suites and overlapping invocations are distinguished |
| [Phase 8F production release](evidence/PHASE8F_FINAL_PRODUCTION_RELEASE.md) | 89 successful API/asset checks and 10 successful Chrome checks; records preserved, apart from expected logout session-version increments |

CI status above belongs to the named tested commit, not every future revision.
This README-only update does not rerun deployment, seed data or heavy benchmarks.

## Technical documentation

| Resource | Links |
|---|---|
| Technical evaluation and academic mapping | [Master report](docs/MASTER_TECHNICAL_EVALUATION.md), [requirements audit](docs/ACADEMIC_REQUIREMENTS_AUDIT.md) |
| Database design | [Complete 14-table ERD](docs/diagrams/relational-erd.png), [all eight diagrams](docs/diagrams/README.md), [SQL dictionary](docs/RELATIONAL_DATA_DICTIONARY.md), [indexes](docs/RELATIONAL_INDEXES.md), [MongoDB dictionary](docs/MONGODB_DOCUMENT_DICTIONARY.md) |
| Queries and inspection | [Advanced SQL/MongoDB queries](docs/ADVANCED_QUERIES.md), [aggregation pipelines](database/nosql/aggregation-pipelines.json), [Compass guide](docs/MONGODB_COMPASS_GUIDE.md) |
| Evidence and datasets | [Evidence index](evidence/EVIDENCE_INDEX.md), [performance synthesis](docs/FINAL_PERFORMANCE_EVIDENCE.md), [dataset provenance](data/README.md) |
| Deployment and operations | [Domain/Cloudflare configuration](docs/PHASE8D_DOMAIN_CONFIGURATION.md), [operations runbook](docs/PHASE7E_SECURE_PUBLIC_RELEASE.md), [final release and rollback](evidence/PHASE8F_FINAL_PRODUCTION_RELEASE.md), [backup rehearsal](docs/PHASE7B_BACKUP_RESTORATION.md) |
| Project use | [Current status](docs/STATUS.md), [team setup](docs/TEAM_SETUP.md), [presentation walkthrough](docs/DEMO_WALKTHROUGH.md) |

## Limitations and future work

- Cash-sale recording only: no payment gateway, refunds or editing/deleting completed orders.
- Forecasts assume historical average usage; seasonality, spoilage and supplier lead times are excluded. VADER and keyword themes can misclassify or miss context.
- SQL and MongoDB lack atomic cross-store commits; offset pagination can shift during concurrent writes. Cross-store reconciliation and cursor pagination are possible future improvements.
- The single-server academic deployment has no demonstrated high availability or production load guarantee. Automated recovery drills, monitoring and backup scheduling remain operational improvements.
- Direct IP access bypasses Cloudflare; visitor-IP restoration and future unattended renewals remain unverified. Maintain trusted IP ranges, certificate renewal and domain registration; AWS hosting costs continue.

## Contributors

Akash, Saketh, Rui Feng, Ryan and Felix.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `228eb943` | `f1e0f12b883cd7777c4df3dffcbb7851aff7682d` |
| `3f914e21e79dab8333672c883da3f5ac4afd08fd` | `5c07ff05cb64971ee54f2f19d95e1882c1448153` |
