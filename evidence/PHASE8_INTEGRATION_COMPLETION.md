# Phase 8 integration completion

29 November 2026. Temporary branch: `phase8-final-integration`. Initial working
tree was clean; no work was stashed, reset or discarded.

| Revision | SHA |
|---|---|
| Original main | `476f2dfbaab2cff9d382bcd10cc6fdc856c09a77` |
| Original Phase 8D | `5e219e8e89e1437a13401f9d4fe94d8d02e91035` |
| Final integration merge (those two parents) | `f6e4028b04f8909e291204e7eb6a1127a0910d6c` |

A following documentation-only commit adds this report and links. Its published
main SHA is supplied in the owner handover (`git rev-parse origin/main`). Both
original workstreams are ancestors; main is fast-forwarded without force-push.

## Resolution and preservation

One conflict: the opening of `docs/PHASE8C_DEPLOYMENT_HANDOVER.md`. Combined main's
newer HF8B-06 follow-up paragraph with the Phase 8D notice preserving both sites,
certificates and trusted-IP configuration. Removed the obsolete assertion that
all follow-up commits were documentation-only. No whole-file ours/theirs selection.

The complete `app/` and `tests/` trees remain identical to original main, preserving
HF8B-01 contact-email wording, HF8B-02 date bounds, HF8B-03–05 test repairs and
HF8B-06 pending-session rendering. Phase 8A audit/academic corrections remain.
Phase 8C completion, regression and bug records remain unchanged.

All three Nginx files match Phase 8D exactly; its completion and inspection JSON
remain unchanged historical evidence. Current notes recognise HF8B-06 in the
candidate, without claiming production deployment. Updated architecture DOT/SVG/PNG
explicitly identify Sydney EC2, self-managed MariaDB and Singapore Atlas. Other
seven diagrams and all original benchmark measurements remain unchanged.

## Documented production topology

- Primary **https://hawkerflow.app/**: Cloudflare edge HTTPS, **Full (strict)**
  origin encryption (dashboard setting remains owner-reported).
- Fallback **https://3.27.224.75/**: intentionally bypasses Cloudflare.
- Sydney AWS EC2 hosts Nginx, loopback FastAPI and self-managed persistent MariaDB.
  MongoDB Atlas is in Singapore. Local databases remain independent.
- Two origin certificate lineages, `hawkerflow-domain` and short-lived
  `hawkerflow-ip`, share `/var/www/hawkerflow-acme`. Certbot 5.10.0 runs
  `renew --quiet` for all due lineages four times daily; the deploy hook validates
  and reloads Nginx. Cloudflare manages its edge certificate separately.
  See [configuration and dated certificate observations](../docs/PHASE8D_DOMAIN_CONFIGURATION.md).

## Actual lightweight verification

| Check | Result |
|---|---|
| UI: session persistence, private health, experience, accounts, reporting | **29 passed**, 0 failed/skipped |
| Reporting Python tests | **11 passed**, 0 failed |
| Session/authentication and production-security Python tests | **15 passed**, 0 failed |
| JavaScript syntax | `app.js`, `experience.js`, auth-persistence test passed |
| Python syntax | Reporting implementation/test, real-role test and domain inspector passed |
| Compose | Production + EC2 files validate; only app/MariaDB, loopback app ingress, no public DB port, mounted secrets and Atlas target |
| Nginx consistency | One shared limit zone; both certificate/ACME paths, private diagnostics and forwarding preserved; 22 valid trusted networks |
| Diagram | Existing pinned renderer: 3600×4045 PNG and SVG, zero warnings |
| Offline assertions | **518 passed**, including per-file conflict/path checks; not 518 application tests |
| Historical data | All **14** canonical LF SHA-256 sources match; no benchmarks rerun |
| Secret/private-backup audit | 53 changed text blobs checked against **55** retained private values and key/AWS-token/JWT patterns: no matches; tracked private/backup paths absent |
| Git/docs | No unresolved entries/conflict markers; staged whitespace and relative document links pass |

The completion-report links and staged content passed a final recheck; the proposed
deployment/rollback Bash blocks passed `bash -n` without executing their commands.

Host Python lacked FastAPI; no host packages were installed. Python tests used
cached image `c7c0366ab8c7`, no network, read-only root/source and temporary SQLite
fixtures. Two invocations emitted the existing Starlette TestClient deprecation
warning. No database services or application server were started.

Commands: `node --test tests/ui/auth-persistence.test.mjs tests/ui/private-health.test.mjs tests/ui/experience.test.mjs tests/ui/accounts.test.mjs tests/ui/reporting.test.mjs`;
`node --check` on the three JavaScript files above; Python `ast.parse` on the four
Python files; `node docs/diagram-tools/render.mjs system-architecture.dot`;
`docker compose --env-file .env.example -p hfphase8integration -f compose.production.yaml -f compose.ec2.yaml config --quiet`.
The Python test invocation was:

```powershell
docker run --rm --network none --read-only --tmpfs /tmp -e PYTHONDONTWRITEBYTECODE=1 -e APP_ENV=development -e DATABASE_URL=sqlite:////tmp/hf_integration.sqlite -e MONGO_URI= -e MONGO_DATABASE=hf_integration_test --mount "type=bind,source=${PWD},target=/code,readonly" --workdir /code --entrypoint python inf2003_p3-84_hawkerflow-app:latest -m pytest -q -p no:cacheprovider tests/test_reporting.py
```

