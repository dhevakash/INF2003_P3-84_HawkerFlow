# HawkerFlow

The [final Phase 8 integration](evidence/PHASE8_INTEGRATION_COMPLETION.md) combines
HF8B-06 with the domain/Cloudflare configuration. The approved application is now
deployed: see the [Phase 8F final production release](evidence/PHASE8F_FINAL_PRODUCTION_RELEASE.md).

INF2003 Team 84. A local food-business application using **MariaDB** for accounts,
orders, recipes, ingredient balances and points, and **MongoDB** for purchase
reviews, replies, preferences and text-sentiment results.

For the final database engineering evidence, see the
[master evaluation](docs/MASTER_TECHNICAL_EVALUATION.md),
[performance synthesis](docs/FINAL_PERFORMANCE_EVIDENCE.md),
[academic audit](docs/ACADEMIC_REQUIREMENTS_AUDIT.md) and
[curated evidence index](evidence/EVIDENCE_INDEX.md). Local MongoDB remains
the local development default; the production deployment uses Atlas.

The shared team demonstration is **https://hawkerflow.app/** through Cloudflare, with **https://3.27.224.75/** retained as a direct fallback. AWS EC2 ARM64 hosts Nginx, FastAPI and MariaDB; MongoDB is on Atlas. The owner implemented Phase 8D infrastructure; Phase 8F deployed the integrated application while preserving it. Obtain designated access privately from the project owner. Local Compose uses separate databases and volumes. See the [domain configuration](docs/PHASE8D_DOMAIN_CONFIGURATION.md), [Phase 8F release](evidence/PHASE8F_FINAL_PRODUCTION_RELEASE.md), [operations runbook](docs/PHASE7E_SECURE_PUBLIC_RELEASE.md) and [project factsheet](docs/FINAL_PROJECT_FACTSHEET.md).
The [Phase 7B backup and restoration rehearsal](docs/PHASE7B_BACKUP_RESTORATION.md) records the verified archives, isolated restores and remaining production cutover checks.

## Run it

Install Docker Desktop, open this folder in VS Code, then open its terminal.
For a **fresh installation**:

```powershell
docker compose up -d --build
docker compose exec app python -m app.cli init-db
docker compose exec app python -m app.cli init-admin
docker compose exec app python -m app.cli seed
docker compose exec app python -m app.cli seed-forecast-demo
docker compose exec app python -m app.cli analyse-reviews
docker compose exec app python -m app.cli import-uci --file data/raw/uci_yelp_labelled.txt
docker compose exec app python scripts/evaluate_sentiment.py --dataset yelp
```

`init-admin` asks for an email and a hidden password of 12-128 characters. It
preserves an existing Admin account. Open **http://localhost:8080**.
Browser sign-in survives refresh and new tabs for up to two hours through an
HTTP-only session cookie. Logout revokes the account's current sessions.
Check **http://localhost:8080/api/health** for two connected databases.
**http://localhost:8080/docs** is the interactive API explorer.

| Account | Email | Password |
|---|---|---|
| Admin | Your setup email | Your setup password |
| Staff | manager@hawkerflow.local | DemoPass123! |
| Staff | cashier@hawkerflow.local | DemoPass123! |
| Customer (Alicia Tan) | alicia.tan@hawkerflow.local | DemoPass123! |

These are fictional, local-only demonstration accounts. Production must use unique
credentials. All 50 freshly seeded customer emails follow their fictional names
(for example, `priya.menon@hawkerflow.local`). Git contains code and seed definitions;
it does not synchronise independently stored database records or loyalty balances.
The setup above is for an empty installation; follow the upgrade path below if
you already have accounts/orders.

## Teammates: obtain and update the application

In an existing clone, preserve your working changes first. These commands stop
if the branch cannot be fast-forwarded; resolve local work with your team instead
of using a reset or force-pull:

```powershell
git switch main
git pull --ff-only origin main
docker compose build app
```

