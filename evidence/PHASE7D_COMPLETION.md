# Phase 7D: restricted AWS deployment completion

Completed 2026-11-29; evidence timestamps use UTC (Singapore UTC+08). **Ready for review. Public HTTPS launch remains gated by Phase 7E.** No purchase, extra infrastructure, commit, push, volume reset or heavy benchmark occurred.

## Deployed result

After the approved EC2 IP entry became Active, verified TLS 1.3 succeeded on all three Atlas nodes. Ping, authentication, reads and server compatibility passed. The account has one `readWrite` role on `hawkerflow_current` and no readWrite role on other databases. No certificate validation was disabled or unrestricted Atlas access introduced.

Installed available OS updates, official native Docker/Compose and host Nginx. Added a 1 GiB swap file on the existing disk and production-only resource limits. UFW defaults to deny inbound, permits SSH from the established administrator address, and permits HTTP/HTTPS. A temporary firewall rollback timer was cancelled only after a fresh SSH connection succeeded. SSH key permissions and access were preserved.

Transferred a strict 61-file package of current local sources, verified SHA-256 checksums, built natively on ARM64, restored MariaDB into a fresh persistent production volume and started FastAPI with the existing Atlas database. No MongoDB migration/synchronisation was needed: local and Atlas data and metadata already matched. No local MongoDB container runs on EC2.

Both containers are healthy. FastAPI binds only `127.0.0.1:8080`; MariaDB publishes no port. Public Nginx returns **503**, with no application proxy enabled. Secure authentication settings remain intact. The local development configuration still defaults to local MongoDB.

## Actual configuration

| Item | Observed value |
| --- | --- |
| Host | AWS EC2 t4g.small, Sydney `ap-southeast-2`, ARM64/aarch64 |
| OS / kernel | Ubuntu 24.04.5 LTS / `7.0.0-1018-aws` |
| CPU / RAM | 2 logical CPUs / Linux-visible 1,924,116,480 bytes |
| Root filesystem | 30,083,776,512 bytes total; 25,087,090,688 free at final host inspection |
| Available RAM / swap | 1,225,723,904 bytes available; swap total 1,073,737,728, free 1,073,160,192 bytes |
| Docker / Compose / Nginx | 29.10.1 / 5.8.1 / 1.24.0 Ubuntu |
| Python application / host | 3.12.16 / 3.12.3 |
| FastAPI / SQLAlchemy / PyMySQL | 0.162.0 / 2.0.55 / 1.2.3 |
| PyMongo / VADER / Uvicorn | 4.19.0 / 3.3.2 / 0.54.0 |
| MariaDB source / target | 11.4.13 / `11.4.14-MariaDB-ubu2404` |
| Atlas | `8.0.39-patch-a3d00565977`, existing Singapore free cluster |
| MariaDB allocation | 768 MiB RAM; 1,024 MiB RAM+swap; 0.75 CPU; 128 MiB buffer pool; 40 max connections |
| App allocation | 512 MiB RAM; 768 MiB RAM+swap; 0.75 CPU; one worker |
| Persistence | `hawkerflow_production_mariadb_production_data` |

The encrypted 30 GiB gp3 EBS, restricted AWS security group and required IMDSv2 settings were supplied by the user. This phase confirmed IMDSv2 requests, filesystem capacity and port reachability, not the full AWS account configuration. Image IDs/digests and point-in-time resource samples are in `phase7d_runtime.json`. Mutable image tags resolved to newer patches than earlier audits.

## Backups and preservation

Stopped only the local app to quiesce writes; existing local SQL/Mongo services and volumes remain intact. Fresh backups ran `2026-11-29T06:14:29.691209Z`–`06:14:30.373219Z`. SQL used a single-transaction logical dump; MongoDB used a gzip BSON archive. Equal before/after/final source snapshots support consistency while quiesced; this is not a distributed atomic backup mechanism.