Repeated only with `tests/test_auth_persistence.py tests/test_production_security.py`
as the test arguments. Wider real-engine, HTTP and browser results are reused
[Phase 8C evidence](PHASE8C_REGRESSION_RESULTS.md), including HF8B-06, not new runs.
The audit covers reviewed Phase 8 changes and tracked exclusions, not every
historical Git object. Private values were never printed.

## Recommended app-only deployment — NOT executed

Production rollout is required unless the owner establishes that this same source
is already deployed. Production revision was not inspected here. Obtain owner
approval, pause team writes, retain previous source/image and verify fresh encrypted
SQL/BSON recovery material using the [existing backup procedure](../docs/PHASE8C_DEPLOYMENT_HANDOVER.md#before-an-approved-deployment).
Preserve the existing project, secrets and volume. This merge pins all runtime
fixes; the following completion commit changes documentation only.

After approval, on the owner workstation:

```powershell
git archive --format=tar.gz --output backups/phase8-f6e4028.tar.gz f6e4028b04f8909e291204e7eb6a1127a0910d6c
Get-FileHash backups/phase8-f6e4028.tar.gz -Algorithm SHA256
scp -i 'PATH_TO_EXISTING_KEY.pem' -o BatchMode=yes -o StrictHostKeyChecking=yes backups/phase8-f6e4028.tar.gz ubuntu@3.27.224.75:hawkerflow-staging/
```

On EC2, first compare `sha256sum` below with the workstation checksum; stop on any
mismatch. Verify the existing runtime UID/paths match this procedure before running:

```bash
set -e
sha256sum "$HOME/hawkerflow-staging/phase8-f6e4028.tar.gz"
dc() {
  sudo env APP_UID="$(id -u)" PRODUCTION_SECRET_DIR="$HOME/hawkerflow-private" \
    COMPOSE_PROJECT_NAME=hawkerflow_production docker compose \
    -f compose.production.yaml -f compose.ec2.yaml "$@"
}
cd "$HOME/hawkerflow"
dc ps app mariadb
previous_app=$(dc ps -q app)
test -n "$previous_app"
previous_image=$(sudo docker inspect --format '{{.Image}}' "$previous_app")
sudo docker image tag "$previous_image" hawkerflow:before-phase8-f6e4028
release_dir="$HOME/hawkerflow-releases/f6e4028"
test ! -e "$release_dir"
mkdir -p "$release_dir"
tar -xzf "$HOME/hawkerflow-staging/phase8-f6e4028.tar.gz" -C "$release_dir"
cd "$release_dir"
dc config --quiet
dc build app
dc up -d --no-deps app
ready=false
for attempt in $(seq 1 18); do
  if dc exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/ready', timeout=8).status)"; then
    ready=true; break
  fi
  sleep 5
done
test "$ready" = true
dc ps app mariadb
curl --fail --silent --output /dev/null https://hawkerflow.app/
curl --fail --silent --output /dev/null https://3.27.224.75/
```

Only app is rebuilt/recreated. No migrations, seeding, volume deletion, credential
rotation, Nginx copying/reload, DNS or certificate changes. Preserve both Nginx
sites, real-IP include, certificates/timer, MariaDB volume and Atlas connection.
Record the new active source directory for future operations.

If readiness or smoke fails, stop the rollout and use the preserved image, from
the new source directory, without rebuilding/restoring either database:

```bash
printf 'services:\n  app:\n    image: hawkerflow:before-phase8-f6e4028\n' > "$HOME/hawkerflow-staging/phase8-rollback-image.yaml"
dc -f "$HOME/hawkerflow-staging/phase8-rollback-image.yaml" up -d --no-deps --no-build app
```

Recheck readiness. After a successful update, use privately designated accounts
to verify all three roles, refresh without homepage flash, logout/restrictions,
Contact email wording, supported report dates/year-9999 rejection, existing
forecast/feedback/Yelp reads, cookie flags, both URLs and private endpoint 404s.
Record CPU/RAM/container health. Do not create fake operational transactions.
Keep rollback assets until owner sign-off; the two hosts have separate cookies.

## Limitations and approval boundary

No AWS access/deployment, production build/restart, database modification/query,
migration, Cloudflare/security-group change, credential rotation, certificate
replacement or benchmark occurred. No new live preservation claim is made.
Production browser verification remains pending. Visitor-IP restoration and future
unattended renewal remain unverified; direct IP bypasses Cloudflare; ranges require
maintenance; EC2 IPv4 can change on stop/start; AWS charges continue and domain
auto-renew is disabled. Academic submission gaps remain those in Phase 8C.
Stop after verified GitHub push; owner approval is required before deployment.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `476f2dfbaab2cff9d382bcd10cc6fdc856c09a77` | `c311af04dea5fb753d408f5aab346b316bb3edaa` |
| `5e219e8e89e1437a13401f9d4fe94d8d02e91035` | `977a711571de8263ab392f1b6dadfee27beb5a1a` |
| `f6e4028` | `d4ec8aa76ac6925b8b811560671c49c9b79848d6` |
| `f6e4028b04f8909e291204e7eb6a1127a0910d6c` | `d4ec8aa76ac6925b8b811560671c49c9b79848d6` |