For a new clone, use `git clone https://github.com/dhevakash/INF2003_P3-84_HawkerFlow.git`,
enter that folder, and follow **Run it** above with Docker Desktop running.

For an existing database, keep its volumes, stop application writes and back up
before migrations or dataset enhancement:

```powershell
docker compose up -d mariadb mongo
docker compose stop app
python scripts/phase7b_backup.py
```

Use `py` instead of `python` if that is your Windows Python launcher. The backup
script uses the existing local services and stores restricted, ignored archives;
it does not reset records. On a non-default database name/credential setup, review
the backup target first. Older installations need outstanding migrations in order:
[account rollout](docs/ACCOUNT_ACTIVATION_AND_ROLLOUT.md),
[stock setup](docs/STOCK_MANAGEMENT.md) and
[schema synchronisation/006](docs/SCHEMA_SYNCHRONISATION.md). `init-db` creates
missing tables but does not alter existing columns. If the schema differs, complete
the applicable upgrade before starting the current app; do not run the seed process
as a migration. See the [full safe update procedure](docs/TEAM_SETUP.md).

Once the schema is current, initialise the current MongoDB validators/indexes and
preview the guarded customer enhancements:

```powershell
docker compose run --rm --no-deps app python -c "from app.nosql import initialize_mongo; initialize_mongo()"
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_names
```

If the preview identifies the recognised generic fictional customers you intend
to update, apply their names, then preview their linked login emails:

```powershell
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_names --apply
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_emails
```

Review that email preview before applying it. The email script rejects conflicts
or customised seed identities and updates each linked customer/user together:

```powershell
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_emails --apply
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_emails
docker compose run --rm --no-deps app python -m app.cli import-uci --file data/raw/uci_yelp_labelled.txt
docker compose run --rm --no-deps app python scripts/evaluate_sentiment.py --dataset yelp
docker compose up -d --no-deps app
```

Rerunning the guarded name/email enhancements adds no further changes. Customer
IDs, password hashes, points, orders and ledgers are preserved; changed login emails
revoke those customers' old sessions. Customised teammate datasets may not match
the eligible seed: stop and inspect skipped/conflicting rows instead of replacing
their records. Balances need not equal another teammate's independent database.
Yelp import retains the 1,000 source rows under unique source-row identities; VADER
predictions stay separate from ground truth. Source text includes four repeated
text/label rows, so 1,000 source rows means 996 distinct exact texts.

For an already-current installation that only needs to run, use
`docker compose up -d --build` and open **http://localhost:8080**.

`compose.override.yaml` is local machine configuration. Teammates may have
different MongoDB host-port mappings or database selections. Containers connect using their service
names and internal ports. If a port is occupied, change its **host-side** mapping
locally. Rebuilding the app does not automatically update teammates' databases.

## Where the functions are

| Website area | What to do |
|---|---|
| Menu | Browse dishes; Staff/Admin maintain availability and prices |
| Orders | Staff/Admin build a multi-item cash sale; all roles open permitted receipts |
| Stock | Record ingredient deliveries, see balances and set reorder warnings |
| Stock movements | Trace deliveries, sales and Admin corrections |
| Stock forecast | Choose branch, lookback and coverage days; inspect interactive stock estimates |
| Recipes | Staff read recipes; **Admin edits recipes** |
| Customers | Staff/Admin maintain operational customer records |
| Points history | View earning/redemption records; Admin makes audited corrections |
| My feedback / Customer feedback | Customers manage their own reviews; Staff reply; Admin moderates |
| Others' feedback | Everyone reads anonymous shared reviews |
| Sales insights | Filter dates/branch, sort bars and click a branch to inspect its orders |
| Feedback insights | Toggle branch lines, select rating points, inspect sentiment and open matching reviews |
| Preferences | Customers edit their own; Admin manages profiles |
| Accounts | Admin creates, edits, disables and manages permitted accounts |

