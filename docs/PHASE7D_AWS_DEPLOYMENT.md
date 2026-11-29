# Phase 7D AWS deployment and recovery runbook

## Current endpoint preservation notice (Phase 8D)

Primary: https://hawkerflow.app/ via Cloudflare. Direct fallback: https://3.27.224.75/.
This is a historical deployment procedure. Future approved app-only updates must preserve
both Nginx sites, the Cloudflare real-IP include and both certificate lineages; do not
replay initial Nginx/HTTPS provisioning. See [Phase 8D](PHASE8D_DOMAIN_CONFIGURATION.md).

Historical checkpoint. For the later public release see [Phase 7E](PHASE7E_SECURE_PUBLIC_RELEASE.md).
For an approved update to the existing deployment see the [Phase 8C handover](PHASE8C_DEPLOYMENT_HANDOVER.md).

Executed 2026-11-29 on the approved existing EC2 t4g.small ARM64 Ubuntu 24.04 host. This records the actual sequence and paths; it is **not an instruction to rerun destructive restoration or initial preparation on the already deployed host**. Current state: app and MariaDB healthy privately, Atlas connected, public Nginx holding response 503. See [completion/evidence](../evidence/PHASE7D_COMPLETION.md). Production launch remains Phase 7E.

## Local prerequisites and read-only checks

Use the existing authorised private key without copying it into this repository or changing its ACL. All SSH/SCP operations used BatchMode and StrictHostKeyChecking. Preserve the known-host entry; do not disable host-key validation. From repository-root PowerShell:

```powershell
python scripts/phase7d_atlas_network_probe.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --output evidence/phase7d_atlas_network_probe_active.json
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/inspect_server.py --interpreter python3 --output evidence/phase7d_server_before.json
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/prepare_atlas_probe.sh --output evidence/phase7d_probe_preparation.json
```

The probe runtime is an isolated venv, with pinned PyMongo/dnspython, not a change to app dependencies. Securely copy the existing Atlas secret **file**, never a literal URI in a command, into `~/hawkerflow-private/mongo_atlas_uri` (directory 0700, file 0600). Copy `scripts/check_atlas_connection.py` to `~/hawkerflow-staging/`. Then:

```powershell
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/check_atlas.sh --output evidence/phase7d_atlas_authentication.json
```

Do not continue if verified TLS/authentication/read permissions fail. Never disable certificate validation. For this run, the user had added only the approved server IPv4 `/32` to the correct Atlas project's IP Access List. A laptop-to-Atlas TLS failure was avoided by comparing a local snapshot with the authenticated **EC2** snapshot, without changing the allowlist or weakening TLS.

## Quiesce, snapshot, back up and encrypt

The executed backup step stopped only local app writes; local database containers and volumes were retained:

```powershell
docker desktop start --detach
docker compose stop app
docker compose up -d mariadb mongo
docker compose run --rm --no-deps -v "${PWD}/evidence:/code/evidence" app python -m scripts.phase7b_snapshot --output evidence/phase7d_source_before.json
docker compose run --rm --no-deps -v "${PWD}/evidence:/code/evidence" app python -m scripts.audit_customer_email_reconciliation --output evidence/phase7d_customers_before.json
python scripts/phase7b_backup.py
docker compose run --rm --no-deps -v "${PWD}/evidence:/code/evidence" app python -m scripts.phase7b_snapshot --output evidence/phase7d_source_after_backup.json
python -m scripts.encrypt_deployment_backup --manifest backups/phase7b_manifest_20261129T061429Z.json --output backups/phase7d_deployment_20261129T061429Z.hfenc
```

The backup command generates its own timestamp; the filename above is the actual completed run. Future runs must use their new manifest, not silently reuse this one. `cryptography` was already installed locally; it was not added to application requirements. Encryption uses an exclusive-create output, authenticates the version header, verifies a roundtrip and rejects deliberately modified ciphertext. Recovery key: ignored/private `backups/phase7d_backup_recovery.key`. Never upload it to EC2 or publish it. Keep an independent secure recovery-key copy: losing it makes encrypted archives unrecoverable.

