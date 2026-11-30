# Phase 7E: secure public release verification

Completed **2026-11-29**. Public team website: **https://3.27.224.75/**. Ready for team testing and presentation use within the limitations below. No domain, subscription, additional AWS resource, cloud account upgrade or heavy benchmark was purchased/run. Local application remains stopped; all original volumes and backups remain intact.

## 1. GitHub release

Task 1 was committed and pushed **before** HTTPS work continued:

- Repository: `dhevakash/INF2003_P3-84_HawkerFlow`, shared branch `main`.
- Commit: **`0bf40aa145bc9bdd49dd23c5faccce9c2e3fd34c`**, `feat: consolidate verified database evidence and ARM64 production readiness`.
- Remote branch hash matched the local commit. There were no incoming teammate commits; no force-push, reset, history rewrite or contribution overwrite occurred.
- 32 reviewed files changed. The complete 379-file Git index was scanned, with no secret findings or missing curated links. Four production-secret file values were compared in memory against staged blobs without plaintext files/logging; no match occurred. Local runtime secrets were also checked by the existing audit.
- All eight editable/exported diagrams, eight performance chart pairs, 2,460 measurement-layer observations, 82 statistical rows, 1,000 Yelp source rows and 50 unique fictional name-based seed emails were present and verified against original evidence hashes. No benchmark was rerun.

Subsequent Phase 7E source/configuration and sanitized evidence accompany this report in the follow-up release commit. Its staged contents passed a second complete index audit, plus an in-memory comparison against **60 secret values**, including all 54 rotated passwords and runtime/Atlas secrets, with zero matches. See `phase7e_release_security.json`. Private keys, Atlas URI/password, JWT/database secrets, backup archives, credential files, personal account details and raw database snapshots remain excluded. Known public local/test defaults remain explicitly local-only; production uses different secrets/passwords.

A final published-byte audit caught one Windows CRLF/LF checksum mismatch in the public API JSON. The file was normalized to Git's required LF format and the summary hashes regenerated; parsed test results were verified unchanged. A follow-up packaging commit preserves history, and future public evidence writes explicitly use LF.

## 2. Certificate and public entry point

Selected publicly trusted **Let’s Encrypt IP certificate**, avoiding a domain purchase and DNS dependency. Official current guidance confirms IP support and the required short-lived profile; Certbot **5.10.0** supports webroot issuance. Issuance used a separate staging configuration first, then production, without disabling TLS validation. The Nginx installer was not used for IP certificate installation. Sources and alternatives are documented in the [runbook](../docs/PHASE7E_SECURE_PUBLIC_RELEASE.md).

| Certificate/security item | Actual result |
| --- | --- |
| IP SAN | `3.27.224.75` |
| Issuer | Let's Encrypt YE2 |
| Validity | `2026-11-29 05:51:31 UTC` through **`2026-12-05 21:51:30 UTC`** |
| SHA-256 certificate fingerprint | `01:8A:BC:8D:E8:63:15:9D:B7:98:DB:21:06:AA:A5:45:1D:39:19:03:94:4D:D2:57:78:BE:A1:6C:6F:EC:22:97` |
| Renewal | Enabled systemd timer: 00/06/12/18 UTC plus up to 15 minutes jitter |
| Renewal rehearsal | Simulated renewal and Nginx deploy hook succeeded; later normal service check exited 0 |
| Certificate key | Root-owned, 0600; contents never printed/copied into Git |
| Public HTTP | 301 redirect to HTTPS, except HTTP-01 challenge path |
| Public HTTPS | Trusted TLS, application 200; Chrome reports “Connection is secure” |
| Public diagnostics/docs | `/api/ready`, `/api/health`, `/docs`, `/redoc`, `/openapi.json`: 404 |
| Direct ports | 8080/3306/27017 not reachable externally from the test client |
| SSH | Existing restricted source/key access preserved; password/keyboard-interactive login disabled |

Nginx overwrites forwarding headers and retains request-size/security headers and login throttling. Actual invalid-login requests produced HTTP 429. Cookies remain **Secure, HttpOnly, SameSite=strict, path `/api`**; cookie responses contain no bearer token. Cross-origin logout was rejected and did not end the session; correct-origin logout cleared cookies and invalidated the old token. Both databases report connected through the private production readiness endpoint.

## 3. Account security and data preservation

