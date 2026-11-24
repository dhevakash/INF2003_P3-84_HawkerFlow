# HawkerFlow starter project

INF2003 Team 84. A runnable starting point for the F&B inventory, loyalty and feedback application in the supplied progress report. Open this folder in VS Code. The final report and its template are not included or edited.

This is a working starter, not a finished assessed submission. See [docs/STATUS.md](docs/STATUS.md) for implemented functionality, remaining work and verification limits. The rubric rewards the team's implementation, justification, testing and presentation; a scaffold alone cannot secure a grade.

## Start here on Windows

Admin/Staff/Customer account rules and upgrade instructions:
[ACCOUNT_ACTIVATION_AND_ROLLOUT.md](docs/ACCOUNT_ACTIVATION_AND_ROLLOUT.md).

These commands are for a fresh database. Existing installations must first
complete the coordinated role upgrade described in
[docs/ACCOUNT_ACTIVATION_AND_ROLLOUT.md](docs/ACCOUNT_ACTIVATION_AND_ROLLOUT.md); rebuilding alone does not migrate
the existing role constraint or accounts.

1. Extract the ZIP, then use **File → Open Folder** in VS Code and select the inner `hawkerflow-starter` folder containing `compose.yaml`.
2. Start Docker Desktop. In **Terminal → New Terminal**, run:

```powershell
docker compose up -d --build
docker compose ps
docker compose exec app python -m app.cli init-db
docker compose exec app python -m app.cli init-admin
docker compose exec app python -m app.cli seed
```

The `init-admin` command asks for your Admin email and a hidden password entered
twice. Use a nonblank password of 12-128 characters. If an Admin already exists,
the command leaves every account and password unchanged. See
[docs/ADMIN_ACCOUNT_SETUP.md](docs/ADMIN_ACCOUNT_SETUP.md).

3. Open http://localhost:8080. Open http://localhost:8080/docs for the interactive API explorer, and http://localhost:8080/api/health to check both stores.

| Role | Email | Password |
|---|---|---|
| Admin | Your setup email | Your setup password |
| Staff (legacy manager email) | manager@hawkerflow.local | DemoPass123! |
| Staff (legacy cashier email) | cashier@hawkerflow.local | DemoPass123! |
| Customer (Alicia Tan) | customer1@hawkerflow.local | DemoPass123! |

The seed command uses synthetic demonstration accounts and can be repeated without duplicating its orders, stock or profiles. Keep default DB credentials on your local machine only. Ports bind to localhost. No payment processor is involved.

Fresh seeds now use fictional customer names, named local branches and recognisable
dishes with matching recipes and sample prices. Existing demo installations can
replace the old numbered placeholders after rebuilding the app:

```powershell
docker compose exec app python -m app.cli refresh-demo-data
```

This changes recognised seed labels, untouched seed review wording, original demo
menu prices and original random recipes. It keeps IDs, login emails/passwords,
historical paid prices, orders, points, stock balances and review links. Custom
names, prices, recipes and edited reviews are retained. It is safe to repeat;
it does not reset either database. SQL commits first, then MongoDB; if MongoDB is
unavailable, fix its connection and repeat the same command. These are fictional
examples, not actual customer records or verified hawker stall prices.

If ports 8000, 3306 or 27017 are already used by your earlier HawkerFlow installation, stop that project first (`docker compose stop` from its folder), or change only the host side of this starter's port mappings. Internal container addresses stay the same. Avoid deleting volumes to solve a port conflict.

## Develop with the VS Code Python debugger

Python 3.12 is the tested version. Install the VS Code Python and Python Debugger extensions. With database containers running:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m app.cli init-db
.\.venv\Scripts\python.exe -m app.cli init-admin
.\.venv\Scripts\python.exe -m app.cli seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001
```

Open http://localhost:8001. Directly invoking the virtual environment's Python avoids PowerShell activation-policy errors. The provided F5 debugger uses port 8000; stop the Docker app first or change the debug port. On macOS/Linux use `python3 -m venv .venv` and `.venv/bin/python`; adjust the VS Code interpreter path accordingly.

## Optional SQL-only preview without Docker

Before creating `.env`, the default database is local SQLite and MongoDB is disabled:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m app.cli init-db --sql-only
.\.venv\Scripts\python.exe -m app.cli init-admin
.\.venv\Scripts\python.exe -m app.cli seed --sql-only
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

If `.env` already exists, it overrides these defaults: temporarily rename it or set `DATABASE_URL=sqlite:///./preview.sqlite` and leave `MONGO_URI` empty in it. SQL-only preview supports interface/domain development. It cannot demonstrate MongoDB, InnoDB locking or the matched benchmark, and is not the final assessment environment.

## Where to work

