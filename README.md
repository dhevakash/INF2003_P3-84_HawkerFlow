# HawkerFlow

INF2003 Team 84. A local food-business application using **MariaDB** for accounts,
orders, recipes, ingredient balances and points, and **MongoDB** for purchase
reviews, replies, preferences and text-sentiment results.

For the final database engineering evidence, see the
[master evaluation](docs/MASTER_TECHNICAL_EVALUATION.md),
[performance synthesis](docs/FINAL_PERFORMANCE_EVIDENCE.md),
[academic audit](docs/ACADEMIC_REQUIREMENTS_AUDIT.md) and
[curated evidence index](evidence/EVIDENCE_INDEX.md). Local MongoDB remains
the default; Atlas is a verified, explicit alternative, not a public deployment.

Production preparation is documented in the [Phase 7A security and Ubuntu VPS guide](docs/PRODUCTION_DEPLOYMENT_READINESS.md). It is a separate configuration; no public deployment has been performed.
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

These are fictional demonstration accounts. Use the same existing login details
after rebuilding; Git does not contain your live database records.

For this already-initialised installation, update code with:

```powershell
docker compose up -d --build
docker compose exec app python -c "from app.nosql import initialize_mongo; initialize_mongo()"
docker compose exec app python -m app.cli seed-forecast-demo
docker compose exec app python -m app.cli analyse-reviews
```

Older installations need their outstanding SQL migrations first. Follow
[the coordinated upgrade guide](docs/ACCOUNT_ACTIVATION_AND_ROLLOUT.md) and
[stock setup](docs/STOCK_MANAGEMENT.md), not a database reset. `init-db` creates
missing tables but does not alter existing SQL columns. Keep Docker volumes.

`compose.override.yaml` is local machine configuration. Your machine uses a
MongoDB host-port override and the database containing your corrected records;
teammates do not need the same host port. Containers connect using their service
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
