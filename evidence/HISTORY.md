# Historical implementation and verification notes

These dated notes preserve the original development record. They are historical, not the current feature checklist or current test results. Use docs/STATUS.md and evidence/CURRENT_VERIFICATION.md for the finished version.


---

## Original file: evidence/account-setup-step6.md

# Step 6: initial Admin and protected account creation

Result: PASS

The tested source is ready for the coordinated role upgrade. The live website has not been rebuilt or migrated.

## Implemented behavior

- Explicit init-admin setup prompts for an email and a hidden, confirmed password.
- If any Admin already exists, setup does not request credentials, create another Admin or reset a password.
- Concurrent setup processes create one initial Admin using a MariaDB named lock or SQLite immediate transaction.
- Setup inserts a separate Admin; existing Staff/Customer identities and purchase references are preserved.
- Authenticated Admins can POST /api/accounts to create Staff or additional Admin accounts.
- The stored Admin role is rechecked under the same row-lock order used for role changes.
- Unauthenticated callers receive 401 and Staff/Customer callers receive 403 with no account changes.
- Privileged account creation rejects injected IDs/customer links and duplicate existing emails.
- New Admin and Staff accounts can sign in; public signup remains Customer-only.

## Test results

- Unit/regression: 162 passed; 6 opt-in migration tests skipped.
- Real MariaDB/MongoDB API and setup: 29 passed.

## Data preservation

- unit and regression tests pass: PASS
- real mariadb mongo api and setup tests pass: PASS
- live records and schema unchanged: PASS
- restored test sql records preserved after rollback: PASS
- restored account ids roles customer links preserved: PASS
- historical order account links preserved: PASS
- restored mongo documents indexes validators unchanged: PASS
- no broken test references: PASS
- owned temporary setup databases removed: PASS

## Rollout status

No persistent initial Admin was created in the live or restored databases. Setup tests used owned temporary SQL databases, which were removed; API tests rolled back their SQL changes.
Choose the initial Admin credentials when performing the coordinated upgrade. Website forms/navigation are the next agreed step.


---

## Original file: evidence/ADMIN_ACCOUNT_MANAGEMENT.md

# Admin account management verification

Verified on 4 November 2026. The local Docker app at `http://localhost:8080` was rebuilt with the account tools. Both live databases were backed up before the rebuild; no MariaDB schema migration was needed.

## Results

- **340 Python backend tests passed.** Six optional migration tests skipped; 44 integration cases were excluded from this unit/API run. Checks include all three roles, strict account payloads, atomic Customer creation, duplicate email conflicts, preserved identities/history, password/session revocation, last-Admin protection, deletion checks and Mongo availability failure.
- **55 DOM UI tests passed.** These cover default active accounts, global search including disabled accounts, status views, Customer dropdown/name input, email/name editing, reset confirmation, password clearing, own-password sign-out, deletion confirmation and forged Staff/Customer controls.
- **11 real MariaDB/MongoDB transaction tests passed.** These include a concurrent checkout versus unused-account deletion, and a concurrent Mongo reply versus account disable/delete. The author account and reply were retained.
- **13 UI-to-HTTP integration flows passed** against a separately seeded disposable MariaDB/MongoDB preview. They exercise Customer creation, edited identity, password reset and revocation, safe unused-account deletion, linked purchase/reply rejection, and the established role, stock, recipe, points and review flows.
- **Localhost verification passed.** Admin, Staff and Customer sign-in succeeded; deployed HTML/JS/CSS match source and use revalidation. Admin account search/status views and editors work. Staff/Customer account-management requests return 403. Invalid/unsafe Admin requests are rejected. These live checks submitted no valid data mutations.
- Before/after fingerprints confirmed **all records unchanged across 14 live SQL tables and three Mongo collections**, including **54 accounts and 200 orders**. Passwords, account IDs, customer links, points and purchase records were preserved.

UI verification used jsdom with mocked and real HTTP responses; it did not include a native browser visual inspection. The disposable preview and both sets of owned test databases were removed after checks.

See [account management](../docs/ACCOUNT_MANAGEMENT.md) for the controls, API contracts and deletion rules.


---

## Original file: evidence/ADMIN_POINTS_CORRECTIONS.md

# Admin customer point corrections

Deployed locally at http://localhost:8080 on 2026-11-04.

Admin has **Edit points** and **Remove points** controls in Points history, plus
a customer selector for balances with no recent history. Editing sets the corrected
total; removing deducts a chosen amount. Both require whole numbers, a reason and
confirmation showing the before/after balance. Removal cannot make a balance negative.

The backend independently rejects Staff, Customer and unauthenticated corrections.
The customer row is locked and the displayed balance is checked before mutation.
The balance and a `loyalty_adjustments` audit entry commit together. Original
earnings, redemptions, orders, stock movements and account IDs remain intact.
Customers read only their own history; private investigation notes and Admin
audit fields are returned only to Admin. Checkout rejects point overflow cleanly.

## Verification

- 275 Python tests passed; 6 opt-in migration cases skipped and 42 integration
  cases deselected in that run.
- 46 interface tests passed, including correction/removal buttons, confirmation,
  invalid numbers/reasons, stale balances, non-Admin denial, safe note rendering
  and clearing private drafts on logout.
- 9 tests passed against real MariaDB/MongoDB. New concurrency cases covered
  corrections competing with earning, redemption and other corrections. Balances
  matched the original balance plus all committed ledger/audit changes.