| Private archive | Bytes | SHA-256 |
| --- | ---: | --- |
| `phase7b_mariadb_20261129T061429Z.sql` | 125,699 | `e6f9bf27b805519b62b3963259d555d12bb8763154a9da3d0cceebd40cef7253` |
| `phase7b_mongo_20261129T061429Z.archive.gz` | 98,907 | `6c8f806e708e218ddfab15d78e3aa4b84c1853fed33639168e5d0b5493d186b4` |
| Encrypted `phase7d_deployment_20261129T061429Z.hfenc` | 235,572 | `97c0d6f66b9e8b6ab871fb5e133cea87e42e9f9e7a0b77fd38d8ff901c41ad83` |
| Encrypted `phase7d_runtime_secrets_20261129.hfenc` | 10,292 | `6988a59ac9d4fc09ab4e06bb49a956c291018be7380810c5a51817b21f65b6a9` |

These are ignored, ACL-restricted local files, never report attachments. Both encrypted bundles have verified EC2 copies as well as local off-host copies. AES-256-GCM authenticated roundtrip and deliberate tamper rejection passed. The recovery key remains off the VPS; Windows ACL inheritance is disabled, with one explicit rule and no inherited rules. Retain a second secure recovery-key copy separately from archives. This one-off backup is not a scheduled backup service.

Only SQL was restored; the MongoDB archive remains a fallback, not an Atlas overwrite. The temporary plaintext server SQL transfer copy was removed after successful restoration and encrypted-copy checks; original local backups remain intact. Removal is not a claim of physical secure erasure on EBS.

| Preserved SQL table | Rows | Preserved SQL table | Rows |
| --- | ---: | --- | ---: |
| branch_stock | 75 | branches | 5 |
| customers | 50 | ingredients | 15 |
| loyalty_adjustments | 1 | loyalty_transactions | 200 |
| menu_items | 20 | order_lines | 200 |
| orders | 200 | recipe_components | 60 |
| stock_adjustments | 0 | stock_movements | 675 |
| stock_receipts | 75 | users | 54 |

**1,630 rows, 14 tables and two views** match before restoration, after restoration and after smoke tests: full content hashes, columns, PKs/FKs, unique/check constraints, indexes, storage engines, next auto-increment values and view definitions. All 50 reconciled fictional names and linked name-based customer/user email pairs match, including hashes of protected account fields. IDs, credentials, balances, histories and orders are preserved. No new reconciliation was applied.

MongoDB retains **40 reviews, 50 profiles and 1,000 external_examples** with matching BSON-aware content fingerprints, validators, validation settings and indexes. Only the three application collections remain after cleanup. Cross-database validation found **zero** invalid review/customer/order/branch links and **zero** invalid profile customer links. No local/Atlas difference required reconciliation.

## Actual verification

| Verification | Actual result / evidence |
| --- | --- |
| Atlas | 3/3 verified TLS 1.3; authenticated database access passed; `phase7d_atlas_network_probe_active.json`, `phase7d_atlas_authentication.json` |
| Native ARM64 image | `pip check` and greenlet/pydantic_core/PyMongo/SQLAlchemy imports passed; `phase7d_native_verification.json` |
| General SQL/API smoke | **25/25 passed**, `phase7d_api_checks.json` |
| Reused Atlas API/CRUD smoke | **59/59 passed**, `phase7d_atlas_api_checks.json` |
| Auth/security/readiness tests | **17 passed**, one Starlette TestClient deprecation warning, 4.75 s; `phase7d_targeted_tests.txt` |
| Saved evidence/static validation | `phase7d_verification.json`: SQL/Mongo preservation, transfer/backup checks, Python/Bash syntax and combined production Compose parsing |
| Public boundary | 22/80 reachable from this client; 443/8080/3306/27017 not reachable; public `/`, `/api/ready`, `/docs` return 503 |
| Runtime | Both services healthy; no OOM kills or restarts at observation |

