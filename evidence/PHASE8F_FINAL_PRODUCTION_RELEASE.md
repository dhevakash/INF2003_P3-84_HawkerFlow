# Phase 8F: final production application release

**Deployed:** `3f914e21e79dab8333672c883da3f5ac4afd08fd`, 29 November 2026,
14:01:57 UTC. Primary **https://hawkerflow.app/**; fallback **https://3.27.224.75/**.
Production API, asset, native-browser and final preservation checks passed.
Browser verification resumed after the owner restored Chrome's minimised window.

## Release and rollback assets

Fetched origin/main matched the approved revision; working tree was clean.
No dependency, migration or seed change was required. Forty-six deployed app and
migration files match the approved Git blobs after LF normalisation.

| Item | Recorded value |
|---|---|
| Previous app/migration source fingerprint match | `bbb9eb9b6c9c2cbee57d45b24cf959dd1c62a11c` |
| Previous source directory | `/home/ubuntu/hawkerflow` (retained; not a Git checkout) |
| Previous image | `sha256:a3856a309486a660668ba9d38ea7055155c1866b24cb2e2cfdbf2eafd10aef79` |
| Retained rollback image tag | `hawkerflow:before-phase8f-3f914e2` |
| New source directory | `/home/ubuntu/hawkerflow-releases/3f914e2` |
| New image | `sha256:0101a65ce53c9f089a48a26879d59c22ccacc2027701581fe4bf2b874e3592ed` |
| Compose project / secret directory | Existing `hawkerflow_production` / `/home/ubuntu/hawkerflow-private` |

The team write pause was requested. Only the app was stopped to enforce a quiet
backup window; neither database was stopped/recreated. One initial snapshot helper
needed the existing scripts mounted into the one-off process. The laptop Atlas
mongodump then failed; the old app was promptly restarted. A second quiet window
completed backups over the verified EC2 connection before deployment. No old backup
or original volume was deleted. This caused brief application unavailability.

## Fresh encrypted backups

Both archives are owner-restricted under ignored `backups/phase8f/`, outside Git.
The existing AES-256-GCM helper and off-host recovery key were reused; the key was
not uploaded. Authenticated decryption, SHA-256 verification, roundtrip and tamper
rejection passed. No plaintext database dump was stored on the laptop or published.

| Encrypted backup | UTC timestamp | Bytes | Ciphertext SHA-256 |
|---|---|---:|---|
| `production_sql_140010.hfenc` | 14:00:13 | 133172 | `7c9c5bba111e7e34adff17f1dc8a17854d4b7a635741454ed0165b5c47a26acf` |
| `production_atlas.hfenc` | 14:00:26 | 358452 | `eb7f828a0e4dbf795c878bdb43ee762c84a8ac741a0320764f78fd3ddf86b663` |

MariaDB uses the existing `scripts/backup_production_sql.py`: single-transaction
logical dump, routines/triggers/events, hex blobs and UTF-8, encrypted directly from
SSH. The decrypted inner SQL checksum matches its manifest.

Atlas uses the existing production PyMongo/BSON libraries and the existing canonical
fingerprint implementation over its verified TLS connection. The encrypted TAR has
three concatenated-BSON collection files, three Canonical Extended JSON metadata
files (indexes/options/validators), and a checksum/count/fingerprint manifest.
All documents decode and reproduce source fingerprints locally using the cached
Python image with networking disabled. IDs, BSON types, timestamps and nested
fields are retained. Before/after backup fingerprints match.

This is a BSON logical export, **not a native mongodump archive**; no fresh restoration
was executed. For an approved isolated recovery, authenticated-decrypt using
`scripts.encrypt_deployment_backup`, verify every manifest checksum, decode BSON
with the existing BSON library, and restore metadata and original documents into
an empty disposable database. Do not restore over production. Keep the recovery
key and existing private runtime credentials separately; never add either to Git.
The reviewed private orchestration is retained at `backups/phase8f_release.py`.

## Deployment commands and outcome

The approved commit was packaged with `git archive`, securely transferred using
strict SSH host verification, and its SHA-256 compared on EC2 before extraction
into the new source directory. No Nginx configuration was copied or reloaded.
Actual app-only command sequence, following the approved handover:

```bash
dc() {
  sudo env APP_UID=1000 PRODUCTION_SECRET_DIR=/home/ubuntu/hawkerflow-private \
    COMPOSE_PROJECT_NAME=hawkerflow_production docker compose \
    -f compose.production.yaml -f compose.ec2.yaml "$@"
}
# In the old source directory, before the successful backup window:
sudo docker image tag sha256:a3856a309486a660668ba9d38ea7055155c1866b24cb2e2cfdbf2eafd10aef79 hawkerflow:before-phase8f-3f914e2
sudo docker stop hawkerflow_production-app-1
# After both encrypted backups were verified:
cd /home/ubuntu/hawkerflow-releases/3f914e2
dc config --quiet
dc build app
dc up -d --no-deps app
```