- 11 interface flows passed against an isolated real HTTP app backed by disposable
  MariaDB/MongoDB databases. The new flow completed a sale, corrected/removed points,
  verified the actual SQL-backed balance and audit, preserved the original order,
  earning and stock movements, and checked ownership and backend denials.
- Migration 004 was rehearsed on a restored SQL backup, including idempotent repeat.
  Immediately before live migration, the app was stopped, a fresh SQL backup was
  taken, and that backup was restored and migrated successfully in another test DB.
  The live migration verified every original table's rows were unchanged.
- 13 live checks passed for deployed assets, all three role flows, draft controls,
  rejected invalid/stale/forbidden writes, unchanged balances and database health.
  All live SQL tables were fingerprinted before/after these checks and were unchanged.
  No valid customer points mutation was submitted to the live app during verification.

Backup: `C:\Users\cheet\HawkerFlow-backups\20261104-084008-before-points-edit\mariadb-predeploy.sql`.
Previous image: `hawkerflow-before-points-edit:20261104-084008`.
Reports and release manifest are in the ChatGPT project mirror under
`output/hawkerflow-loyalty/`. Owned disposable preview/test databases were removed.
See `docs/POINTS_CORRECTIONS.md` for operation, API and upgrade instructions.

Interface automation uses jsdom and live HTTP APIs rather than a native-browser
visual review. SQL and HTTP integration results are distinct from DOM-only tests.


---

## Original file: evidence/ADMIN_RECIPE_EDIT.md

# Admin recipe editing

Deployed locally at http://localhost:8080 on 2026-11-04.

Admin can create or edit recipes with a menu-item dropdown, ingredient dropdowns,
quantities per serving, displayed units, Add/Remove ingredient controls and a save
confirmation. Staff can read named recipes; Customers cannot access them.
The backend independently enforces Admin-only writes.

Each save replaces a complete recipe in one transaction. Stale edits are rejected.
Recipes need distinct, existing ingredients and positive quantities with at most
three decimal places. Zero, negative, exponent strings, duplicate ingredients,
missing records and empty recipes are rejected.

Recipe saves and checkout share the menu-item lock. Checkout reads current recipe
components under a lock after waiting for a save, preventing partial recipes and
stale transaction snapshots. Existing orders, lines, movements, stock balances,
points and account IDs are not rewritten. Only subsequent sales use new quantities.
No database migration was needed.

## Verification

- 237 Python tests passed; 6 opt-in migration cases skipped and 39 integration
  cases deselected in that run.
- 39 interface tests passed, including recipe creation/editing, units, add/remove,
  confirmation/cancellation, validation, stale errors and non-Admin denial.
- 6 tests passed against real MariaDB/MongoDB, including concurrent recipe editors
  and a checkout waiting for a recipe save. That checkout deducted the complete
  new recipe, rather than its earlier transaction snapshot.
- 10 real HTTP interface tests passed against disposable MariaDB/MongoDB databases.
  The recipe flow created a recipe, sold an item, edited the recipe, verified that
  historical records and stock stayed unchanged by the edit, and verified that a
  later sale used the new quantities. Removing an ingredient preserved both sales.
- 11 live checks passed, including deployed asset equality, all three role flows,
  draft editing, backend denials, validation and stale-edit rejection.
- All live SQL tables were fingerprinted before and after live checks. Recipes,
  accounts, orders, movements and other SQL records were unchanged by verification.
  No valid live recipe mutation was submitted.

The app service was rebuilt and recreated. Versioned HTML asset references and
cache revalidation deliver the new editor on reload. Disposable preview/test
databases were removed; user databases were retained.

Interface automation uses jsdom with live HTTP APIs, not a native-browser visual
review. Reports are in the ChatGPT project mirror under `output/hawkerflow-recipes/`.
See `docs/RECIPE_MANAGEMENT.md` for the operating instructions and API behavior.


---

## Original file: evidence/ADMIN_STOCK_EDIT.md

# Admin stock editing

Deployed locally at http://localhost:8080 on 2026-11-03.

Admin can select **Stock → Edit stock**, change a quantity up or down (including
zero), enter a reason and confirm. Staff retain receipt entry and movement history;
they cannot correct balances. Customers cannot manage inventory. The backend
enforces these boundaries independently of visible controls.

Each correction writes the before/after quantities, actor account ID, reason and
timestamp, plus a signed stock movement in the same transaction. A row lock and
comparison with the displayed quantity prevent overwriting intervening sales,
receipts or corrections. Already placed orders remain read-only for every role.

## Verification

- 198 Python tests passed; 6 opt-in migration tests skipped and 35 integration
  cases deselected in that run.
- 30 interface regression tests passed.
- 4 tests passed against real MariaDB/MongoDB, including competing checkouts and
  simultaneous correction/correction and correction/checkout attempts.
- 9 interface tests passed against an isolated real HTTP app backed by disposable
  MariaDB/MongoDB databases. The new flow verified quantity correction, audit
  history, stale-edit rejection, Staff/Customer denial and unchanged placed orders.
- Migration 003 was rehearsed on a restored SQL backup; repeating it reported
  `already_applied`. A fresh backup taken while app writes were stopped was also
  restored and migrated successfully before applying the live schema upgrade.
- Live migration verified that every original table's original column values
  remained unchanged. No account IDs or historical orders were rewritten.