The **Navigation** button slides the sidebar open/closed. On smaller screens it
opens as an overlay; choose a page, press Escape, tap outside or use its close
button. Wide tables scroll independently. Sign-in confirmation clears after four
seconds; errors and saved-record confirmations remain visible.

Orders, reviews, stock movements and points history have Previous/Next pages,
branch/date filters and selectable page sizes. Date filters use Singapore calendar
days. Review-month labels retain the MongoDB report's UTC month boundaries.
Account-wide points corrections appear only under All branches.

## Sample data and analytics

The supplied real-world datasets are verified: 107 NEA reference records and
1,000 UCI Yelp labelled sentences. Yelp is imported into the separate MongoDB
`external_examples` collection, with VADER predictions distinct from ground truth.
See [dataset sources and reproduction](data/README.md) and
[measured evaluation results](evidence/DATASET_INTEGRATION.md).

The base seed contains five named branches, 50 fictional customers, 20 dishes,
15 ingredients and 200 historical orders. It is repeatable. To replace recognised
legacy numbered placeholders without changing existing IDs/logins/history:

```powershell
docker compose exec app python -m app.cli refresh-demo-data
```

`fill-review-months` gives each branch at least three labelled reviews per month
in the existing seed-purchase period. Fresh seeding includes it automatically.
It uses valid unreviewed purchases; it does not invent purchase links.

`seed-forecast-demo` adds a labelled lemongrass chicken rice dish, three sample
ingredients, opening deliveries and 28 completed days of purchases across the
five branches. Original ingredient balances and historical sales are preserved.
New stock movements and points follow the same services as normal operations.
The sample ingredients initially have about 2-6 days remaining at their recorded
average usage. Repeating the command resumes its original fixed as-of date and
adds no duplicate sales. It also adds linked, labelled recent sample reviews.

Forecasting is a historical-average estimate, not a trained prediction model.
Read the disclosed formula and assumptions in Stock forecast. Sentiment uses
VADER 3.3.2 offline on English review text; ratings are not classifier input.
Scores range from -1 to +1 and are **not confidence percentages**. Positive,
neutral and negative shares exclude unanalysed reviews, whose count is separate.
Sarcasm, mixed feedback and Singlish can be misclassified. See
[the current verification record](evidence/CURRENT_VERIFICATION.md).

## Test and present

- [Current implementation and limitations](docs/STATUS.md)
- [Role permissions](docs/ROLE_PERMISSIONS.md)
- [Testing and benchmark commands](docs/TESTING.md)
- [Short connected presentation walkthrough](docs/DEMO_WALKTHROUGH.md)
- [Assessment mapping](docs/RUBRIC_MAP.md)
- [Historical development evidence](evidence/HISTORY.md)

Local tests:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pytest -m "not integration" -q
npm ci --prefix tests/ui
npm test --prefix tests/ui
```

The running application needs **no npm build or external CDN**. Node/npm is for
interface tests. Three.js and fonts are served locally with their licence files.

An optional SQL-only preview is available through `init-db --sql-only` and
`seed --sql-only` with `DATABASE_URL=sqlite:///./preview.sqlite`. It cannot demonstrate
MongoDB or MariaDB locking. Docker is the assessed two-database environment.

## Project layout

The [database design pack](docs/DATABASE_DESIGN.md) includes the complete 14-table
ERD, relational/document dictionaries, current query catalogue, consistency rationale
and [editable SVG/PNG diagrams](docs/diagrams/README.md). It separately records
the Phase 3 before/after schema audit; documentation generation does not apply migrations.

`app/` holds the API, database models, business services and frontend.
`database/` holds migrations, the ER diagram, SQL and MongoDB schema examples.
`data/` holds source attribution and the small labelled sentiment check set.
`tests/` holds automated checks. `scripts/` holds reproducible evaluations.
`docs/` holds current guides. `evidence/` holds current results and consolidated
historical notes. Generated JSON reports are ignored by Git and can be regenerated.
