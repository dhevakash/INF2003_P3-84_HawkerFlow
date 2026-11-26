# Phase 7A production deployment readiness verification

Date: 2026-11-26 (Asia/Singapore). Scope: local preparation only. No production deployment, operational database connection, record mutation, server tuning, benchmark, commit or push occurred.

## Completed deliverables

- Separate `compose.production.yaml` for FastAPI and persistent MariaDB with no local MongoDB service. MariaDB has no published port; the app binds host loopback only. Docker health uses the new readiness route.
- `Dockerfile.production` with non-root runtime user and a limited application/migration copy. Mounted production secret files, plus `deployment/create_production_secrets.py` for non-overwriting generation of MariaDB and JWT secrets. The Atlas URI is supplied separately.
- Production configuration guards in `app/config.py`: required secret files, strong JWT key, Atlas SRV URI and verified TLS options. FastAPI interactive docs are disabled in production. Demo-data CLI commands are blocked in production.
- `/api/ready` returns HTTP 503 when SQL or MongoDB is unavailable; `/api/health` retains its legacy HTTP 200/status-body contract.
- `deployment/nginx/hawkerflow.conf.template` with loopback proxying, forwarding-header replacement, login rate limit and public health-route hiding. `docs/PRODUCTION_DEPLOYMENT_READINESS.md` records audit findings, setup procedure, security decisions, deployment gates and rollback limits.

## Actual verification results

| Check | Method | Result |
| --- | --- | --- |
| Phase 7A route, secret and demo-command tests | Dockerized `python -m pytest tests/test_readiness.py tests/test_production_security.py -q` | **12 passed**, one Starlette/httpx deprecation warning, 2.19 s. Both database-failure cases returned 503; the legacy health route remained 200. |
| Broader non-integration regression suite | Dockerized `python -m pytest -m "not integration" -q` | **435 passed, 6 skipped, 56 deselected**, one Starlette/httpx deprecation warning, 116.27 s. This run preceded addition of the four demo-command guard cases; those passed in the targeted run above. |
| Production Compose validation | `docker compose -f compose.production.yaml config --quiet` with four isolated disposable secret-file fixtures | **Passed**; fixtures were removed. No real credential was printed or copied. |
| Production image build | `docker build -f Dockerfile.production -t hawkerflow:phase7a-check .` | **Passed**. |
| Image contents/user | Disposable container inspection | UID **1000**; no `/code/.env`, `/code/secrets` or `/code/evidence` paths in image. |
| Nginx syntax | `nginx:alpine nginx -t` against the template with an example domain | **Passed**. No certificate or live domain was used. |
| Whitespace | `git diff --check` | **Passed**; Git emitted only existing Windows line-ending notices. |

The first host-Python test attempt could not import `jwt` because host dependencies are incomplete. Verification was repeated in the project Docker image with its locked dependencies; results above are from that successful environment.

## Preservation, limitations and approval status

No Compose services or operational databases were started for this phase. The test database fixtures were disposable SQLite files inside temporary test environments; Compose configuration secrets were isolated fixtures and removed. Existing MariaDB/MongoDB volumes, accounts, orders, reviews and Atlas records were not accessed or changed. There is therefore no fresh count/fingerprint claim for operational data in Phase 7A.

VPS firewall, DNS, Atlas allowlist from the VPS, actual certificate issuance, account password rotation, backup/restore, migration state and end-to-end HTTPS behavior remain deployment-stage checks. The Nginx rate limit is IP-based and does not address distributed abuse. The existing `compose.yaml` contains known local-only demo credentials and must never be used for public deployment. Atlas/local MongoDB data does not synchronize automatically.

**Ready for review and approval of the preparation only.** Production deployment and data cutover have not begun.
