# Phase 7E: secure public release and operations

**Current operations (Phase 8D):** use **https://hawkerflow.app/** through Cloudflare;
**https://3.27.224.75/** remains the direct fallback. Both Nginx sites and separate
certificates must be preserved. See the [current configuration and rollback](PHASE8D_DOMAIN_CONFIGURATION.md).
The Phase 7E issuance/results below are historical. The later domain purchase was
performed by the owner, outside Phase 7E. Do not replay initial provisioning scripts.

Public team demonstration: **https://3.27.224.75/**. Released 2026-11-29 using the existing AWS EC2 ARM64 server, local-to-EC2 persistent MariaDB and MongoDB Atlas. The maintainer's laptop app remains stopped; its SQL/Mongo volumes and original backups are intact. See [completion/evidence](../evidence/PHASE7E_COMPLETION.md).

## Team access and credentials

Open the HTTPS URL in a current browser. No Docker installation, domain purchase, certificate exception or local database connection is required to use the shared website. Obtain one designated Customer/Staff/Admin account privately from the project owner. Production account passwords differ from the public development defaults. Customer/Staff/Admin roles and existing identities are preserved; choose the least privileged role needed for each demonstration.

The project owner has a restricted local file, `secrets/production_demo_credentials.json`, containing the 54 account identities and their unique passwords. From this repository's PowerShell terminal, open it locally without printing it into logs:

```powershell
notepad .\secrets\production_demo_credentials.json
```

Never add that file, its contents, a screenshot of it or the recovery archives to Git/slides/shared report folders. Send only each teammate's designated account through an approved private channel or password manager; do not distribute the entire Admin credential list. Browser password-manager save prompts were declined during verification. The file's owner-only Windows ACL was reapplied after secure SCP retrieval, and its checksum matched the server copy. No passwords or tokens appear in the public verification evidence.

All 54 imported production accounts were rotated, including Admin, to independent 192-bit random passwords. Hashing remains PBKDF2-HMAC-SHA256 with 600,000 iterations and independent salts. Session versions were incremented and all 54 prior tokens rejected. Names, emails, roles, IDs, active status, purchase/points history and MongoDB references were preserved. The one-time rotation script refuses to overwrite existing recovery material; it is not an instruction to rotate again during normal use.

## Free HTTPS decision and verified tooling

Let’s Encrypt now issues publicly trusted IP-address certificates using its short-lived profile, valid for about 160 hours. Certbot added IP support in 5.3 and webroot support in 5.4; this host uses **Certbot 5.10.0**, installed in `/opt/hawkerflow-certbot`, separate from application dependencies. Issuance uses webroot HTTP-01, with the certificate loaded explicitly by Nginx. This avoids relying on the Nginx installer's IP support. [Let’s Encrypt announcement](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability), [Certbot/IP guidance](https://letsencrypt.org/2026/03/11/shorter-certs-certbot), [Certbot releases](https://github.com/certbot/certbot/releases/tag/v5.10.0).