**54/54 imported accounts rotated** to unique 192-bit random passwords with PBKDF2-HMAC-SHA256, 600,000 iterations and independent random salts. All new hashes were verified; **54/54 pre-rotation tokens rejected**. Names, emails, roles, IDs, active flags and customer links remain unchanged. After all explicit test logouts, 51 accounts have session versions incremented by one and three designated accounts by three; those are intentional security changes.

The owner-restricted local credential file is `secrets/production_demo_credentials.json`; open it locally in Notepad and distribute only designated account entries privately. No credential value is in this report or the evidence package. Windows ACL inheritance is disabled and the file matches the restricted server copy. An encrypted off-host backup includes the four runtime secrets and rotated credential file. Password-manager save prompts were declined during browser testing.

| Preserved data | Verified result |
| --- | --- |
| MariaDB | 14 tables, two views, **1,630 rows** |
| Historical purchases | 200 orders and 200 order lines unchanged |
| Loyalty | Customer balances, 200 loyalty transactions and one adjustment unchanged |
| Customer identities | All 50 reconciled fictional names and linked name-based emails unchanged |
| Other SQL data/schema | All 13 non-auth tables' content/schema/index/constraint/auto-increment metadata unchanged; users schema and protected fields unchanged |
| MongoDB Atlas | 40 reviews, 50 profiles, 1,000 Yelp examples; full BSON-aware fingerprints, validators and indexes unchanged |
| Cross-database references | Zero invalid review/order/customer/branch or profile/customer links |
| Local fallback | SQL and MongoDB content/metadata match pre-deployment snapshots; local app stopped |
| Disposable SQL fixtures | Exact UUID schema removed; original application grants restored |
| Container restart | SQL and MongoDB before/after snapshots equal; private readiness returned 200 |

No fake cash sale was committed to the operational database. API ordering/inventory/loyalty write tests used a dedicated MariaDB schema and fixtures. The reused MongoDB verifier briefly created/removed a review/reply and unique fixture collection; final fingerprints and collection sets confirm cleanup.

New encrypted recovery material, excluded from Git:

| Archive | Bytes | SHA-256 |
| --- | ---: | --- |
| Current runtime secrets/credentials | 20,532 | `9af863ad056c8aef53637af4660b923a485211c8205a5265431ab94b5af76200` |
| Fresh production SQL after rotation | 133,172 | `b437e44e6dc44e63eec21ae0520d3d559a0129e0419931824ff9ae12583ff53d` |

Both AES-GCM authenticated roundtrips and deliberate tamper rejection passed. The recovery key remains off the VPS. Original archives were not overwritten. The existing MongoDB BSON archive corresponds to the still-unchanged release data; later writes require fresh backups.

## 4. Actual tests and resource observations

| Layer/scope | Actual result | Evidence |
| --- | --- | --- |
| Public HTTPS/API/cookies/permissions/rate limiting | **72 checks passed** | `phase7e_public_api.json` |
| Existing private general SQL/API checks | **25 checks passed** | `phase7e_api_checks.json` (local raw evidence) |
| Existing Atlas analytics/ownership/reversible CRUD | **59 checks passed** | `phase7e_atlas_api_checks.json` (local raw evidence) |
| Isolated API processing + real MariaDB writes | **25 checks passed** | `phase7e_sql_fixture.json` |
| Real Google Chrome UI | **16 checks passed** | `phase7e_browser_checks.json` and actual PNG screenshots |
| Targeted UI regression | **3 tests passed** | `phase7e_ui_tests.txt` |
| Full release preservation | **8 assertions passed** | `phase7e_preservation.json` |
| Controlled application restart | Passed | `phase7e_restart_verification.json` |
| Offline consolidation/static/document checks | **23 checks passed** | `phase7e_release_evidence.json` |

These are functional assertions/test cases, not independent performance observations or a load test. The 25 isolated write checks verify checkout atomic effects, retry idempotency, stock deductions/replenishment, earning/redemption, loyalty correction, receipts, analytics and roles in the production image against real MariaDB. They do not claim a public production cash-sale write. Public read checks cover menu/orders/loyalty/stock/forecast/sales/feedback/Yelp and all roles. Existing Atlas checks cover reviews, replies, preferences, sentiment, confusion matrix, theme filters and purchase ownership. Native Chrome verifies all three logins and refresh persistence, customer cross-tab persistence/logout, reconciled customer management and rendered feedback/Yelp analytics.

