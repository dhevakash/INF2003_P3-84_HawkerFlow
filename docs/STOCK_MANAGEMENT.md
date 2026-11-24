# Stock management

Admin can correct existing ingredient quantities, in addition to receiving deliveries.
Staff can receive deliveries and read stock movements. Customers cannot manage stock.

## Reorder warnings (Staff and Admin)

Open **Stock**. Each row shows its branch, ingredient, unit, quantity, reorder level
and status. Enter a reorder level beside an ingredient and click **Save reorder level**.
For example, a level of 500 g means "warn me when 500 g or less remains".
This changes a warning setting, not the actual stock quantity. Existing levels start
at zero; choose sensible levels for your ingredients rather than assuming defaults.

Low-stock rows have a warning background and text status. Filter by branch or select
**Show low stock only**. Another person's changed threshold cannot be overwritten by
an old screen: refresh after a conflict message. Only Admin can correct physical stock.
Recipe editing remains Admin-only.

## Receive a delivery safely

Choose Branch and Ingredient under **Receive ingredients**, enter the delivered amount,
an optional supplier reference and note, then click **Record receipt**.
If a connection error appears, retry the unchanged form in the same signed-in session.
The same submission keeps its request key and returns its existing receipt; stock is
not added twice. After success the form clears. A separate delivery receives a new
key and counts separately, even if its amount/reference matches another delivery.
The supplier reference is a label, not a globally unique delivery identifier.
**Stock movements** includes receipt references and notes alongside sales/corrections.

For direct API clients, include and reuse `request_key` in `POST /api/stock/receipts`.
Omitting it remains supported for older callers, but generates a fresh key each time
and cannot identify a retry. Keys are tied to the submitted details and acting account.
Receipt, quantity and movement commit together. Excessive resulting balances are rejected.

## Stock forecast (Staff and Admin)

Open **Stock forecast**, choose a branch (or all), a 28/60/90-day usage period and
1-30 days of future coverage, then click **Calculate forecast**.

The table shows current stock, past ingredient usage, daily average, estimated days
remaining and suggested restock. Expand **How is this calculated?** for the formula.

Example: 7 completed days used 1,400 g, so average usage is 200 g/day. With 600 g
remaining, estimated stock lasts 3 days. To cover 7 days, the target is 1,400 g and
the suggestion is 800 g (unless the reorder threshold requires a larger target).

- Usage comes from recorded sale stock movements. Receipts and manual corrections
  do not count as sales, and changing today's recipe cannot rewrite past usage.
- All completed days count, including days without sales. Singapore midnight defines
  the date boundaries. Today's incomplete day is excluded from the average.
- Restock = max(0, max(reorder threshold, daily average x coverage days) - stock),
  rounded up to 0.001 of the ingredient's unit.
- With no recent usage, days remaining is unknown; only the threshold can suggest
  restocking. The provided seed's sales are old, so try 90 days to inspect them.
- This is simple arithmetic, not trained AI. Demand may change; supplier lead time,
  spoilage and future deliveries are not modelled. It never purchases or adds stock.

## Existing database: stock planning upgrade

Apply `006_stock_planning.py` once before running this version on retained data.
It adds a nonnegative reorder level and delivery retry fields, leaving old receipts
without fabricated references or retry keys. It verifies original table contents and
can be repeated (`already_applied`). Keep a SQL backup and stop app writes first.

```powershell
docker compose build app
docker compose stop app
docker compose run --rm -T --no-deps -e PYTHONPATH=/code -e STOCK_PLANNING_DATABASE_URL=mysql+pymysql://hawkerflow:hawkerflow_dev@mariadb:3306/hawkerflow app python database/migrations/006_stock_planning.py --database hawkerflow --allow-live
docker compose up -d app
```

Fresh databases created with `init-db` already have these fields. This does not
require changing the shared Compose ports or renaming any MongoDB database.

Local tests: `python -m pytest tests/test_stock_planning.py -q` and
`npm test --prefix tests/ui`. Opt-in MariaDB checks in
`tests/integration/test_stock_planning_real.py` use uniquely labelled temporary
records and remove only those records; they do not require another application
database. Set `RUN_STOCK_PLANNING_INTEGRATION=1`, `STOCK_CHECK_DATABASE_URL` and
the matching `STOCK_CHECK_DATABASE` explicitly. The old integration suites retain
their separate safeguards; do not redirect those unchanged at the application DB.

## Correct a quantity

1. Sign in as Admin and open **Stock**.
2. Choose a **Branch** and **Ingredient** in **Correct stock quantity**, or choose
   **Edit stock** beside the relevant table row. The current balance loads automatically.
3. Enter the correct quantity in the displayed unit and explain the reason.
4. Choose **Save stock correction** and confirm.

The quantity can increase, decrease or become zero. Negative quantities are rejected.
Branch and Ingredient are dropdowns of configured stock records. Quantity fields
accept plain digits and up to three decimal places. Letters, `e`/`E` exponent
notation, signs and commas are rejected in the form and in string API quantities.
Receipt Branch and Ingredient IDs must be integer JSON values.
**Stock movements** records the old and new quantities, signed difference, Admin account
ID, reason and time. Adjustments cannot be edited or deleted through the API.

If a sale, receipt or another correction changes that stock after it was displayed,
the backend rejects the stale correction. Refresh Stock, select the row again and
review its latest balance before submitting.

Use **Receive ingredients** for actual deliveries; it creates a receipt rather than
replacing the current balance. Neither operation edits any existing order, order line,
historical price, customer points transaction or account ID. Already placed orders
have no edit or delete endpoint, including for Admin.

## Database upgrade

Fresh databases created from the current models include the adjustment table and
movement link. Existing databases need migration `003_stock_adjustments.py` after
the role and activation upgrades. A verified SQL backup and a test restore must
precede a live upgrade. MariaDB DDL commits implicitly.

Build the new app image, stop app writes, then use an explicit intended database:

```powershell
docker compose build app
docker compose stop app
docker compose run --rm --no-deps -e STOCK_MIGRATION_DATABASE_URL=mysql+pymysql://hawkerflow:hawkerflow_dev@mariadb:3306/hawkerflow app python database/migrations/003_stock_adjustments.py --database hawkerflow --allow-live
docker compose up -d --no-deps app
```

The migration preserves existing rows, checks the known movement constraint, adds
the adjustment table and nullable foreign key, and verifies all original table
contents. Repeating it reports `already_applied`. Without `--allow-live`, only a
matching, explicitly selected `hawkerflow_*_test` database is accepted.