The free hostname fallback would be `hawkerflow.3.27.224.75.sslip.io` (or the equivalent `nip.io` name). The provider resolves embedded public addresses without registration. It would require its own hostname certificate, rather than using the IP certificate, and adds an external DNS dependency. It was not selected because direct IP HTTPS worked. [Provider documentation](https://nip.io/).

No domain, subscription, Elastic IP, additional storage or new cloud service was purchased. Existing AWS resource billing still applies. ACME accounts were registered without an email address, so no email alert channel has been configured; check renewal status during the demonstration period.

## Actual issuance and activation sequence

These commands have already run. Do not replay one-time account rotation or initial server preparation on the live release. Existing key path is deliberately a placeholder; never copy the SSH key into this repository or weaken its ACL.

```powershell
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/snapshot_production.sh --output evidence/phase7e_before_execution.json
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/prepare_ip_https.sh --output evidence/phase7e_certificate_preparation.json
```

Preparation kept the app closed while serving only `/.well-known/acme-challenge/`. It issued a staging certificate into a separate private configuration directory, then a publicly trusted production certificate using `--required-profile shortlived --ip-address 3.27.224.75 --webroot`. The staging certificate was never installed on the public server. Production files are under `/etc/letsencrypt/live/hawkerflow-ip/`; private key is root-owned, mode 0600. Public certificate metadata is in `evidence/phase7e_release_metadata.json`.

After securely transferring the rotation helper into the existing server script directory:

```powershell
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/rotate_accounts.sh --output evidence/phase7e_rotation_execution.json
```

Only after rotation, old-token rejection, private database readiness and certificate chain/IP checks passed, `deployment/ec2/enable_public_https.sh` installed `deployment/nginx/hawkerflow-ip.conf`. HTTP now redirects to HTTPS, except the challenge path. Nginx overwrites forwarding headers, limits login/signup requests, caps request size, hides diagnostics/API docs and proxies exclusively to `127.0.0.1:8080`. MariaDB and FastAPI remain unexposed directly.

One small compatibility fix was necessary: the login page incorrectly labelled private diagnostics as an outage. `app/static/app.js` now treats the anonymous diagnostic independently of session initialisation and omits its badge on HTTP 404. Nginx returns a generic JSON 404 for private diagnostics. Actual failures still display unavailability. Diagnostics were not exposed, and no unrelated interface feature was added. Two new UI regression cases and the existing auth-persistence test passed before the cached, small native image rebuild.

## Renewal and health checks

`hawkerflow-certbot-renew.timer` is enabled and active. It checks at 00:00, 06:00, 12:00 and 18:00 UTC, with up to 15 minutes jitter and persistent scheduling. The service runs `/opt/hawkerflow-certbot/bin/certbot renew --quiet`; the deploy hook validates/reloads Nginx after renewal. The simulated renewal, including the deploy hook, passed. A subsequent service invocation completed successfully; that was a normal due-check, not forced production reissuance.

On EC2:

```bash
systemctl list-timers hawkerflow-certbot-renew.timer
systemctl show hawkerflow-certbot-renew.service -p Result -p ExecMainStatus
sudo /opt/hawkerflow-certbot/bin/certbot certificates
sudo openssl x509 -in /etc/letsencrypt/live/hawkerflow-ip/cert.pem -noout -dates -ext subjectAltName
curl --fail --silent http://127.0.0.1:8080/api/ready
```

Readiness must show both databases connected. Public `/api/ready` and `/api/health` intentionally return 404. For a planned renewal rehearsal (not needed repeatedly during slides/testing):

```bash
sudo /opt/hawkerflow-certbot/bin/certbot renew --cert-name hawkerflow-ip --dry-run --run-deploy-hooks
```

Do not use `--force-renewal` as a routine check or repeatedly issue certificates. Preserve port 80 challenge access for automatic renewal. Check failed service status/journal locally; do not publish raw ACME/application logs. Keep Certbot updated with a reviewed upgrade and renewal test; pip-in-venv installation is supported on a best-effort basis. [Certbot installation guidance](https://eff-certbot.readthedocs.io/en/stable/install.html).

The first certificate expires **2026-12-05 21:51:30 UTC**; automatic renewal should replace it before then. Chrome reports “Connection is secure”; EC2 OpenSSL and the public Certifi CA bundle verified the chain and IP SAN. Windows Python's default trust store returned an expiration error while those independent checks passed. Its exact chain-selection cause was not determined. The verifier uses Certifi with full certificate/date/hostname validation, never `verify=False`. Do not bypass a browser warning if one appears; investigate the clock, served chain and trust store.

## Verification, fixtures and backups

Public checks: `python scripts/verify_public_release.py --credentials secrets/production_demo_credentials.json --output evidence/phase7e_public_api.json`. They verify actual role/password logins, cookie policy, public reads/permissions, CSRF rejection, logout invalidation, rate limiting, certificate trust and port boundaries. They increment session versions on logout; they do not create orders. Avoid rapid reruns against the shared rate limit.

Backend ordering/inventory/loyalty writes use a UUID-isolated MariaDB database via `deployment/ec2/run_sql_smoke.py` and `scripts/verify_release_sql_fixture.py`. Temporary grants and schema are removed afterwards. Production MongoDB review/reply fixtures are small, reversible and checked by the existing Atlas verifier. No performance experiment or fake operational cash sale was run.

`deployment/ec2/verify_restart_persistence.sh` captured complete before/after snapshots around an actual app restart; both SQL and MongoDB data/metadata matched. `scripts/verify_release_preservation.py` separately permits only the approved password/session changes against the pre-release baseline. It reads sensitive prior hashes only from restricted recovery material and emits booleans/counts, never records.

Encrypted runtime credentials and a fresh post-rotation production SQL backup are retained locally outside Git, using the existing off-host recovery key. Current recovery archives include `phase7e_runtime_secrets_20261129.hfenc` and `phase7e_production_sql_20261129.hfenc`. Authenticated roundtrip and tamper rejection passed. The earlier MongoDB BSON backup remains valid for the unchanged release snapshot; future Atlas writes require a new export, not an assumption that the local fallback stays current.

For a fresh SQL backup before shutdown, choose a new output filename (exclusive creation prevents overwrites):

```powershell
python scripts/backup_production_sql.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --output backups/CHOOSE_NEW_BACKUP_NAME.hfenc
```

This streams a consistent SQL dump directly through SSH into local authenticated encryption; it never stores plaintext locally. Verify the generated manifest and retain a separate secure copy of the recovery key. To decrypt for an **isolated recovery rehearsal**, use the existing encryption helper's `--decrypt-to` mode, then check the inner SQL checksum before restoring to an empty target. Never restore over the live volume or use `down -v` as recovery.

## Safely pause or retire after submission

Nothing was stopped, deleted or terminated on AWS as part of this instruction section.

1. Tell teammates to stop writing; collect a fresh encrypted production SQL backup and a BSON-preserving Atlas export if new documents were added. Retain the encryption key, credentials and evidence separately and securely. Do not delete local volumes or original backups.
2. On EC2, disable **both** enabled proxy sites before stopping the app; the original
   Phase 7E single-site procedure would leave the domain proxy active:

   ```bash
   sudo unlink /etc/nginx/sites-enabled/hawkerflow
   sudo unlink /etc/nginx/sites-enabled/hawkerflow-domain
   sudo ln -s /etc/nginx/sites-available/hawkerflow-holding /etc/nginx/sites-enabled/hawkerflow-holding
   sudo nginx -t && sudo systemctl reload nginx
   cd "$HOME/hawkerflow"
   dc() { sudo env APP_UID="$(id -u)" PRODUCTION_SECRET_DIR="$HOME/hawkerflow-private" COMPOSE_PROJECT_NAME=hawkerflow_production docker compose -f compose.production.yaml -f compose.ec2.yaml "$@"; }
   dc stop app mariadb
   ```

   Validate before reloading and stop if validation fails. This preserves the production volume,
   Atlas collections and backups. Check both hostnames: HTTP serves maintenance and HTTPS
   is no longer proxied. The challenge location remains available while the host runs.
   On resumption restore both saved site symlinks, validate both certificates and private
   readiness, then validate/reload Nginx. Leave the trusted-IP include in place.
3. To pause compute, use **AWS EC2 console → Instances → select hawkerflow-production → Instance state → Stop instance**, using the ordinary graceful stop. EBS data persists, but storage and other retained resources can still incur charges. Stopping containers alone does not stop EC2 billing. Do not claim the whole deployment is free just because HTTPS is free. [AWS stop/start guidance](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/Stop_Start.html).
4. A normally allocated public IPv4 can change after stop/start unless an existing static association applies. No paid address was allocated here. Confirm the new public address before resuming: update the restricted Atlas entry, IP-specific Nginx/certificate settings and team URL, reissue the appropriate certificate and recheck both databases. Do not open Atlas to unrestricted access to avoid this step. [AWS addressing](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-instance-addressing.html).
5. Permanent termination is irreversible and can delete the root EBS volume, including Docker data, depending on DeleteOnTermination. Before **any** removal, approve a separate retirement plan, verify off-host restores and preserve the EBS volume/required exports. Inspect retained volumes, snapshots and addresses for ongoing costs in the AWS console. Do not delete Atlas records or backups as part of an EC2 teardown. No termination/delete command is automated here. [AWS termination guidance](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/terminating-instances.html).

This is a single-server academic demonstration with limited monitoring and no high-availability guarantee. Certificate/backup checks and software maintenance remain necessary throughout the presentation period.
