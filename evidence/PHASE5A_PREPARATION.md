# Phase 5A — Atlas connection preparation (historical snapshot)

The user subsequently configured an Atlas cluster. Current findings are in `evidence/PHASE5A_VERIFICATION.md`.

Prepared 2026-11-25 (Asia/Singapore). No Atlas cluster or credentials were available to this workspace at verification time. This is a preparation report, **not** a claim that Atlas connectivity has passed.

## Implemented

- Inspected `app/config.py`, `app/nosql.py`, `compose.yaml`, `.env.example`, the pinned requirements and current Docker setup. PyMongo already supports Atlas SRV connections; `dnspython` is pinned. Compose fixed the app to the local `mongo` service.
- Added an opt-in `MONGO_URI_FILE` configuration source and `compose.atlas.yaml`, using a Docker Compose secret file for the Atlas URI. The ordinary Compose configuration remains local. Excluded the secret directory from Git and Docker build contexts.
- Added a read-only connection checker that forces verified TLS, tests `ping`, `hello` and authenticated `connectionStatus`, and attempts `buildInfo`. Its output omits the URI, host, username and password.
- Documented manual Free/M0 cluster setup, region selection, least-privilege database user, restricted network access, secure URI storage and the exact test command in `docs/ATLAS_CONNECTION_PREPARATION.md`.

## Files added or modified

Modified: `app/config.py`, `.gitignore`, `.dockerignore`.

Added: `compose.atlas.yaml`, `scripts/check_atlas_connection.py`, `scripts/verify_phase5a_local.py`, `tests/test_atlas_connection.py`, `docs/ATLAS_CONNECTION_PREPARATION.md`, this report, and ignored `evidence/phase5a_local_preservation.json`.

## Verification performed and actual results

| Check | Actual result |
|---|---|
| `docker compose -f compose.yaml -f compose.atlas.yaml config --quiet --no-interpolate` | Exit 0; override syntax valid. |
| `git check-ignore secrets/mongo_atlas_uri` | Path ignored. `.dockerignore` also excludes `secrets/`. |
| PyMongo TLS option constructor smoke check | Passed after removing an incompatible combination of TLS flags discovered during testing. |
| `python -m pytest -q tests/test_atlas_connection.py tests/test_external_sentiment.py tests/test_feedback_insights.py` in disposable app container | 17 passed, 3 skipped, 1 existing Starlette/httpx deprecation warning. |
| Running API health | HTTP 200. |
| Read-only local preservation check against Phase 4A configuration snapshot | All 14 MariaDB table counts and all three MongoDB collection counts unchanged. Orders 200, users 54, reviews 40, profiles 50, external Yelp examples 1,000. |
| Atlas URI not provided | Live Atlas connectivity, authentication, TLS handshake and server compatibility **not yet measured**. The checker reported `secret_file_missing` as expected. |

Preservation evidence: `evidence/phase5a_local_preservation.json` (ignored; no personal information). Baseline timestamp: 2026-11-25 13:09:54 UTC. Final comparison timestamp is in that file. Tests used disposable application containers; the running app and both database services were not reconfigured or restarted. No operational writes, migration, benchmarks, new cluster purchases, commits or pushes were performed.

## Remaining limitations and approval status

The user must create the Free Atlas cluster, scoped database user and IP access entry, then save the URI only in the ignored local secret file. Run the documented checker afterward. Until its output reports `status: passed`, Phase 5A is **not ready for approval**. The three skipped tests require separate integration fixtures and do not bear on Atlas connectivity. The application has not been switched to Atlas.