Local SQL/Mongo contents and Atlas must match before writes are permitted. SQL dumps preserve the application's schema/data, not the MariaDB system user database: destination credentials are newly generated. The dump includes all 50 approved name/email reconciliations. Do not rerun seed scripts or replace loyalty balances.

## Prepare the existing server

```powershell
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/prepare_server.sh --output evidence/phase7d_server_preparation.json
```

This installs official Docker packages/Nginx, applies updates, adds a 1 GiB swap file only if assessed RAM/swap/disk conditions require it, and creates a public HTTP 503 holding site. It configures UFW before launch. **Initial-deployment script only:** it reinstates the holding site and can apply updates; do not replay after Phase 7E as a routine health check.

From a **fresh SSH connection**, verify access and cancel the scheduled firewall rollback:

```bash
sudo systemctl stop hawkerflow-firewall-rollback.timer
```

The successful fresh connection and inactive timer are verified in evidence. No extra disk, Elastic IP or paid service was provisioned. Existing SSH key access and password-disabled settings were preserved.

## Package and securely transfer

```powershell
python -m scripts.package_ec2_application
```

The generated archive is `backups/phase7d_application_20261129.tar.gz`; its SHA-256 and 61 file hashes are in `evidence/phase7d_transfer_manifest.json`. The package uses current local files, including approved uncommitted deployment changes, rather than assuming GitHub is current. Exclusive creation intentionally prevents accidental overwrite. Review/update date-specific scripts and manifests before any future deployment.

Use SCP with the existing identity, `-o BatchMode=yes -o StrictHostKeyChecking=yes`, to send these files separately:

| Destination under server home | Source / handling |
| --- | --- |
| `hawkerflow-staging/` (0700) | Application tar, transfer manifest, SQL backup and its backup manifest, `phase7d_source_before.json`, `phase7d_customers_before.json` |
| `hawkerflow-encrypted-backups/` (0700) | Encrypted database bundle and its `.manifest.json`, mode 0600 |
| `hawkerflow-private/` (0700) | Existing Atlas URI file, mode 0600; no SSH key or recovery key |

```powershell
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/unpack_release.py --interpreter python3 --output evidence/phase7d_transfer_verification.json
```

Extraction rejects unexpected paths/file types/checksums, refuses existing destination files and generates three new mode-0600 production secret files outside the app directory. It is not an in-place upgrade/rotation script. `APP_UID` matches the private file owner. Runtime secret values never appear in arguments or evidence.

Back up the four runtime secret files off-host as an encrypted SSH TAR stream, without writing plaintext copies locally:

```powershell
python scripts/backup_ec2_runtime_secrets.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --output backups/phase7d_runtime_secrets_20261129.hfenc
```

Transfer this encrypted bundle and its manifest to the server encrypted-backups directory as well. Local encrypted copies are off-host recovery material; EC2 copies alone are not off-host backups. Do not copy the recovery key there.

## Native build, compare, restore and verify

```powershell
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/build_application.sh --output evidence/phase7d_arm64_build.json
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/verify_native_image.sh --output evidence/phase7d_native_verification.json
```

Retrieve the sanitized Atlas snapshot `~/hawkerflow/evidence/phase7d_atlas_before.json` and compare all three collections against the local snapshot: counts, BSON-aware fingerprints, indexes, validators, validation levels/actions. Actual comparison: `evidence/phase7d_atlas_consistency.json`, all match. Do not overwrite Atlas to resolve an unapproved discrepancy.

```powershell
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/restore_database.sh --output evidence/phase7d_restore_execution.json
```

**The restore command is only for the originally empty production database.** The underlying restore helper validates the checksum and refuses a populated destination. The actual target patch is 11.4.14, source 11.4.13; records, all 14 table definitions/constraints/indexes, next auto-increment values, two views and customer identity hashes match. Never delete the production volume to make this command run again.