- 11 live checks passed: deployed assets match source, all three roles sign in,
  stock controls follow role rules, backend permissions and order protection hold,
  both databases connect, and live stock/order values remain unchanged by checks.

Interface automation uses jsdom with browser named-form-property behavior and real
HTTP APIs; it does not constitute a native-browser visual review.

Backup: `C:\Users\cheet\HawkerFlow-backups\20261103-161107-before-stock-edit\mariadb-predeploy.sql`.
Previous app image: `hawkerflow-before-stock-edit:20261103-161107`.
Release manifest and live report are in the ChatGPT project mirror under
`output/hawkerflow-stock-edit/`. Disposable preview/test databases were removed.
See `docs/STOCK_MANAGEMENT.md` for operation and migration details.


---

## Original file: evidence/backend-permissions-step4.md

# Step 4: backend role permissions

Result: PASS

Backend source is ready for the coordinated role upgrade; the live app has not been rebuilt or migrated.

## Implemented behavior

- Admin and Staff can use the prior Manager/Cashier operational features.
- Staff can read reviews and add replies; review/reply edits or deletion and every preference-profile endpoint reject Staff.
- Admin can manage reviews, replies and customer preference profiles, and assign account roles.
- Customers retain their own review/profile access and cannot cross ownership boundaries.
- Unknown and unmigrated roles fail closed. Existing tokens use the account role currently stored in the database.
- Role assignment preserves account identity and protects the last Admin.
- Models, generated SQL, fixtures and demo seed role values use the canonical roles.

## Test results

- Unit/regression: 84 passed, 6 opt-in tests skipped.
- Real MariaDB/MongoDB API tests: 8 passed.

## Data preservation

- unit and existing regression tests pass: PASS
- real mariadb mongo api tests pass: PASS
- live records and schema unchanged: PASS
- migrated test sql records preserved after rollback: PASS
- migrated test account ids roles links preserved: PASS
- historical order account links preserved: PASS
- restored mongo documents indexes validators unchanged: PASS
- no broken test references: PASS

## Remaining steps

Customer-only public signup, privileged account creation/setup, the initial Admin, and website navigation remain for the subsequent agreed steps.
No initial Admin was created in live or restored data; real API tests used rolled-back temporary accounts and private MongoDB fixture databases.


---

## Original file: evidence/customer-signup-step5.md

# Step 5: customer-only public signup

Result: PASS

Signup source is ready for the coordinated role upgrade; the live app has not been rebuilt or migrated.

## Implemented behavior

- Public POST /api/auth/signup accepts only name, email and password; the server always assigns Customer.
- Submitted roles, privileged flags, account/customer IDs, points and password hashes are rejected.
- Customer and login records are inserted in one transaction; a failed second write rolls back the customer.
- Existing accounts and customer history cannot be claimed or overwritten by signing up with their email.
- Passwords are hashed; successful responses contain no password or password hash.
- New customers can sign in and are blocked from Staff/Admin operations.
- The prior backend permission tests continue to pass.

## Test results

- Unit/regression: 122 passed, 6 opt-in tests skipped.
- Real MariaDB/MongoDB API tests: 15 passed.

## Data preservation

- unit and existing regression tests pass: PASS
- real mariadb mongo api tests pass: PASS
- live records and schema unchanged: PASS
- migrated test sql records preserved after rollback: PASS
- migrated test account ids roles links preserved: PASS
- historical order account links preserved: PASS
- restored mongo documents indexes validators unchanged: PASS
- no broken test references: PASS

## Remaining steps

Privileged account creation/setup, the initial Admin, and website signup/navigation remain for the subsequent agreed steps.
No initial Admin was created in live or restored data; real API tests used rolled-back temporary accounts and private MongoDB fixture databases.


---

## Original file: evidence/CUSTOMER_SIGNUP_BIRTHDAY.md

# Customer signup and optional birthday verification

Verified on 4 November 2026. The updated local app is running at `http://localhost:8080`.

## Requirements checked

- Login links to the customer signup form, which requires Name, Email, Password and Confirm password. Birthday is optional.
- The backend assigns Customer unconditionally, rejects role/ID/points injection, validates names/emails/passwords and birthdays, and rejects email duplicates across login and customer records without claiming existing identities.
- Passwords use the existing salted PBKDF2 hash. Confirmation is checked in the browser and whenever provided to the API; it is never stored. Validation responses do not echo submitted passwords.
- A single SQL transaction creates the login and linked customer. Failure of either insert rolls back both. Concurrent duplicate signups create exactly one complete account.
- A new customer signs in immediately with zero points, empty own purchase history and empty loyalty activity. The website shows a Points balance and View my purchases; birthday is shown when supplied.
- The new customer summary uses the authenticated customer link. Other IDs in query parameters do not change its owner. It is Customer-only; operational customer lists do not expose birthdays. Private summary data clears on logout/access changes.

## Validation results

- **364 Python backend tests passed**, including **59 signup tests**. Six optional legacy migration tests skipped; 46 integration cases excluded from that unit/API run.
- **60 DOM UI tests passed.**
- **13 real MariaDB/MongoDB transaction tests passed**, including simultaneous duplicate signup and a failed second insert.
- **14 UI-to-real-HTTP integration flows passed** against disposable databases, including birthday persistence, immediate sign-in, zero points, own empty history, invalid/future dates, confirmation mismatch, duplicate emails and role/ownership boundaries.
- Native calendar/browser layout was not visually inspected; UI checks used jsdom with mocked and real HTTP responses.
- Localhost checks passed for all three existing roles, deployed asset/source equality, signup controls, customer summary ownership, duplicate rejection and invalid signup rejection. No valid signup or other live data mutation was submitted by these checks.

