# Phase 7C — ARM64 deployment compatibility and Ubuntu runbook

Prepared 2026-11-26 (Asia/Singapore), against repository revision `23f34c3`. **Compatibility preparation only: no VPS connection, provisioning, image build, operational database write, or deployment took place.** The intended host is Oracle Cloud Ampere A1, Ubuntu 24.04 ARM64. Local development remains unchanged. This document supplements [production security](PRODUCTION_DEPLOYMENT_READINESS.md) and [backup/cutover](PHASE7B_BACKUP_RESTORATION.md).

## Compatibility findings

The registry and PyPI checks are actual metadata observations in `evidence/phase7c_arm64_compatibility.json`, collected by `scripts/audit_arm64_compatibility.py`. They verify published artifacts, not successful execution on an A1 server.

| Component | Observed result | Deployment implication |
| --- | --- | --- |
| Ubuntu 24.04 / Docker Engine | Docker officially supports Noble and `arm64` | Install Docker's ARM64 packages on the server; confirm `dpkg --print-architecture` is `arm64`. |
| `python:3.12-slim` | Linux ARM64/v8 manifest; currently Python 3.12.16, Debian trixie slim | The container's userspace is Debian, independently of the Ubuntu host. No amd64 platform override is present. |
| `mariadb:11.4` | Linux ARM64/v8 manifest; currently MariaDB 11.4.13, Ubuntu noble | Matches the recorded source server's 11.4.13 release family. Use its native ARM64 image and a new production volume. |
| Exact Python lock | All 33 pinned distributions have a compatible ARM64 CPython 3.12 wheel or universal wheel | A compiler is not expected for these pins. Resolver and native import validation remain VPS gates. The lock includes test libraries as well as application libraries. |
| Architecture-sensitive packages | `pydantic_core` 2.50.2, `greenlet` 3.5.6, `pymongo` 4.19.0, SQLAlchemy 2.0.55; optional charset-normalizer 3.5.3 acceleration | Matching `aarch64` manylinux wheels were found. Pydantic's core is compiled Rust; the other accelerators contain native code. Never copy x86 wheels or a Windows virtual environment. |
| Other application dependencies | FastAPI, Uvicorn without its optional `standard` extras, PyMySQL, PyJWT, VADER and their remaining lock entries have universal wheels | No additional ML runtime or external sentiment service is required. VADER uses its bundled lexicon. |
| App assets and scripts | No ELF/PE binaries, `.so`, `.dll`, `.exe`, `.whl`, `.pyd` or `.dylib` files found under `app/` | JavaScript, SVG and web fonts are browser assets; they do not require an x86 server. The application-only scan does not audit every OS library in upstream images. |
| Host Nginx / Certbot | Install ARM64 packages/snap through the supported repositories | Neither is embedded as an x86 binary in this repository. Actual package installation is deferred. |
| MongoDB | Production starts no local MongoDB container | Atlas server architecture is independent of the PyMongo client's architecture; DNS, TLS, authentication and network access must be checked from the VPS. |

Observed ARM64 image references (tags are mutable; re-inspect at deployment and record the chosen digests):

```text
python:3.12-slim@sha256:d85015f061f0c189e6cc615135bf107d344b9eedcfaaf9d13c45aca0377c6a35
mariadb:11.4@sha256:22f804c5522814840a1a6659267e4f61359834f96ef387e9f703f638fe1b708f
```

There is no need to add QEMU or `platform: linux/amd64`. Build the application natively on the eventual ARM64 host. The current Dockerfile has no binary-only pip policy; if dependencies change or PyPI stops providing a matching wheel, stop and inspect rather than silently adding a compiler toolchain. No application/Docker configuration changes were necessary for the architecture audit.

## MariaDB backup portability and reconciled customer data

The existing backup is a **logical SQL dump** from `mariadb-dump --single-transaction`, with schema, records, triggers, routines and events. SQL statements and stored password hashes are architecture independent. Restore with MariaDB's native ARM64 client/server; do not transfer `/var/lib/mysql`, Docker volumes, x86 executables or the source server's `mysql` system database. The existing script dumps only `hawkerflow`, so the production database user and fresh database credentials are created independently by Compose.

The source snapshot records `11.4.13-MariaDB-ubu2404`; the currently published target image is 11.4.13. The prior Phase 7B restore proved the logical archive can restore on the local architecture, including all 14 tables, two views, constraints, indexes and auto-increment behavior. **An x86-to-ARM restore has not yet been executed.** On ARM, repeat the schema/content verification before opening traffic. Views require their existing `hawkerflow` definer account, created by production Compose. A newer image patch must be recorded and checked; do not downgrade blindly.