The initial verification helpers were then given the optional `--base-url http://app:8000` parameter for tests from a one-off container. SCP the current `scripts/verify_ec2_operations.py` and `scripts/verify_phase5c_atlas_app.py` into the corresponding server script paths before running:

```powershell
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/start_and_verify.sh --output evidence/phase7d_start_and_verify.json
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/finalise_transfer.py --interpreter python3 --output evidence/phase7d_transfer_final_execution.json
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/collect_runtime.py --interpreter python3 --output evidence/phase7d_runtime_collection.json
python scripts/check_ec2_public_boundary.py --host 3.27.224.75 --output evidence/phase7d_public_boundary.json
```

The verifier performs small reversible fixtures; do not run while uncontrolled production writes occur. It verifies full preservation afterwards. The finaliser checks both encrypted copies and removes only the known, checksum-verified plaintext SQL staging copy. It records final hashes including the two helper updates; all other application sources must match the original manifest.

Copy sanitized server evidence from `~/hawkerflow/evidence/phase7d_*.json` into the local evidence directory. Then:

```powershell
docker compose run --rm --no-deps -v "${PWD}/evidence:/code/evidence" app python -m scripts.phase7b_snapshot --output evidence/phase7d_source_final.json
python -m scripts.verify_phase7d_evidence
```

Do not print full Docker inspect/config environments or secret files. The collector uses an explicit safe metadata whitelist and records log counts/categories without bodies.

## Routine private operation

On EC2, define this wrapper for the existing stack; **never combine these files with development Compose**:

```bash
cd "$HOME/hawkerflow"
dc() {
  sudo env APP_UID="$(id -u)" PRODUCTION_SECRET_DIR="$HOME/hawkerflow-private" \
    COMPOSE_PROJECT_NAME=hawkerflow_production docker compose \
    -f compose.production.yaml -f compose.ec2.yaml "$@"
}
dc ps
curl --fail --silent http://127.0.0.1:8080/api/ready
```

The current HTTP app is for private readiness/API checks only. Do not disable Secure cookies for an HTTP browser test. The app retains Secure, HttpOnly, SameSite=strict cookies in production; browser/session verification must use HTTPS in Phase 7E. Public Nginx should still return 503. No local MongoDB service is needed on the server.

## Recovery and Phase 7E

If verification fails, keep/reinstate the public holding site and stop only the production app (`dc stop app`). Preserve the persistent SQL volume and Atlas collections. Diagnose with redacted readiness/metadata; do not reseed or recreate volumes. Restore backup rehearsal should use a new isolated database or separately named volume; never restore over live data without an approved recovery plan.

To recover the encrypted database TAR on the authorised local machine into a new private output:

```powershell
python -m scripts.encrypt_deployment_backup --output backups/phase7d_deployment_20261129T061429Z.hfenc --key-file backups/phase7d_backup_recovery.key --decrypt-to backups/phase7d_recovered_database.tar
```

The same command with the runtime-secret archive and a different private output recovers its four secret files. Authentication failure must stop recovery; never ignore it. Keep recovered plaintext restricted and out of Git, extract only expected plain-file members, and verify the original backup checksums before any restore. Decryption roundtrip/tamper checks passed during encryption; no second production restoration was performed.

Current local SQL/Mongo remain fallback copies, not replicas. Restarting the local app or changing the URI does not reconcile subsequent writes. Compare and explicitly approve a synchronisation plan before any rollback/cutover involving new records. Preserve secrets for recovery: changing password files alone does not rotate users in an existing MariaDB volume, and changing JWT signing material invalidates existing sessions.

Phase 7E requires a chosen domain, DNS A record, free HTTPS certificate, renewal test, production-only demo-account credential rotation/deactivation, trusted-proxy/browser checks, login throttling verification and scheduled encrypted off-host backups. Retain the holding site until these are complete. Do not expose an interim HTTP login or disable cookie security to work around missing HTTPS. No cloud resources were purchased and no public launch was performed in Phase 7D.
