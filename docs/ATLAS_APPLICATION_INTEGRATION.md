# Phase 5C: opt-in Atlas application integration

The default `compose.yaml` still connects the application to local MariaDB and local MongoDB. `compose.atlas.yaml` is an explicit override for an isolated application container. It clears `MONGO_URI` and uses `MONGO_URI_FILE=/run/secrets/mongo_atlas_uri`, mounted from ignored `secrets/mongo_atlas_uri`. The application reads this file through `app/config.py`; the connection string is not a command-line argument, Docker build input, or report artifact. `MONGO_ATLAS_DATABASE` defaults to `hawkerflow_current`. MariaDB remains the local Compose service in either configuration.

Run these commands from the repository root in PowerShell. The secret file must already exist from Phase 5A. Do not run `docker compose up` with the Atlas override against the normal app service when only an isolated test is intended.

```powershell
# Confirm local and Atlas documents, validators and indexes agree before opt-in.
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.migrate_mongo_atlas --mode verify --output evidence/phase5c_preflight_mongo.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.verify_phase5b_operational --baseline evidence/phase4c_raw_hf_perf_2e5752c29707.json --output evidence/phase5c_preflight_local.json

docker compose -f compose.yaml -f compose.atlas.yaml build app
docker compose -f compose.yaml -f compose.atlas.yaml run -d --no-deps --name hf-atlas-phase5c -p 127.0.0.1:8081:8000 app
Invoke-RestMethod http://127.0.0.1:8081/api/health

# Run the endpoint and isolated-fixture checks inside that app container.
docker cp scripts/verify_phase5c_atlas_app.py hf-atlas-phase5c:/code/scripts/verify_phase5c_atlas_app.py
docker exec hf-atlas-phase5c python -m scripts.verify_phase5c_atlas_app --output /tmp/phase5c_api.json
docker cp hf-atlas-phase5c:/tmp/phase5c_api.json evidence/phase5c_api.json

# Recheck preservation before removing the disposable application containers.
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.migrate_mongo_atlas --mode verify --output evidence/phase5c_final_mongo.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.verify_phase5b_operational --baseline evidence/phase4c_raw_hf_perf_2e5752c29707.json --output evidence/phase5c_final_local.json
docker rm -f hf-atlas-phase5c
```

`verify_phase5c_atlas_app.py` issues short-lived tokens internally from active database accounts and never outputs account details or tokens. It performs read-only route checks, a temporary review on an existing unreviewed purchase, a temporary business reply, and direct CRUD in a uniquely named temporary MongoDB collection. It deletes the review and drops the temporary collection in `finally`, then compares exact BSON-aware fingerprints of all three application collections. The script must be rerun only after its fixture cleanup has succeeded; inspect its evidence and resolve any failed cleanup before a rerun. It does not create a SQL order or change MariaDB records.

For a controlled failure check, a separate disposable app can use an unreachable loopback MongoDB URI while retaining the local MariaDB connection. This is a simulation of MongoDB unavailability, not a real Atlas outage or an Atlas authentication test:

```powershell
docker compose -f compose.yaml run -d --no-deps --name hf-mongo-failure-phase5c -p 127.0.0.1:8082:8000 -e MONGO_URI=mongodb://127.0.0.1:1 -e MONGO_URI_FILE= app
docker cp scripts/verify_phase5c_failure.py hf-mongo-failure-phase5c:/code/scripts/verify_phase5c_failure.py
docker exec hf-mongo-failure-phase5c python -m scripts.verify_phase5c_failure --output /tmp/phase5c_failure.json
docker cp hf-mongo-failure-phase5c:/tmp/phase5c_failure.json evidence/phase5c_failure.json
docker rm -f hf-mongo-failure-phase5c
```

The health route currently returns HTTP 200 with separate `sql` and `mongo` status fields; callers must inspect both fields. MongoDB-dependent routes return HTTP 503 with a generic error when MongoDB is unavailable. This check does not establish failover or write synchronization.

To confirm local fallback, leave the default app running and execute `scripts/verify_phase5c_fallback.py` inside it. Phase 5C did not change the default Compose configuration. If Atlas is made operational later, new Atlas and local writes will diverge. Switching back would require a fresh consistency audit and a deliberate reconciliation of writes; changing `MONGO_URI_FILE` alone does not replicate documents.

```powershell
docker cp scripts/verify_phase5c_fallback.py inf2003_p3-84_hawkerflow-app-1:/code/scripts/verify_phase5c_fallback.py
docker exec inf2003_p3-84_hawkerflow-app-1 python -m scripts.verify_phase5c_fallback --output /tmp/phase5c_fallback.json
docker cp inf2003_p3-84_hawkerflow-app-1:/tmp/phase5c_fallback.json evidence/phase5c_fallback.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m pytest -q tests/test_api.py tests/test_feedback_insights.py tests/test_atlas_migration.py tests/test_backend_roles.py
```

Actual Phase 5C observations and evidence file names are in `evidence/PHASE5C_VERIFICATION.md`. The Atlas backup and migration procedure remain in `docs/ATLAS_DATA_MIGRATION.md`.