The latest retained local reference is `backups/phase7b_manifest_20261126T025814Z.json`, taken after the approved customer name/email reconciliation. Its SQL archive is 125,699 bytes. Both referenced archive checksums were independently rechecked in this audit. `evidence/customer_emails_preservation.json` records 50 customers, 54 users, changed SQL tables restricted to `customers`/`users`, and unchanged MongoDB content (40 reviews, 50 profiles, 1,000 Yelp examples). A separate field audit confirms paired customer/user email changes, unchanged passwords/balances/history, and the intended session-version increments. Older name-only or numbered-email archives must not be used as the current production source. Cutover still requires a fresh quiesced backup and another local/Atlas comparison; these are deferred.

## Production cookie and reverse proxy review

`Dockerfile.production` copies the current `app/`, including the Phase 7B.1 authentication changes. `compose.production.yaml` sets `APP_ENV=production` and mounts the JWT secret. The frontend requests a browser cookie and restores identity through `/api/auth/me`; it sends same-origin credentials and does not persist a bearer token in browser storage.

| Setting | Authoritative behavior |
| --- | --- |
| Cookie | `hawkerflow_session`; host-only (no `Domain`), `Path=/api`, `HttpOnly`, `SameSite=Strict`, `Secure` in production, 7,200-second maximum age |
| JWT validation | HS256; required expiry, user ID and session-version claims; active user, role and customer-link validation on authenticated requests |
| Logout / changed identity | SQL session-version revocation; cookie deletion with the same path/security attributes |
| Request origin | Cookie-authenticated mutations require matching scheme and host; Nginx replaces forwarded headers, including `X-Forwarded-Proto $scheme` |
| Proxy trust | Uvicorn trusts forwarded headers; app port is bound to `127.0.0.1`, with no public MariaDB port. Revisit trust if the topology changes. |
| TLS | Nginx terminates HTTPS. Production cookies remain Secure even when the internal Nginx-to-app connection uses loopback HTTP. Do not disable Secure for HTTP testing. |

The existing Nginx template is an **HTTP bootstrap template**. It is not itself a finished HTTPS configuration. The sequence below obtains a certificate while serving only a holding response, then installs a TLS proxy with temporary tester-IP restrictions. Actual browser cookie transmission, refresh/new-tab behavior and origin checks must be verified on the final HTTPS domain. Use one canonical host; changing domains does not transfer a host-only cookie. `SameSite=Strict` may omit the cookie on an initial cross-site navigation; subsequent same-origin API session restoration is the intended flow.

## Exact future deployment sequence

These commands are a runbook, **not commands executed during this audit**. Stop at each gate until its prerequisite is satisfied. Substitute the actual host, domain, SSH key/port, tester CIDR and approved revision after those details are supplied. No cloud creation or paid service is included. Run Ubuntu commands as a non-root sudo-capable deployment user; do not paste production secrets into shell arguments.

### 1. Prepare the approved server and network

Verify the SSH host key through the provider console before accepting it. OCI security lists/NSGs must allow the actual SSH port only from the administrator CIDR, and HTTP/HTTPS as needed. Keep 3306, 27017 and 8080 closed. Check OCI's preinstalled host firewall rules before adding UFW; do not flush them or enable a competing firewall blindly. Set the DNS A record to the VPS IP; publish an AAAA record only if IPv6 routing/firewalls are tested. Add the actual VPS egress IP to Atlas's restricted allowlist. Ensure DNS, HTTPS package access and Atlas SRV-discovered endpoints are reachable outbound.

```bash
set -euo pipefail
uname -m
test "$(dpkg --print-architecture)" = arm64
. /etc/os-release
test "$ID" = ubuntu
test "$VERSION_ID" = 24.04
free -h
df -h /
sudo ss -lntp
sudo iptables -S
sudo ip6tables -S
sudo apt-get update
sudo apt-get upgrade -y
sudo apt-get install -y ca-certificates curl git nginx python3 snapd
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: noble
Components: stable
Architectures: arm64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker nginx
sudo docker version
sudo docker compose version
```

If an upgrade requires reboot, reconnect afterward and verify the host/network again. Check for conflicting Docker/containerd packages before installation if this is not a genuinely fresh server. Do not modify an existing database volume. Resource allocation is unknown until the actual A1 instance is supplied; check RAM/disk before building. Do not increase workers or tune databases during this deployment.

### 2. Obtain the exact code and restricted secrets

