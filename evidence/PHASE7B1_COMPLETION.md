# Phase 7B.1 completion and verification

Completed 2026-11-26 (Asia/Singapore). Ready for review of the code and proposed data reconciliation; no cloud resources were provisioned, no operational customer names or balances were changed, and no commit or push was made.

## Root cause and resolution

BUG-001 came from `app/static/app.js`: the JWT was held only in memory and the opening code never restored an authenticated principal. The two-hour JWT, role checks and MariaDB `session_version` validation already existed in `app/auth.py`. Browser login now uses an HTTP-only, strict same-site cookie. The frontend calls `/api/auth/me` on load, validates role and customer data, and clears state on 401. Explicit logout calls a server endpoint that increments `session_version` and clears the cookie; other tabs receive a logout notice. Bearer API clients remain compatible. Cookie-authenticated writes require a same-origin `Origin` header. Production HTTPS uses a `Secure` cookie; the existing Nginx template forwards Host and scheme, and the backend remains loopback-only.

DATA-001 came from independent, persistent databases: the current volume was populated when the old seed generated numbered names. Git commit `9fc620f` later added fictional names, but pulling code did not alter the volume. Current source seeding uses the names; the older refresh command also changes unrelated demonstration content. A dry-run-by-default name-only script was added. The live read-only preview found **50 eligible** numbered customers and **zero** non-seed names to skip. It did **not** update them. The teammate's exact balances and full dataset are unavailable; the proposal and required ledger export are in `docs/PHASE7B1_PREDEPLOYMENT.md`.
`git fetch origin main` confirmed the working branch and remote `origin/main` both point to `102b408`; there were no newer remote customer-seed changes to inspect at verification time.

DATA-002 is documented there: GitHub does not synchronise Docker volumes. The planned single VPS application, MariaDB volume and Atlas database provide one operational source for all users after a controlled cutover, without bidirectional synchronization.

## Files in this task

| File | Change |
| --- | --- |
| `app/auth.py` | Cookie fallback to existing JWT validation; bearer remains first choice. |
| `app/routes.py` | Browser cookie login and server-revoking logout. |
| `app/main.py` | Origin guard for cookie-authenticated mutations. |
| `app/static/app.js` | Cookie-based browser session, startup restoration, tab logout notification. |
| `tests/ui/helpers.mjs` | Models an initially signed-out browser session in UI tests. |
| `tests/test_auth_persistence.py`, `tests/ui/auth-persistence.test.mjs` | Regression coverage. |
| `scripts/reconcile_demo_customer_names.py`, `tests/test_customer_name_reconciliation.py` | Name-only dry run and isolated idempotency test. |
| `scripts/verify_phase7b1_preservation.py` | Reproducible fingerprint comparison. |
| `README.md`, `docs/PHASE7B1_PREDEPLOYMENT.md` | Session, dataset and deployment guidance. |
| `evidence/phase7b1_source_after.json`, `evidence/phase7b1_preservation.json` | Read-only operational data audit and comparison. |

The repository already had many uncommitted changes from approved earlier phases. No unrelated source files were edited for this task.

## Actual tests and preservation evidence

Commands and observed results:

```powershell
docker compose build app
docker compose run --rm --no-deps app python -m pytest -q tests/test_auth_persistence.py tests/test_customer_name_reconciliation.py tests/test_api.py tests/test_account_activation.py tests/test_demo_data.py tests/test_production_security.py
cd tests/ui
node --test auth-persistence.test.mjs workspace.test.mjs recipes.test.mjs loyalty.test.mjs accounts.test.mjs signup.test.mjs stock-planning.test.mjs experience.test.mjs checkout.test.mjs insights.test.mjs navigation.test.mjs reporting.test.mjs
```

The final backend run passed **51/51** tests, with one upstream Starlette/httpx deprecation warning. The final UI run passed **99/99** tests. Backend coverage includes cookie flags, role enforcement, 401 expiry, same-origin mutations, logout revocation of both cookie and prior bearer token, production Secure flag and name-only idempotency. UI coverage includes reload, new-tab restoration, logout and existing workflows. Earlier intermediate test failures exposed a startup/login race and an isolated test-transaction error; both were corrected before the final passing runs. Tests used temporary SQLite fixtures and mocked browser requests, not operational transaction writes.

The Phase 7B final operational snapshot was captured at **2026-11-25 19:00:46 UTC**. A new read-only snapshot was captured after restarting only the local app container at **2026-11-26 02:40:07 UTC** with:

```powershell
docker compose run --rm --no-deps -v "${PWD}/evidence:/code/evidence" app python -m scripts.phase7b_snapshot --output evidence/phase7b1_source_after.json
python scripts/verify_phase7b1_preservation.py evidence/phase7b_source_final.json evidence/phase7b1_source_after.json evidence/phase7b1_preservation.json
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_names
```

The comparison passed: complete-record fingerprints match for **all 14 MariaDB tables** and **all three MongoDB collections**. MongoDB counts remain 40 reviews, 50 profiles and 1,000 Yelp external examples. The SQL customers table remains at 50 records. The raw snapshot and compact result contain hashes, schema metadata and counts, not names, passwords or review text. The `--apply` flag was not used. The rebuilt local app returned HTTP 200 from `/api/ready` with both databases connected.

## Remaining limitations and approval status

Manual Chrome/Edge testing on the rebuilt app and HTTPS VPS is still required; the procedure is in `docs/PHASE7B1_PREDEPLOYMENT.md`. The local app container was recreated from the new image and its readiness check passed; MariaDB and MongoDB were not recreated. A logout request made while the service is unavailable cannot guarantee server-side revocation; the UI reports this condition. The cookie expires after two hours and requires sign-in again. The teammate's dataset has not been exported or compared at ledger level. Production must still choose and verify the authoritative data source, rotate inherited demonstration credentials, obtain TLS and perform cutover checks.

**Ready for approval of the authentication fix and reconciliation proposal.** Operational customer-name changes require separate approval. Production deployment has not begun.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `102b408` | `f907c5180704b739c132f1e1b3acbcbdb08f91eb` |
| `9fc620f` | `ded13977aeec8bb519c103d7be664f85c0b7b046` |