| Path | Purpose |
|---|---|
| `app/models.py` | Twelve SQL tables, relationships through foreign keys, checks and indexes |
| `app/services/checkout.py` | Atomic checkout, row locks, stock checks, price snapshots and idempotency |
| `app/services/inventory.py` | Audited ingredient receipts |
| `app/nosql.py` | MongoDB validators, unique/multikey indexes and aggregation pipelines |
| `app/routes.py` | SQL CRUD, sales, feedback, preferences, role checks and ownership checks |
| `app/analytics.py` | Reporting views, aggregate joins, nested query and CTE/window ranking |
| `app/static/` | Small working browser interface; extend its forms here |
| `app/cli.py` | Schema initialization, deterministic seed and external dataset import |
| `database/` | Inspectable SQL DDL, queries, MongoDB schemas and ER diagram |
| `data/` | Provided raw files and provenance notes |
| `tests/` | Local tests plus opt-in real DBMS integration tests |
| `scripts/benchmark.py` | Matched SQL/MongoDB review-tag benchmark runner |
| `docs/RUBRIC_MAP.md` | Assessment requirement → implementation → evidence still needed |
| `docs/BACKLOG.md` | Prioritized work for the five workstreams |
| `evidence/` | Save actual test logs, explain plans and benchmark JSON here |

## Next step

The frontend now includes a procedural Three.js food scene, scroll-linked chapters,
motion controls, self-hosted fonts and a sidebar workspace. Open the homepage and
scroll, or choose **Open workspace** to go directly to sign-in. Signing in collapses
the public experience; it does not change existing role permissions. Reduced-motion
preferences and data-saving mode show the static illustration until **Enable 3D**
is selected. The scene loads after the initial page content and renders on demand,
with no idle animation loop. Pixel ratio, geometry and lighting costs are reduced
on smaller devices. Short screens use chapter buttons without a pinned scroll
stage; text and controls use normal grid flow. A local SVG remains if WebGL fails.
No Node build or online CDN is required to run the app. Reference and dependency
licences are preserved in `app/static/vendor/` and `app/static/fonts/`.

Stock management and forecasting are available to Staff/Admin under **Stock** and
**Stock forecast**. See [the stock guide](docs/STOCK_MANAGEMENT.md) for examples,
retry behaviour and estimate limits. Existing databases need migration
`006_stock_planning.py`; fresh `init-db` installations include it automatically.
Recipe editing remains Admin-only. Forecasting uses recorded ingredient sales,
not trained AI, and never changes stock automatically.

Staff/Admin can record multi-item sales under **Orders**. Choose a branch and
customer, select dishes and quantities, and click **Add to bill**. Change quantities
or remove dishes in the bill, enter points to redeem, and check the estimated total.
**Complete cash sale** saves one order and opens its receipt. Server prices, stock
and points are authoritative. A bill supports 20 different dishes and up to 100
servings of each. On an unknown connection/server result, the bill stays locked:
keep the page open and use **Retry sale safely** to confirm the same sale without
duplicating it. Refreshing the browser or signing out clears the in-memory draft.
After a successful sale, the cart clears and that receipt remains available in Orders.

Charts are available to Staff/Admin in **Sales insights** (branch revenue ranking)
and **Feedback insights** (monthly average rating by branch). Revenue is after
points discounts; monthly review dates follow the existing UTC aggregation.
Hover over a ratings marker for its average and review count, or expand **View
exact monthly ratings and review counts** below the chart. Missing review months
remain gaps. The charts use local HTML/SVG without another chart library or CDN.

The header's **Navigation** button slides the workspace sidebar open or closed.
On screens up to 900px wide, it opens as an overlay; choose a page, press Escape,
tap outside, or use the close button to dismiss it. Navigation scrolls vertically.
Wide tables have their own horizontal scroll area, keeping page headings and
explanations stationary. Focus a table area to scroll it with the keyboard.

To give every branch at least three sample reviews per month in the existing
seed-purchase period (July-September 2026), run:

```powershell
docker compose exec app python -m app.cli fill-review-months
```

Fresh MongoDB seeding includes this coverage automatically. This command adds
visibly labelled `[Sample review]` entries linked to unused seed purchases in the
matching branch and month. It preserves existing reviews and all SQL records,
and repeating it adds nothing once coverage is complete. It reports any missing
purchase coverage instead of inventing links or creating sales. It does not
create reviews for months outside the seed-purchase period or classify sentiment.

Follow [docs/DEMO_WALKTHROUGH.md](docs/DEMO_WALKTHROUGH.md), then take the P0 tasks in [docs/BACKLOG.md](docs/BACKLOG.md). Capture real MariaDB and MongoDB evidence before claiming those features are verified. The package includes setup and code documentation, not your final report, slides or video.