```bash
cd ~
git clone https://github.com/dhevakash/INF2003_P3-84_HawkerFlow.git hawkerflow
cd ~/hawkerflow
git checkout --detach 23f34c343a2b1ca37bd756ac7831109165fa15c7
test -z "$(git status --porcelain)"
umask 077
python3 deployment/create_production_secrets.py
install -d -m 700 evidence ~/hawkerflow-staging
export APP_UID="$(id -u)"
test "$APP_UID" -gt 0
dc() { sudo env APP_UID="$APP_UID" COMPOSE_PROJECT_NAME=hawkerflow_production docker compose -f compose.production.yaml "$@"; }
```

`23f34c3` is the current approved application revision; replace it with an explicitly approved later revision if this runbook is subsequently committed. Upload the existing Atlas secret **file** securely to `~/hawkerflow/secrets/mongo_atlas_uri`, never into chat or a command-line URI. Restrict it without displaying contents:

```bash
chmod 700 secrets
chmod 600 secrets/mongo_atlas_uri
test -s secrets/mongo_atlas_uri
dc config --quiet
sudo docker buildx imagetools inspect python:3.12-slim
sudo docker buildx imagetools inspect mariadb:11.4
```

The `dc` wrapper preserves the deployment user's numeric UID even though Docker runs through sudo; mounted mode-0600 secrets must be readable by that UID. It also fixes the production Compose project name. Recreate this function/variables after reconnecting. Do not run `docker inspect` or render full Compose environments into public logs. Preserve the generated database/JWT secret files in a separately encrypted backup.

### 3. Prepare the cutover data on the local computer

After separate cutover authorization, freeze application writes and schema changes, then use the Phase 7B procedure to collect a new source snapshot, read-only local/Atlas comparison and backup. Do not run the seed process. Upload the new SQL archive, its manifest, the source snapshot and redacted customer audit through SCP/SFTP into the private staging directory. Do not synchronise conflicting Atlas documents automatically. Names and emails must match the approved reconciliation; balances and transaction fingerprints must match this **new** source snapshot.

Select the uploaded manifest on Ubuntu, derive its archive path/checksum, and start only MariaDB:

```bash
cd ~/hawkerflow
BACKUP_MANIFEST="$HOME/hawkerflow-staging/phase7b_manifest_TIMESTAMP.json"
test -f "$BACKUP_MANIFEST"
SQL_BACKUP=$(python3 -c 'import json,sys,pathlib; p=pathlib.Path(sys.argv[1]); n=json.loads(p.read_text())["mariadb"]["file_name"]; assert pathlib.Path(n).name == n; print(p.parent / n)' "$BACKUP_MANIFEST")
SQL_SHA=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["mariadb"]["sha256"])' "$BACKUP_MANIFEST")
printf '%s  %s\n' "$SQL_SHA" "$SQL_BACKUP" | sha256sum --check --status
dc pull mariadb
dc up -d --wait --wait-timeout 180 mariadb
sudo env APP_UID="$APP_UID" COMPOSE_PROJECT_NAME=hawkerflow_production bash deployment/restore_mariadb_backup.sh "$SQL_BACKUP" "$SQL_SHA"
```

The helper refuses a nonempty schema and checks 14 tables/two views. A failed partial import requires investigation and an explicitly approved empty restore target; never reset/retry against a live volume. No `init-db` is needed for the synchronised restored schema. The source SQL dump retains the accounts' password hashes, but production MariaDB **connection** passwords come from the new secret files.

### 4. Native ARM64 build, verification and private startup