## Database release

Both stores were backed up. The SQL backup was restored to an owned test database, compared with every live table, and migration 005 was applied twice. A saved leap-day birthday also survived another repeat. Fresh backups and this rehearsal were repeated immediately before the live migration.

Migration `005_customer_birthday.py` added only `customers.birthday DATE NULL`. Existing rows, IDs, password hashes, role links, balances, purchases and Mongo documents remained unchanged. Before/after fingerprints verified **14 SQL tables, three Mongo collections, 54 accounts and 200 orders**. Existing birthdays remain unset.

The preview and all three owned test databases were removed after verification. Source changes and the live data backups remain available locally. Birthday data is stored for later features; signup does not award birthday points.


---

## Original file: evidence/FINAL_ROLE_UPGRADE.md

# Final Admin / Staff / Customer upgrade

Result: PASS. Deployed 2026-10-30 23:08:16 +08:00.

Website: http://localhost:8080

## Delivered

- Three canonical roles enforced by MariaDB constraints, backend permissions and website controls.
- Manager and Cashier became Staff on their existing account rows. Staff reviews are read/reply only; Staff cannot access preference profiles.
- Customer-only public signup, owned review/preference self-service and Admin-only privileged creation/role/status administration.
- Account deactivation preserves IDs/history, blocks sign-in and permanently invalidates old sessions. Reactivation requires fresh sign-in.
- The last active Admin is protected against demotion/deactivation, including concurrent requests.
- One separate initial Admin was created: admin@hawkerflow.local, account ID 53. Password and JWT secret remain local and outside Git.

## Verification

- Python unit/regression: 181 passed, 6 opt-in migration tests skipped.
- Real MariaDB/MongoDB API/setup/migration/concurrency: 33 passed.
- Website DOM interaction: 21 passed.
- Website forms against real MariaDB/MongoDB APIs: 8 passed.
- Total: 243 passed.
- Live Admin, Staff and Customer sign-ins, both database connections and direct forbidden API requests passed.
- Served HTML, JavaScript and CSS match the tested source bytes.

## Preservation

- original account ids passwords emails customer links preserved: PASS
- roles mapped in place: PASS
- original accounts remain active with initial session version: PASS
- all other sql records preserved: PASS
- historical order account links preserved: PASS
- views preserved: PASS
- mongo documents and indexes preserved: PASS
- no broken references: PASS
- only expected initial admin added: PASS
- updated mongo validators installed: PASS

The original 52 accounts remain; the only added login account is the initial Admin. Historical orders, stock, loyalty, reviews and profiles were preserved.

## Recovery artifacts

- Fresh backups, restored and verified before migration: C:\Users\cheet\HawkerFlow-backups\20261030-224804-before-role-upgrade
- Retained compatible rollback image: hawkerflow-before-role-upgrade:20261030-230737
- The prior image tag was unavailable. The rollback image was reconstructed from the running old container source and locked dependencies, then checked before migration.
- The upgraded release test copy is retained as hawkerflow_release_93fbe035faf240cdb52eba221a182ac0_test. Disposable website test databases and grants were removed.
- Recovery must pair a compatible image with restored databases; changing the image alone does not reverse the migration.

## Verification limit

Visual browser layout/native-dialog inspection was blocked by Computer Use browser permissions. Automated DOM, real HTTP/database flows and live backend permission checks passed.

Documentation status paragraphs were refreshed after rollout; no implementation files were changed after verification.


---

## Original file: evidence/role-migration-001.md

# Role migration 001 rehearsal

Result: PASS

Test database: `hawkerflow_restore_20261030_165503_test`

The live application and its databases remain on the previous roles.

## Account mapping

| Account ID | Old role | New role |
|---|---|---|
| 1 | manager | staff |
| 2 | cashier | staff |

All 52 existing account IDs were retained.
No initial Admin was created; setup will implement that separately.

## Verification

- all 8 automated tests passed: PASS
- live database data and schema unchanged: PASS
- all non account sql tables unchanged: PASS
- account ids roles customer links correct: PASS
- account columns keys indexes preserved: PASS
- historical order account references unchanged: PASS
- both reporting views unchanged: PASS
- mongo documents indexes validators unchanged: PASS
- no broken references: PASS
- final database constraint has exact target roles: PASS

Automated tests: 8 run, 0 failures, 0 errors, 0 skipped.

## Next step

Implement the backend permissions, model/schema, signup, initial Admin setup, seeds, and website controls as a coordinated upgrade before live migration.


---

## Original file: evidence/SIGNIN_FORM_FIX.md

# Sign-in form reset fix

Status: deployed locally at http://localhost:8080 on 2026-10-30.

## Cause and change

The menu and customer forms contain controls named `id`. Browsers expose those
controls through `form.id`, shadowing the form's ID property. Resolving that value
with `getElementById` returned null and sign-in failed while resetting editors.
The same issue affected sign-out and successful editor submissions.

Reset handlers now pass the form element directly and read its ID attribute with
`getAttribute('id')`. String IDs used by reset buttons remain supported.

## Verification

- Added browser named-control behavior to the jsdom harness; its default behavior
  had missed this browser difference.