At `07:07:55 UTC`, Docker reported app **66.79 MiB / 512 MiB, 0.31% CPU** and MariaDB **95.96 MiB / 768 MiB, 0.01% CPU**. Both containers were healthy, with no OOM kills or automatic restarts; one controlled app restart was verified separately. Host inspection at `07:11:57 UTC` found **1,221,431,296 bytes available RAM** and **25,025,892,352 bytes free disk**. These are point-in-time readings, not peaks or capacity guarantees. App log sample had zero ERROR/traceback lines; SQL retained container/aborted-connection warnings described below.

## 5. Compatibility fixes, discrepancies and limitations

- A public sign-in badge falsely claimed an outage because diagnostics are deliberately private. The badge is now omitted for generic JSON 404 diagnostics, with diagnostic fetches independent of auth initialisation. Actual 503 failures still show unavailability. Two targeted regression cases plus the existing authentication-persistence case passed; the corrected page was verified in Chrome. No diagnostic endpoint was exposed or interface redesigned.
- The first new badge regression failed because concurrent anonymous auth initialisation cancelled the diagnostic request. That failure led to the independent-request fix; the subsequent three-test run passed.
- Reusing the Phase 7D wrapper passed its 25+59 API checks but its final whole-database comparison failed against old password hashes. The approved security changes require a new preservation policy. Results were saved under Phase 7E names and historical Phase 7D files restored; the dedicated verifier confirms only password/session changes.
- The first new preservation comparison falsely rejected Mongo index keys because fresh Python tuples were compared directly with saved JSON lists. Canonical JSON normalisation fixed the representation mismatch without ignoring fields; all eight checks then passed. There was no MongoDB content difference.
- Windows Python's default trust store rejected the certificate chain as expired. Chrome, EC2 OpenSSL and Certifi public roots passed full validation. The exact local trust-chain cause remains undetermined; no insecure verification option or browser bypass was used.
- IP certificates expire quickly. Renewal was rehearsed, but unattended future renewals have not yet elapsed in this report. The timer/service must be monitored. No email/remote alerting, scheduled database backup service, HA/failover, security penetration test or production load test is claimed.
- This is a single 2 GiB VPS with limited resources. Historical SQL connection-abort warnings accumulated during short-lived verification processes, plus `io_uring`/`memory.pressure` restrictions; no runtime ERROR/traceback or unhealthy service was observed. Their full network cause was not established.
- SSH root key login remains configured as `without-password`; no root password login was enabled. AWS account-level SG/EBS settings remain only partially inspected, as in Phase 7D.
- Normal public IPv4 allocation may change on EC2 stop/start. No paid static address was allocated. A changed address requires a matching certificate, restricted Atlas entry and updated team URL. Local and production data remain independent and never synchronise automatically.
- The site is for synthetic-data university demonstrations; cash checkout is not a payment gateway. Teammate writes after this snapshot will legitimately change data and require new preservation/backup baselines.

## 6. Files, reproducibility and handover

Application change: `app/static/app.js` only, plus `tests/ui/private-health.test.mjs`. New Nginx file: `deployment/nginx/hawkerflow-ip.conf`. Deployment helpers under `deployment/ec2/` cover IP issuance/renewal, rotation, public activation, isolated SQL checks, release metadata, preservation and restart verification. New scripts cover approved account rotation, public checks, isolated SQL fixtures, preservation and encrypted production SQL backup. Existing runtime collector/secret-backup helper gained output selection/optional credential backup. No application dependency, database schema, analytics algorithm or ML model changed.

README, team setup, current status, production readiness and evidence index now distinguish the actual public release from historical preparation phases. The [operations runbook](../docs/PHASE7E_SECURE_PUBLIC_RELEASE.md) records executed commands, safe local credential retrieval, renewal checks, backup/recovery boundaries and safe stopping/removal procedures. Sanitized `phase7e_release_evidence.json` consolidates checks with source hashes; private snapshots/backups/logs are excluded from the presentation package.

Teammates obtain the current code using `git switch main`, `git pull --ff-only origin main`, then follow README for independent local setup. To use the central demonstration, open **https://3.27.224.75/** and use privately assigned credentials. Do not put passwords on slides or connect personal databases to production as a shortcut. Read the runbook before pausing/removing the deployment: container stop preserves volumes but does not stop EC2 billing; termination can irreversibly remove EBS data. No stop, termination, volume deletion or Atlas deletion was executed in Phase 7E.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `0bf40aa145bc9bdd49dd23c5faccce9c2e3fd34c` | `2c3c1540a69a395af9a5930ad1c3700edf20dca3` |