```bash
dc build --pull app
dc run --rm --no-deps app python -m pip check
dc run --rm --no-deps app python -c 'import platform,greenlet,pydantic_core,pymongo,sqlalchemy,vaderSentiment; assert platform.machine() in ("aarch64", "arm64"); print("ARM64 imports passed")'
dc run --rm --no-deps app python -c 'from app.database import engine; from sqlalchemy import text; from app.nosql import mongo_db; c=engine.connect(); c.execute(text("SELECT 1")); c.close(); mongo_db().client.admin.command("ping"); print("SQL and Atlas connections passed")'
dc run --rm --no-deps -v "$PWD/scripts:/code/scripts:ro" -v "$PWD/evidence:/code/evidence" app python -m scripts.phase7b_snapshot --output evidence/phase7c_vps_restored.json
dc run --rm --no-deps -v "$PWD/scripts:/code/scripts:ro" -v "$PWD/evidence:/code/evidence" app python -m scripts.audit_customer_email_reconciliation --output evidence/phase7c_vps_customer_audit.json
SOURCE_SNAPSHOT="$HOME/hawkerflow-staging/source_cutover.json"
SOURCE_CUSTOMER_AUDIT="$HOME/hawkerflow-staging/customer_cutover.json"
python3 - "$SOURCE_SNAPSHOT" "$SOURCE_CUSTOMER_AUDIT" <<'PY'
import json, pathlib, sys
before = json.loads(pathlib.Path(sys.argv[1]).read_text())
after = json.loads(pathlib.Path('evidence/phase7c_vps_restored.json').read_text())
assert len(after['mariadb']['tables']) == 14
assert len(after['mariadb']['views']) == 2
assert before['mariadb']['tables'] == after['mariadb']['tables']
assert before['mariadb']['views'] == after['mariadb']['views']
assert set(before['mongodb']['collections']) == set(after['mongodb']['collections'])
for name, original in before['mongodb']['collections'].items():
    restored = after['mongodb']['collections'][name]
    for field in ('count', 'fingerprint_sha256', 'validator_sha256', 'indexes', 'validation_action', 'validation_level'):
        assert original[field] == restored[field], (name, field)
original = json.loads(pathlib.Path(sys.argv[2]).read_text())['customers']
current = json.loads(pathlib.Path('evidence/phase7c_vps_customer_audit.json').read_text())['customers']
assert len(current) == 50 and original == current
assert all(row['expected_name'] and row['desired_email_pair'] for row in current.values())
print('Restored schema, records, Atlas content and reconciled customer identities match the cutover evidence.')
PY
```

Only after full schema, all table fingerprints, keys/indexes/views/auto-increment state, MongoDB fingerprints/validators/indexes and the 50 paired customer identity checks match the fresh uploaded cutover evidence, proceed. Compare redacted JSON locally; do not print rows, password hashes or review text. The production image intentionally excludes scripts, backups and tests, so these two audit commands mount only the required scripts read-only and an output directory. Any required reconciliation/migration is a separate approved action.

```bash
dc up -d --no-build --wait --wait-timeout 180 app
curl --fail --silent --output /dev/null http://127.0.0.1:8080/api/ready
sudo ss -lntp
```

Readiness must be 200. MariaDB must have no public listener; the application must bind only to loopback. The diagnostic connection check reads only SQL `SELECT 1` and MongoDB ping. Do not log raw connection exceptions in shared evidence.

### 5. Obtain HTTPS without exposing the application first

Set the real canonical hostname and the tester's source network (use a single `/32` IPv4 or `/128` IPv6 where appropriate). This initial site serves only ACME challenges and a holding response:

```bash
DOMAIN='REPLACE_WITH_REAL_DOMAIN'
TESTER_CIDR='REPLACE_WITH_TESTER_IP_CIDR'
sudo install -d -m 0755 /var/www/letsencrypt/.well-known/acme-challenge
sudo tee /etc/nginx/sites-available/hawkerflow >/dev/null <<EOF
server {
    listen 80;
    server_name $DOMAIN;
    location ^~ /.well-known/acme-challenge/ { root /var/www/letsencrypt; }
    location / { return 503; }
}
EOF
sudo ln -s /etc/nginx/sites-available/hawkerflow /etc/nginx/sites-enabled/hawkerflow
sudo nginx -t
sudo systemctl reload nginx
sudo snap install --classic certbot
sudo /snap/bin/certbot certonly --webroot -w /var/www/letsencrypt -d "$DOMAIN"
```

Certbot will ask for contact details and agreement to its terms; the user completes those choices during deployment. DNS and inbound port 80 must already work. No account credentials should be submitted over the HTTP holding site.

Generate a restricted HTTPS proxy from the existing template. This retains the authoritative forwarding/rate-limit rules and explicitly adds the certificate, HTTPS redirect and renewal path:

```bash
python3 - "$DOMAIN" "$TESTER_CIDR" <<'PY'
import ipaddress, pathlib, re, sys
domain, network = sys.argv[1:]
assert re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?', domain)
ipaddress.ip_network(network, strict=False)
config = pathlib.Path('deployment/nginx/hawkerflow.conf.template').read_text().replace('__HAWKERFLOW_DOMAIN__', domain)
config = config.replace('listen 80;', f'''listen 443 ssl;
    ssl_certificate /etc/letsencrypt/live/{domain}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/{domain}/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    allow {network};
    deny all;''', 1)
config += f'''
server {{
    listen 80;
    server_name {domain};
    location ^~ /.well-known/acme-challenge/ {{ root /var/www/letsencrypt; }}
    location / {{ return 301 https://{domain}$request_uri; }}
}}
'''
pathlib.Path('/tmp/hawkerflow-tls.conf').write_text(config)
PY
sudo install -m 0644 /tmp/hawkerflow-tls.conf /etc/nginx/sites-available/hawkerflow
sudo nginx -t
sudo systemctl reload nginx
printf '#!/bin/sh\nexec systemctl reload nginx\n' | sudo tee /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh >/dev/null
sudo chmod 0755 /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh
sudo /snap/bin/certbot renew --dry-run
```