- Before the fix, all three new role sign-in regressions reproduced the exact
  `Cannot read properties of null (reading 'reset')` error.
- After the fix, all 25 interface tests passed, including editor saves, sign-out,
  role changes and session expiry.
- Rebuilt and recreated only the Docker app service. No account or database
  changes were needed.
- Live HTTP checks confirmed the deployed HTML and JavaScript match the tested
  source. The DOM harness signed in the existing Admin, Staff and Customer,
  loaded real records and signed out successfully for each role. Both databases
  remain connected. This verification used jsdom rather than a native browser.

Live check report: the ChatGPT project mirror's
`output/hawkerflow-signin-fix/live-ui-smoke.json` (12 passing checks).


---

## Original file: evidence/STOCK_INPUTS_FIX.md

# Stock input fixes

Deployed locally at http://localhost:8080 on 2026-11-03.

The previous correction form showed readonly Branch/Ingredient ID inputs, which
required selecting a table action. Both stock forms now use named Branch and
Ingredient dropdowns. Choosing an ingredient directly loads its balance and unit
and enables the correction quantity/reason. Changing branches clears stale choices
and balances. The table's Edit stock action remains available.

Stock quantities use decimal text inputs. Input/paste handling rejects letters,
exponent notation, signs, commas and more than three decimal places. Submission
also validates the complete quantity. Backend stock input schemas reject exponent
quantity strings and require integer receipt IDs. Existing numeric bounds, role
checks, audit history and stale-edit protection remain in force.

Verification:

- 32 interface tests passed, including direct selection, enabled/disabled fields,
  branch changes, per-ingredient units, typed/pasted invalid input and forged submits.
- 95 focused Python API/permission tests passed, including invalid receipt IDs,
  exponent quantity strings and preservation of stock on rejected requests.
- 9 real HTTP interface tests passed against disposable MariaDB/MongoDB databases.
  They covered correction through dropdowns, receipt entry, audit history, backend
  input validation, role boundaries, sign-in and existing order protection.
- 15 checks passed against the deployed app, including matching HTML/JS/CSS,
  direct stock selection, rejected typed `e` and rejected exponent API strings.
  Live stock/order values were unchanged by verification.

Only the app service was rebuilt/recreated; no database migration was needed.
Disposable preview/test databases were removed. The live report is in the ChatGPT
project mirror at `output/hawkerflow-stock-inputs/live-check.json`.
Interface automation uses jsdom and live HTTP APIs rather than a native browser.


---

## Original file: evidence/STOCK_PLANNING.md

# Stock management and forecast verification — 18 November 2026

Implemented and deployed locally at http://localhost:8080. Shared Compose settings
were not changed; the existing ignored local override remains in use.

## Delivered

- Staff/Admin reorder levels, low/out-of-stock text warnings, branch/low-stock filters.
- Delivery references and request-key retry protection. Stock, receipt and movement
  commit together. Two genuine deliveries with different keys both count.
- Staff/Admin Stock forecast page with branch, usage period and coverage controls.
- Forecast CTE aggregates recorded sale movements, excludes receipts/corrections,
  and divides by every completed Singapore day in the selected period.
- No-usage state and visible formulas/assumptions. No automatic purchasing or stock changes.
- Recipe writes remain Admin-only; Customer stock access remains forbidden.
- Migration 006, current SQL DDL, ER fields, short usage guide and UI checks in CI.

## Actual checks

| Check | Result |
|---|---|
| Full non-integration Python suite, Windows Python 3.13, locked dependencies | 392 passed; 6 opt-in migration checks skipped |
| Browser DOM interaction suite, Node/jsdom, mocked HTTP responses | 64 passed |
| Real MariaDB stock tests, Python 3.12 Docker | 3 passed |
| DOM flows against running application HTTP APIs | 3 passed |
| Migration 006 first run / second run | applied / already_applied |
| JavaScript syntax and Git whitespace checks | passed |

The real MariaDB tests cover concurrent identical deliveries (one receipt), a
delivery concurrent with checkout (both movements preserved), and a manually
checked 7-day forecast. Uniquely owned temporary SQL rows were removed afterwards.
No additional permanent database was created. Other opt-in integration suites
were not rerun. The Python run reported the existing TestClient deprecation warning.
DOM checks are functional evidence, not a full visual/native-browser layout audit.

## Preservation

Before/after hashes match for every original column/row in all 14 SQL tables,
and every document in all 3 existing MongoDB collections. After cleanup:
200 orders, 53 users, 75 stock receipts, 675 stock movements and 40 reviews.
Existing quantities, points, prices, recipes and review contents were preserved.
Reorder levels initialise to zero; historical receipt references initialise empty
and historical retry fields remain NULL. Temporary checks can leave gaps in SQL
auto-increment IDs; they do not remove any original record.

## Limits and sharing

The seed's historical sales may produce no recent usage for 28 days; selecting
90 days demonstrates the recorded older consumption. Estimates ignore demand
changes, supplier lead time, spoilage and future deliveries. API callers must
reuse their request key; older callers omitting it receive a new key per call.
The browser retains retry keys for unchanged failed submissions in the signed-in
session; it does not persist unfinished forms across browser reload/sign-out.

Changes are local, not committed/pushed. Teammates pulling this version with
existing databases need migration 006 once, using docs/STOCK_MANAGEMENT.md;
fresh databases include the fields through init-db. No team port change is needed.


---