A bounded readiness/health loop passed. Private readiness reports SQL and MongoDB
connected. The exact MariaDB container ID, persistent mounts, production secret
hashes, both Nginx sites/symlinks, Cloudflare trusted-IP include, both public
certificates, renewal service/timer and deploy-hook fingerprints are unchanged.

## Actual production verification

- **79 public/API checks passed**, zero failures: trusted IP fallback TLS, Cloudflare
  domain response, redirects, private diagnostic/docs restrictions, security headers,
  actual Customer/Staff/Admin password login, Secure/HttpOnly/SameSite=Strict cookies,
  persistent cookie identity, logout/obsolete-token rejection, CSRF and role restrictions.
- Read-only checks passed for menu, order history, loyalty, stock, inventory forecast,
  SQL sales analytics, operational feedback and Yelp aggregation/confusion totals.
  Customer contact wording and preserved names/emails were checked. Supported report
  dates return 200; year 9999 at either bound returns 422 for Staff/Admin.
- **10 additional checks passed**: Cloudflare-served HTML/app.js/experience.js/style.css
  match the approved sources; fallback diagnostics/docs return 404 and retain all
  four security headers. No stale frontend asset was observed.
- **10 native-Chrome checks passed**: actual Customer/Staff/Admin login, refresh
  persistence and logout for each role, plus Staff Contact email rendering.
  No homepage flash was observed during normal authenticated refreshes; restored
  workspaces did not expose the sign-in form. Customer logout persisted across
  reload. All password-save prompts were declined. These are ordinary production
  refresh observations, not a frame-by-frame trace or artificial-delay experiment.
  Delayed-session coverage remains the historical [Phase 8C regression](PHASE8C_REGRESSION_RESULTS.md).

Detailed safe-result JSON, private snapshots and tool output remain in ignored
`backups/phase8f/`; no review text, passwords, tokens or raw logs are published.
The final staged audit reviewed only six documentation files, compared 55 retained
private values and checked credential/key/token patterns: zero matches. Markdown
file links, rollback Bash syntax and staged whitespace checks passed; application,
database and Compose files were unchanged by this evidence publication.

## Data preservation and infrastructure status

Fresh baseline: **14 SQL tables, two views, 1630 rows**; Atlas **41 reviews,
50 profiles, 1000 Yelp examples**. The 41st review predated this deployment and is
preserved rather than replaced by the historical 40-review baseline.
Immediately after deployment, all SQL/Mongo fingerprints match exactly. After API
and browser smoke, only three designated users' session versions increased by two
each on logout (one API logout and one browser logout);
all other user fields, password hashes, all other 13 tables, schema/indexes/views,
Mongo documents/validators/indexes and counts remain unchanged. No operational
transaction/review/profile was created by testing.

MariaDB reports `11.4.14-MariaDB-ubu2404`; Atlas reports `8.0.39-patch-a3d00565977`.
Both app and MariaDB are healthy. Sampled app: **72.45 MiB/512 MiB, 0.28% CPU**;
MariaDB: **97.54 MiB/768 MiB, 0.01% CPU**. These are point-in-time observations,
not a benchmark. Nginx validation passed; Nginx and renewal timer are active.
Cloudflare Full (strict), Sydney EC2 self-managed MariaDB and Singapore Atlas remain
as documented in [Phase 8D](../docs/PHASE8D_DOMAIN_CONFIGURATION.md). No AWS/Cloudflare
settings, database configuration, credentials or certificates changed.

## Rollback and remaining limitations

If an essential check fails, from the new source directory with the `dc` function
above, restore only the retained app image:

```bash
printf 'services:\n  app:\n    image: hawkerflow:before-phase8f-3f914e2\n' > /home/ubuntu/hawkerflow-private/phase8f-rollback.yaml
dc -f /home/ubuntu/hawkerflow-private/phase8f-rollback.yaml up -d --no-deps --no-build app
```

Then verify private readiness and both HTTPS URLs. Never restore databases merely
for a code rollback. Preserve both source directories and images until submission.
Record the new active source path for future operations; older scripts targeting
the original path should not accidentally rebuild the old app.

No new features, benchmarks, migrations, seeds, database configuration changes,
security-group/DNS changes, credential rotation or certificate replacement occurred.
Visitor-IP restoration and future unattended renewal remain unverified; direct IP
bypasses Cloudflare, EC2 IP may change after stop/start, ranges need maintenance,
AWS costs continue and domain auto-renew is disabled. Final preservation verification
completed at **14:14:07 UTC**. Only sanitised evidence/status documentation is
published; the deployed runtime commit stays pinned to the approved revision.
Team testing may resume after this release handover.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `3f914e2` | `5c07ff05cb64971ee54f2f19d95e1882c1448153` |
| `3f914e21e79dab8333672c883da3f5ac4afd08fd` | `5c07ff05cb64971ee54f2f19d95e1882c1448153` |
| `bbb9eb9b6c9c2cbee57d45b24cf959dd1c62a11c` | `929373a5bf8d1ae783f8c10bab58a94f358763dc` |