The tester-IP restriction is intentional until inherited demonstration passwords are reset or accounts deactivated on the **production copy**. Log in using a retained Admin on the real HTTPS hostname, perform those changes through the existing account tools, and retain an active Admin with a unique password. `init-admin` preserves an existing Admin and does not reset a forgotten password. If nobody has the retained Admin credentials, stop for an approved recovery procedure. Do not include passwords in shell history, reports or screenshots.

### 6. Verify and admit traffic after approval

On the HTTPS hostname, verify the certificate chain and HTTP redirect; cookie `Secure`, `HttpOnly`, `SameSite=Strict`, path and expiry; page refresh/new tabs; expired/invalid token rejection; logout; Admin/Staff/Customer permissions; checkout ownership; feedback/profile retrieval; Yelp insights. Use designated fixtures only for write tests. Confirm public `/docs`, `/openapi.json`, `/api/ready` and `/api/health` are unavailable. Confirm 8080/3306/27017 cannot be reached externally and login throttling behaves as configured.

After credentials, restoration, Atlas consistency and HTTPS tests pass and public cutover is approved, remove only the temporary `allow TESTER_CIDR; deny all;` lines from the HTTPS server, run `sudo nginx -t`, and reload. Preserve backup/volume/Atlas state for rollback. Record actual ARM64 image IDs, chosen tag digests, deployed Git revision, server resources, health checks and certificate renewal evidence. Configure encrypted off-host backups and restore checks before relying on this server for shared data. Never run `down -v` or database reset/seed commands.

## Remaining blockers and scope limits

1. Actual A1 availability/allocation, SSH endpoint/key/host fingerprint and Ubuntu ARM64 image are not supplied. No RAM/disk capacity is assumed.
2. Domain ownership, DNS, OCI/host firewall rules, stable egress IP and Atlas allowlisting need verification on the real host.
3. Native ARM64 build/import/startup and x86-to-ARM logical restoration have not been performed. Published artifacts establish compatibility, not runtime success.
4. Fresh quiesced backups, local/Atlas consistency checks and restoration fingerprints are cutover gates. Existing backup checks are point-in-time evidence.
5. Inherited demonstration account credentials must be rotated/deactivated on the production copy before public access; retained Admin access is required.
6. HTTPS issuance/renewal and final-domain browser verification remain pending. The existing HTTP template alone is insufficient.
7. Tags and apt/snap releases can change. Record the actual installed artifacts; this audit is not a vulnerability scan or production capacity test.

## Reproduction and authoritative sources

```powershell
python scripts/audit_arm64_compatibility.py --output evidence/phase7c_arm64_compatibility.json
docker compose -f compose.production.yaml config --quiet
```

The audit contacts public registries only and reads existing local artifacts. It neither imports application configuration nor accesses databases. Evidence records per-package PyPI URLs, compatible wheel names, image-platform digests, collection time and source hashes. The JSON is locally retained under the existing evidence ignore policy; do not force-add unrelated evidence or secret files.

- [Docker Engine on Ubuntu: supported Noble/ARM64 and official apt installation](https://docs.docker.com/engine/install/ubuntu/)
- [Official Python image](https://hub.docker.com/_/python), [official MariaDB image](https://hub.docker.com/_/mariadb)
- [PyPI JSON API](https://docs.pypi.org/api/json/); exact package release URLs appear in the evidence JSON.
- [MariaDB: logical versus physical backup portability](https://mariadb.com/docs/server/server-usage/backup-and-restore/backup-and-restore-overview)
- [Certbot Nginx/snap instructions](https://certbot.eff.org/instructions?os=snap&ws=nginx), [Ubuntu TLS certificate guidance](https://ubuntu.com/server/docs/how-to/security/obtain-tls-certificates/)


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `23f34c3` | `065d716a059f2e6a242b7e29ad5d02309aef3f02` |
| `23f34c343a2b1ca37bd756ac7831109165fa15c7` | `065d716a059f2e6a242b7e29ad5d02309aef3f02` |