## Original file: evidence/website-controls-step7.md

# Step 7: signup, navigation and role-specific website controls

Result: PASS

The source is ready for coordinated deployment; the live website remains on its current image.

## Implemented behavior

- Public Customer signup, password confirmation and normal sign-in; no public role selector.
- Explicit Admin/Staff/Customer navigation allowlists; legacy or unknown roles cannot open a workspace.
- Admin and Staff share menu/customer operations, cash sales, stock receipts, recipes, movements and insights.
- Staff feedback controls are limited to reading and adding business replies; preferences and moderation are absent.
- Customers manage their own purchase reviews and preferences through ownership-protected endpoints.
- Admins manage accounts and roles in place, reviews, business replies and customer preferences.
- The new GET /api/accounts is Admin-only and exposes no credentials or password hashes.
- Permission state is refreshed before navigation and writes; logout/expiry discard stale responses and drafts.
- Untrusted content is rendered as text; API validation inputs are not echoed in website errors.

## Verification

- Python unit/regression: 167 passed; 6 opt-in migration tests skipped.
- Real database API/setup: 30 passed.
- Website DOM interaction: 20 passed.
- Website forms using real MariaDB/MongoDB APIs: 7 passed.
- Total: 224 passed.

The DOM suites execute the shipped HTML and JavaScript. The real-API suite uses a separate local fixture with both DBMSs; it does not substitute fake endpoint responses. DOM testing does not verify browser layout.

Visual review was blocked: the browser host was unavailable and Computer Use denied Google Chrome access. Desktop/mobile layout and native dialog rendering remain unverified.

## Data preservation

- python unit and regression tests pass: PASS
- real database api and setup tests pass: PASS
- website dom interaction tests pass: PASS
- website forms against real mariadb mongodb pass: PASS
- live records and schema unchanged: PASS
- restored test records preserved after rollback: PASS
- account ids roles customer links preserved: PASS
- historical order account links preserved: PASS
- restored mongo documents indexes validators unchanged: PASS
- no broken test references: PASS
- owned preview databases and sql grant removed: PASS

## Remaining rollout work

The permanent initial Admin, live role migration and deployment remain pending. Account deactivation is not added by this UI step; it needs a separate backend/schema change before the full target policy can claim that capability.
No existing account is deleted or recreated to rename its role.


---

## Original file: docs/BACKEND_ROLE_PERMISSIONS.md

# Step 4: backend role enforcement

Backend role enforcement is implemented and deployed for Admin, Staff and
Customer. Signup, Admin setup, website controls and account activation are also
delivered. See ACCOUNT_ACTIVATION_AND_ROLLOUT.md and the final release evidence.

## Role checks

`app/roles.py` defines the canonical roles. Login and every authenticated request
reject unknown or unmigrated roles. The server loads the current role from the
account table on each request, so promotion/demotion applies to existing tokens.
The tokens carry account identity, not a caller-selected role.

| Backend operation | Allowed roles |
|---|---|
| Menu changes, customer operations, checkout, stock receipts/movements, recipes, SQL/MongoDB analytics | Admin, Staff |
| Shared menu/branch reads | All three signed-in roles |
| Orders, loyalty history, review reads | Admin/Staff: all; Customer: own records only |
| Create/edit/delete purchase reviews | Admin: verified purchase context; Customer: own verified purchases |
| Add a business reply | Admin, Staff |
| Edit/delete a business reply | Admin only |
| Own preference profile | Customer; Admin when linked to a customer record |
| List or manage any customer's preference profile | Admin only |
| Change an account's role | Admin only |

Staff cannot create, edit, delete, or moderate purchase reviews; cannot edit or
delete even their own business replies; and cannot read or change preference
profiles. These restrictions apply to direct HTTP requests, regardless of the
website's visible controls.

## Administrative endpoints

- `PUT /api/accounts/{account_id}/role`: for example, body `{"role":"staff"}`;
  the permitted values are `admin`, `staff`, and `customer`.
  Keeps the account ID, email, password hash, and customer link. It protects the
  last Admin and requires a linked customer before assigning the Customer role.
- `PUT /api/reviews/{order_id}` and `DELETE /api/reviews/{order_id}` now allow
  Admin review administration, while retaining Customer ownership restrictions.
- `PUT /api/reviews/{order_id}/replies/{reply_index}` and the corresponding
  `DELETE` endpoint are Admin-only. Reply indices are zero-based. The server
  checks the expected reply array before updating, returning `409` if it changed.
- `GET /api/profiles` lists profiles for Admin.
- `GET`, `PUT`, and `DELETE /api/profiles/{customer_id}` administer one customer's
  profile. The SQL customer must exist. Staff and Customer callers are rejected
  before MongoDB is accessed.

Review administration preserves purchase/customer identity and original author
references. New reviews and edits record the acting account ID. Editing a
business reply retains its original `manager_user_id`; that historical field is
not renamed or reassigned.

## Supporting schema and seed updates

The application model and regenerated SQL schema use the new role values. The
demo operational accounts retain their existing email addresses but seed as
Staff. Seeded sales and stock receipts look up the actual account ID, so an
initial Admin created beforehand will not be overwritten or accidentally used
as the historical cashier. Repeated demo seeding remains supported.

## Validation

- 84 unit/regression tests passed; 6 opt-in migration integration tests were
  skipped in that run (their separate step 3 rehearsal already passed).
