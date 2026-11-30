# Phase 7B.1: browser sessions and demonstration data

## Authentication design

The frontend previously held its two-hour JWT only in a JavaScript variable, so a reload always lost authentication. A browser login now requests an HTTP-only session cookie. The frontend never stores the JWT in localStorage or sessionStorage and never reads the browser login token. Existing bearer-token API clients remain supported. On load, `/api/auth/me` validates the cookie before opening a workspace; a 401 keeps the login screen. Every protected API request still resolves the account from MariaDB, checks `active`, role, customer link, expiry and `session_version`. A forbidden operation remains 403. Login credentials stay in the JSON request body, not the URL.

The cookie has `SameSite=Strict`, path `/api`, a two-hour maximum age, and `Secure` when `APP_ENV=production`. Cookie-authenticated mutations require an `Origin` matching the request host and scheme; bearer clients are unaffected. The production Nginx template forwards `Host` and `X-Forwarded-Proto`, and Compose exposes the backend on VPS loopback only. The application does not enable cross-origin credentialed requests. Production must serve HTTPS before browser login: a Secure cookie is intentionally not sent over HTTP. A successful `/api/auth/logout` increments the account's `session_version`, invalidating all its existing cookie and bearer tokens. Other tabs receive a same-origin `BroadcastChannel` logout notice, and any later protected request also detects revocation. If the service is unavailable during logout, the page clears its local view but reports that revocation could not be confirmed; the server cannot revoke an offline request. Do not infer revocation from the UI alone in that case.

API clients using the original login response without `X-HawkerFlow-Browser-Session: 1` continue to receive a bearer token and no cookie. Browser login sends that header, receives a cookie and no bearer token in its response body. Cookie protection does not replace content-security and XSS controls; review any future use of untrusted HTML.

### Manual real-browser verification

Use a disposable test account or isolated test database for logout checks because revocation increments `users.session_version`. In Chrome or Edge DevTools, verify the following without recording tokens or passwords in screenshots:

1. Sign in as each role. Confirm the browser login response sets `HttpOnly`, `SameSite=Strict`, path `/api`; in production HTTPS also confirm `Secure`. Confirm the response body has no `access_token` and browser storage contains no JWT.
2. Open a permitted protected view, refresh, and navigate to another protected view. The role-specific workspace remains visible after `/api/auth/me` succeeds.
3. Open the site in a second tab. It restores the same role. Sign out in one tab; both tabs return to login, and a subsequent `/api/auth/me` returns 401. A previously captured test bearer token is also rejected.
4. Sign in again, then use a disposable test account to expire/revoke its session in the test database. Refresh: login appears. Check that Admin-only, Staff-only and Customer-own resources still return 403/404 as appropriate for other roles.
5. In a production-like HTTPS environment, inspect the reverse-proxy request headers and cookie flags. Send a cross-origin cookie-authenticated POST in a test environment; it must return 403. Confirm credentials and JWTs are absent from URLs and application logs.

Automated UI tests model browser reload and tab creation; they are not a substitute for the manual browser check after deployment. The local app container was recreated from the rebuilt image during Phase 7B.1.

## Customer dataset reconciliation

The older Git history created `Customer 1` through `Customer 50` (`f017b2b`). Commit `9fc620f` added 50 consistent fictional Singaporean names and a legacy refresh routine; the present seed uses those names. Git updates source files but does not migrate already populated Docker volumes. The documented `refresh-demo-data` command recognises numbered names, but also changes other demonstration labels and review wording. For the narrower request, `scripts/reconcile_demo_customer_names.py` previews name-only changes by default. `--apply` changes a row only when its ID, numbered placeholder name and original seed email all match. It is idempotent and leaves custom names, IDs, email identities, points, orders, ledgers, reviews and profiles untouched. **The local 50-name update was approved and applied on 2026-11-26**, after the original Phase 7B.1 report. Verification is in `evidence/CUSTOMER_NAME_RECONCILIATION.md`.

Read-only preview from the repository root:

```powershell
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_names
```

Do not run it separately against independent team volumes expecting their points balances to match. The local preview found 50 eligible rows and zero non-seed names skipped; the approved first application updated 50 and the second application updated zero. This does not prove the teammate's exact customer or loyalty data. The seed's deterministic order generation and later purchases or corrections can produce different balances in independent volumes. If exact teammate balances are intended for production, obtain a read-only export of customer ID, fictional name and points **plus the corresponding orders, loyalty_transactions and loyalty_adjustments**, with timestamps and source backup fingerprint. Compare by ID and ledger reconciliation before proposing any migration. Do not copy point values alone.

## Shared production database

GitHub synchronises code and tracked files; Docker named volumes hold MariaDB/MongoDB records outside Git. Two laptops therefore have independent database histories even at the same commit. The planned VPS gives all users one centrally hosted FastAPI application with one MariaDB persistent volume and the verified MongoDB Atlas database. Browsers connect to that application, not to each laptop's databases. This is a single-authority deployment, with no automatic bidirectional local/Atlas synchronisation. A final quiesced backup, selected authoritative data source and Atlas difference audit are still required before cutover.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `9fc620f` | `ded13977aeec8bb519c103d7be664f85c0b7b046` |
| `f017b2b` | `aa68aa7eedd5f7979381d396b06fc29fb700ee57` |