The 84 application checks cover roles, invalid tokens, private readiness, disabled production API docs, sales/forecast reads, executable SQL views, temporary SQL CRUD, feedback/preferences/sentiment, Yelp confusion/theme filters, ownership rejection and MongoDB fixture/reply operations. The reused verifier briefly created/removed a review for an eligible existing purchase and created/dropped a unique fixture collection. SQL CRUD used only a connection-private temporary table. Final hashes verify cleanup; no fake orders or loyalty transactions were created. The 17 regression tests use temporary SQLite/mocked failures, not operational accounts.

At `06:39:07Z`, the app used **74.63 MiB / 512 MiB**, **0.29% CPU**; MariaDB used **91.99 MiB / 768 MiB**, **0.01% CPU**. These are single observations, not load benchmarks or capacity estimates. No app or SQL ERROR/traceback lines were found in the last 500 log lines. SQL had 12 warning lines: one `memory.pressure`, three `io_uring` and eight aborted connections with communication-packet read errors. The increases coincided with one-off verification process exits; this is an inference, not a proven network diagnosis. The collector now disposes its SQL pool before exiting. These warnings are retained as limitations; no raw log bodies, request bodies or tokens are included in evidence.

## Security, discrepancies and limitations

Runtime files are mode 0600 inside a mode-0700 private directory outside application sources. The app is unprivileged/read-only, drops capabilities and has no-new-privileges; logs are size-capped. Cookie code remains Secure, HttpOnly, SameSite=strict with path `/api`; the HTTPS-cookie regression passed. Inherited demonstration passwords remain unchanged and the public holding site proxies no login requests.

SSH password and keyboard-interactive login remain disabled. Existing `PermitRootLogin without-password` permits key-based root login if a key exists; it was not changed or weakened. Review root access in later hardening. The full AWS account/security-group configuration was not independently audited.

An initial build invocation consumed trailing script text delivered on SSH stdin, skipping subsequent verification commands. The helper now passes reviewed Bash as a quoted `bash -c` argument; native checks, restore and smoke tests were explicitly executed successfully afterwards. Windows console UTF-8 handling was also corrected. A final local snapshot initially stayed inside an ephemeral container and was repeated with the evidence folder mounted. Laptop-to-Atlas TLS failed; local/Atlas comparison therefore used the successfully authenticated EC2 connection and the saved local snapshot, with no TLS bypass.

No domain/certificate, public HTTPS browser test, renewal rehearsal or scheduled off-host backup has been configured yet. Demonstration-password rotation remains a Phase 7E gate. Local and production SQL are independent copies, and local MongoDB is an independent fallback; subsequent writes do not synchronise automatically. The laptop app is left stopped to avoid new divergence. Any later local demonstration writes require a new cutover comparison.

## Files and evidence generated

Added `compose.ec2.yaml`; deployment scripts in `deployment/ec2/` for Atlas preparation, server preparation, source extraction, native build/checks, restoration, smoke tests, runtime collection and transfer cleanup; scripts for encryption, encrypted runtime-secret backup, allowlisted packaging, SQL/API checks, public-boundary checks and saved-evidence verification. Updated the SSH helper and existing Atlas verifier's optional base URL. Updated README, production guide, evidence index, status and this report; added the [AWS runbook](../docs/PHASE7D_AWS_DEPLOYMENT.md). No application feature/schema change was introduced.

Sanitized local `evidence/phase7d_*.json` includes `source_before`, `source_after_backup`, `source_final`, `customers_before`, `customers_restored`, `restored`, `restore_verification`, `production_final`, `atlas_consistency`, `transfer_manifest`, `transfer_final`, `server_final`, `runtime`, `public_boundary`, `api_checks`, `atlas_api_checks` and `verification`. Most new raw JSON remains ignored by default; retain it locally and review before sharing. Backups, secret files and private keys must remain excluded.

## Phase 7E boundary

No remaining technical blocker prevents restricted Phase 7D operation. The next phase requires the chosen domain/DNS and approval to configure HTTPS, rotate/deactivate inherited demonstration credentials on the production copy, verify browser refresh/logout/roles over HTTPS, test Nginx throttling and certificate renewal, and schedule encrypted off-host backups/monitoring. Keep the holding site until those launch gates pass. Never delete the persistent volume as a repair shortcut.