- 8 additional direct API tests passed against the real migrated MariaDB copy
  and isolated MongoDB fixture databases.
- Tests cover all three role logins, operational permissions, forbidden requests,
  review/profile ownership and administration, account role changes, existing
  token behavior, last-Admin protection, and seed identity preservation.
- SQL integration changes were rolled back. Only freshly created, uniquely
  named MongoDB fixture databases were removed. Restored test records, IDs, and
  historical references were preserved; live records and schemas were unchanged.

The recorded result is `evidence/backend-permissions-step4.md`.

## Remaining agreed steps

Public Customer-only signup, protected privileged-account creation, repeatable
initial Admin setup, and website navigation/forms remain to be implemented.
No persistent initial Admin has been created by this step. Do not rebuild the
live app with these backend changes until the live account-role migration and
the remaining setup/UI changes are ready together.

Implementation references: [FastAPI dependencies and permissions](https://fastapi.tiangolo.com/advanced/security/oauth2-scopes/),
[SQLAlchemy external test transactions](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html),
and [MongoDB conditional atomic updates](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/).


---

## Original file: docs/WEBSITE_ROLE_CONTROLS.md

# Step 7: signup and role-specific website controls

The website supports Admin, Staff and Customer and is deployed with the
coordinated role/account activation upgrade. See ACCOUNT_ACTIVATION_AND_ROLLOUT.md
and the final release evidence for the current rollout status.

## Sign-in and public signup

The signed-out screen offers sign-in or **Create a customer account**. Public
signup accepts name, email and a confirmed password of 12-128 characters. There
is no role selector. The browser sends only the three fields accepted by the
customer-only backend and returns to sign-in after creation.

Admin/Staff creation belongs to the Admin Accounts screen. Passwords and tokens
are never placed in local storage, session storage, URL query strings or a
prefilled demo form. Refresh requires sign-in. Credential forms use POST even
when JavaScript is unavailable, to avoid default GET submission of passwords.

## Navigation and actions

| Area | Admin | Staff | Customer |
|---|---|---|---|
| Menu | Read, add, edit, mark unavailable, delete unused items | Same | Read |
| Orders | Read all and complete cash sales | Same | Own purchases |
| Stock, recipes and movements | Read and receive ingredients | Same | Hidden |
| Customer records | Read, add and edit operational records | Same | Hidden |
| Points history | All | All | Own |
| Sales and feedback insights | Available | Available | Hidden |
| Feedback | Create/edit/delete reviews for valid purchases; reply and manage replies | Read and add business replies only | Own purchase reviews and their replies |
| Preferences | Read, create, edit and delete customer profiles | Hidden | Read and save own preferences |
| Accounts | List safe account fields, create Staff/Admin, change roles | Hidden | Hidden |

Staff have no review submission, review edit/delete, reply edit/delete or
preference controls. This includes their own business replies. Customers receive
only their owned reviews, orders and points history from the backend.

Action forms appear above long tables. Form labels, password autocomplete,
keyboard focus indicators, live status messages, a confirmation dialog and a
single-column narrow-screen layout are included. User-provided text is inserted
with DOM text APIs instead of HTML.

The menu delete action explains that historically referenced items must be marked
unavailable. Role changes update the existing account ID; no account deletion or
recreation is used. Customers cannot be assigned to accounts without a customer
link, and the backend rejects demotion of the last Admin.

## Permission refresh and session state

The browser reads `/api/auth/me` before navigation and protected submissions. It
applies explicit allowlists for the three supported roles, hides and clears
obsolete controls when the stored role changes, and rejects unknown roles.

Logout and expired sessions clear results, passwords, form drafts, pending
checkout keys and the in-memory token. Session and navigation versions prevent
late responses from an old session/view from restoring private data or replacing
the current screen. API validation errors display messages without echoing
submitted values.

These controls improve the interface; they do not grant authorization. Direct
API requests remain subject to backend roles, ownership, current stored account
state and business validation. A new Admin-only `GET /api/accounts` supports the
account table; it returns only ID, email, role and customer ID, never a password
or password hash.

## Verification and repeatable tests

The verification report is
[evidence/website-controls-step7.md](../evidence/website-controls-step7.md).

Run the existing Python tests with the installed application dependencies.
`tests/test_account_listing.py` checks safe account fields and direct
unauthorized requests. The existing real MariaDB/MongoDB permission suite also
checks account listing.

For DOM interaction tests, use Node.js 22 or newer (verified with 26.3.0):

```powershell
cd tests/ui
npm ci
npm test
```

The pinned jsdom dependency is for testing only. The running application has no
Node dependency. The tests execute the actual shipped HTML/JavaScript and drive
the forms/events, including forged controls, session expiry, role changes,
stale responses, password mismatch, safe rendering and cash-sale retry keys.
jsdom does not verify CSS layout or native dialog rendering.

`tests/ui/real-api.test.mjs` repeats critical form flows against real HTTP
endpoints backed by both MariaDB and MongoDB. It requires
`RUN_UI_INTEGRATION=1`, `UI_TEST_BASE_URL=http://127.0.0.1:8097` and the
disposable preview created by `tests/ui/serve_fixture.py`. The fixture refuses
live database names and requires its SQL and Mongo database names to match
`hawkerflow_ui_<32 hex characters>_test`. The suite checks its fixture marker
and verifies that the served JavaScript matches the tested source before writes.

The verification used a separate preview container, an explicitly created SQL
database and a matching Mongo database. All temporary preview resources and the
scoped SQL grant were removed afterward. The live and restored test data were
compared before and after the automated suites.

## Verification limits and remaining work

The browser access host was unavailable, and Computer Use denied Chrome access
with "Computer Use was not approved to use Google Chrome." Visual desktop/mobile
layout and native dialog checks therefore remain unverified. The automated DOM
and real API tests are separate evidence and do not replace that visual check.

Account deactivation/reactivation and the coordinated release have since been
implemented in [ACCOUNT_ACTIVATION_AND_ROLLOUT.md](ACCOUNT_ACTIVATION_AND_ROLLOUT.md).
The original Step 7 evidence records the earlier UI-only verification; consult
the final release evidence for the delivered activation controls and rollout.


---

## Original file: docs/ROLE_MIGRATION.md

# Role migration 001: test rehearsal

This document records the historical Step 3 test rehearsal. The full upgrade is
now delivered through migration 002 and the coordinated release described in
ACCOUNT_ACTIVATION_AND_ROLLOUT.md. The standalone migration 001 CLI below remains
test-only; do not use it as the live rollout entry point.

## Mapping and preserved identities

- `manager` becomes `staff` on the same account row.
- `cashier` becomes `staff` on the same account row.
- `customer` remains `customer`.
- Account IDs, emails, password hashes, customer links, historical orders, stock
  receipts, and MongoDB review/reply references must remain intact.
- No existing operational account is promoted to Admin. Initial Admin setup is
  a separate later implementation step.

The final `users.ck_user_role` constraint allows `admin`, `staff`, and `customer`.
This is a database-role migration, not proof that the new roles can already sign
in and use the application with their final permissions.

## Migration behavior

The migration is `database/migrations/001_admin_staff_customer.py`. It requires
an explicit `ROLE_MIGRATION_DATABASE_URL`; it never defaults to the live
application URL. This rehearsal release refuses database names that do not end
in `_test` and refuses database engines other than MariaDB.

It validates the existing roles and constraint, obtains a migration lock, then:

1. Replaces the role check with a temporary check allowing both old and new roles.
2. Updates the two legacy roles to `staff`, preserving every account row.
3. Replaces the temporary check with the final three-role check.
4. Checks that only the intended account role values changed.

Each constraint replacement uses a single `ALTER TABLE` statement. MariaDB DDL
commits implicitly, so the whole sequence cannot be rolled back as one
transaction. The phases support rerunning after an interruption. A completed
migration is a no-op on repeat runs.

There is no automatic downgrade: combining Manager and Cashier into Staff loses
the distinction between their old roles. Recovery must use the original
per-account snapshot or a verified backup, rather than guessing which Staff
accounts used to be Managers.

## Running the test rehearsal

Use the restored database `hawkerflow_restore_20261030_165503_test` and the
project's installed SQLAlchemy/PyMySQL dependencies. Set
`ROLE_MIGRATION_DATABASE_URL` to its connection URL, then run the migration
script with Python. It can run without importing the old application's models.

For the automated rehearsal, set `RUN_ROLE_MIGRATION_INTEGRATION=1` and run
`tests/test_role_migration.py` with Python or the project test runner. The script
checks target safety, allowed and rejected roles, unchanged account fields,
historical order/receipt preservation, absence of an implicit Admin, and
repeatability. The two target-guard tests run without a database; the integration
tests are skipped unless explicitly enabled.

After the rehearsal, compare all SQL tables, both reporting views, all MongoDB
collections, indexes, validators, and purchase/account references against the
pre-migration snapshot. Only the SQL user-role values and role check should differ.
Record the outcome and retained account IDs before moving to backend permissions.

## Later application upgrade

Update the model/generated schema, backend role checks, customer-only signup,
initial Admin setup, seeds, fixtures, and website controls together before
applying the migration to live data. Staff review permissions are read/reply
only; Staff have no preference-profile permissions. Admin owns cross-customer
review/profile administration. Customers retain their own self-service access.

Reference: [MariaDB ALTER TABLE](https://mariadb.com/docs/server/reference/sql-statements/data-definition/alter/alter-table)
and [implicit commits](https://mariadb.com/docs/server/reference/sql-statements/transactions/sql-statements-that-cause-an-implicit-commit).


---

## Original file: docs/VERIFICATION.md

# Starter verification record

Verified on 30 October 2026 using Python 3.12 in an isolated local environment.

| Check | Result |
|---|---|
| Automated local/domain/API suite | 22 passed |
| Real MariaDB/MongoDB integration tests | 2 skipped; services not available in this environment |
| Fresh SQL schema and view construction | Passed on SQLite preview |
| Seed command, run twice | Stable: 5 branches, 50 customers, 20 menu items, 15 ingredients, 200 orders |
| Stock ledger reconciliation | All 75 branch/ingredient balances equal their summed movements |
| Seeded application smoke check | Login, HTML/JS assets and eight SQL data/report endpoints returned successfully |
| Benchmark findings | Not run; no timings are claimed |

The local suite produced one dependency deprecation warning about the TestClient HTTP transport. It did not affect the passing tests. The pinned requirements record the dependency versions used.

These results validate a working starting point. They are not evidence that MariaDB locking, MongoDB validators or Docker startup have already been exercised. Run and retain the actual integration checks on your laptop as described in TESTING.md. The final UI, real data import and team-specific extensions are listed in BACKLOG.md.
