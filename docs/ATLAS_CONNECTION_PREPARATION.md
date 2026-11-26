# Phase 5A — MongoDB Atlas connection preparation

Checked 2026-11-25 (Asia/Singapore). This phase prepares an optional Atlas connection only. Do not run `init-db`, seeding, migrations, imports or benchmarks against Atlas during Phase 5A.

## Current implementation and decision

`app/config.py` loads local `.env` and selects `MONGO_URI` and `MONGO_DATABASE`. `app/nosql.py` uses PyMongo's `MongoClient` and a `ping`; MongoDB collections are initialised only by explicit CLI action. The normal `compose.yaml` fixes the application to the local `mongo` service and its persistent `mongo_data` volume. The pinned runtime includes PyMongo 4.19 and `dnspython` for SRV resolution. Therefore no query, model, validator or application feature changes are needed for Atlas. Only an opt-in configuration source is needed.

`compose.atlas.yaml` is an explicit override. It mounts a Compose secret containing the URI and sets `MONGO_URI_FILE`; `app/config.py` reads it at startup. The default `compose.yaml` remains local. The override does **not** remove the local MongoDB service or volumes. Compose may still start the local service because the app depends on its health; the app would connect to Atlas only when the override is explicitly selected. Do not start the app with the override in this phase.

## Create a free cluster manually

1. Sign in to [MongoDB Atlas](https://cloud.mongodb.com/) and create or select a project for this university work. In **Database / Clusters**, select **Create**, then **Free / M0**. Confirm that the displayed tier is **Free** before creating it; do not select Flex, dedicated capacity, paid backups or other paid options.
2. Choose a cloud provider and a region. Prefer **Singapore** when it appears among the Free regions. Atlas shows only regions currently eligible for the selected free tier. If Singapore is absent, choose another available nearby Free region and record the actual provider/region in the Phase 5A evidence; do not upgrade to obtain Singapore. The region cannot be moved on the Free tier without upgrading.
3. Give the cluster a non-sensitive name and create it. Do not load Atlas sample data for this task.
4. In the Security Quickstart or **Security / Database Access**, create a distinct database user with a generated strong password. Restrict its role to **readWrite on `hawkerflow_current`** for eventual application use. If the initial wizard requires a broad role, finish the wizard and replace that role with the scoped role before using the credential. Atlas database users are separate from Atlas website users. Do not share the password in chat, screenshots, issue text or Git.
5. In **Security / Network Access**, allow only the current public egress IP of the machine running the test. Use **Add My Current IP Address** when testing from this host; use the Docker host's public egress IP if testing from a container. Use a temporary expiry if appropriate. Do not add `0.0.0.0/0` or a broad range. VPN/network changes may require updating the entry.
6. In the cluster **Connect / Drivers** screen, choose Python and copy the `mongodb+srv://` connection string. Fill in the database user's password locally. Percent-encode reserved characters in the username/password when necessary, as described by [Atlas's driver connection guide](https://www.mongodb.com/docs/atlas/driver-connection/). Do not put the URI into a command line, `compose.yaml`, `.env.example`, documentation or Git.

## Save the secret locally

From this repository's PowerShell terminal, run `New-Item -ItemType Directory -Force secrets` and then open `notepad secrets\mongo_atlas_uri`. Save the **single complete URI** as the only line, with no quotes or surrounding whitespace. In Notepad's Save dialog, choose **All files** so it does not become a `.txt` file. This directory is ignored by Git and excluded from the Docker build context. Restrict file access to your account using your operating system's file permissions. Keep the local `.env` and default Compose configuration unchanged.

Do not run `docker compose config` with the Atlas override for screenshots or logs: resolved configuration may reveal secret material. Do not copy `docker inspect` output, process environments or driver exception messages into evidence.

## Read-only connection verification

From the repository root, use the existing application image to run the checker in a disposable container. This does not restart or reconfigure the running application:

```powershell
docker compose run --rm --no-deps --volume "${PWD}/scripts/check_atlas_connection.py:/code/scripts/check_atlas_connection.py:ro" --volume "${PWD}/secrets/mongo_atlas_uri:/run/secrets/mongo_atlas_uri:ro" --volume "${PWD}/evidence:/code/evidence" app python scripts/check_atlas_connection.py --secret-file /run/secrets/mongo_atlas_uri --database hawkerflow_current --output evidence/phase5a_atlas_connection.json
```

The script uses `ping`, `hello`, `connectionStatus`, `listCollections` on the selected database, a `find` against a randomly named nonexistent collection, and, where permitted, `buildInfo`. It issues no writes or operational document scans. It forces TLS with certificate and hostname verification, confirms an authenticated user and database access, and records the server version and wire version when available. It never outputs the URI, hostname, user name or password. The JSON evidence file is ignored by Git. A nonzero exit or `status` other than `passed` means connectivity is **not** verified; resolve the access-list, credential, DNS or TLS problem without disabling TLS verification.

If `authenticated` is true but `readwrite_role_on_other_database` is true and `any_role_on_database` is false, the URI works but the Atlas database user's role targets another database. In **Database & Network Access → Database Users**, edit that database user and set the built-in `readWrite` role's database to exactly `hawkerflow_current`, then save with **Update User**. This is a database-user role, not an Atlas project member role. Rerun the read-only checker after Atlas applies the change; do not change the local application connection.

If future approval authorizes an Atlas application switch, run Compose with both files and a local value of `MONGO_ATLAS_DATABASE` only after data-migration planning. That action is explicitly outside Phase 5A. Switching back uses the ordinary `compose.yaml` without the Atlas override. Local `mongo_data` is untouched by either configuration file.

## Source notes

- [Atlas Free cluster setup](https://www.mongodb.com/docs/atlas/tutorial/deploy-free-tier-cluster/) describes M0 selection and says the UI only shows eligible Free regions.
- [Atlas driver connection](https://www.mongodb.com/docs/atlas/driver-connection/) describes database users, IP access lists, SRV strings and TLS/SNI requirements.
- [Atlas network security](https://www.mongodb.com/docs/atlas/architecture/current/network-security/) recommends restricted and temporary network access.
- [PyMongo TLS](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/security/tls/) confirms TLS certificate/hostname validation and the danger of insecure overrides.
