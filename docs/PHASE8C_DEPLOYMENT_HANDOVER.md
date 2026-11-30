# Phase 8C infrastructure-owner handover

**Executed release:** the integrated application was deployed in
[Phase 8F](../evidence/PHASE8F_FINAL_PRODUCTION_RELEASE.md), including HF8B-06.
The procedure below is retained for context. Current active source is
`/home/ubuntu/hawkerflow-releases/3f914e2`; use the final report's rollback image
and preserve both databases/Nginx sites. Do not replay deployment unnecessarily.

Phase 8C is on `main`. The initial tested application commit was `ab086e03100ab59652c7d586d9d332beddb3b2d5`. The HF8B-06 refresh follow-up is included at `476f2dfbaab2cff9d382bcd10cc6fdc856c09a77`, with [separate regression evidence](../evidence/PHASE8C_REGRESSION_RESULTS.md#hf8b-06-refresh-follow-up). Review the final integrated revision before release.

**Phase 8D infrastructure notice:** primary https://hawkerflow.app/, direct
fallback https://3.27.224.75/. Preserve both Nginx sites, the Cloudflare real-IP include
and both certificates during any separately approved app update. See [current
configuration](PHASE8D_DOMAIN_CONFIGURATION.md). The final integration retains both
workstreams; merging/pushing the candidate does not deploy it.

## Scope and files

HF8B-01 clarifies operational contact versus login email. HF8B-02 enforces report years 1001–9998 on both boundaries. HF8B-03 through HF8B-05 repair test isolation and stale assertions. HF8B-06 prevents the homepage flash while the browser checks an existing session. See [completion details](../evidence/PHASE8C_COMPLETION.md). No application dependency, schema, migration, data conversion, seed, runtime secret, deployment configuration or Nginx change is needed. Production needs an app-only update to release the application corrections.

Exact changed paths against the handover baseline:

```text
README.md
app/reporting.py
app/static/app.js
app/static/experience.js
app/static/index.html
app/static/style.css
database/nosql/README.md
docs/ACADEMIC_REQUIREMENTS_AUDIT.md
docs/ADVANCED_QUERIES.md
docs/ARCHITECTURE.md
docs/DEMO_WALKTHROUGH.md
docs/FINAL_PERFORMANCE_EVIDENCE.md
docs/FINAL_PROJECT_FACTSHEET.md
docs/FINAL_REPORT_CORRECTIONS.md
docs/MASTER_TECHNICAL_EVALUATION.md
docs/PHASE7D_AWS_DEPLOYMENT.md
docs/PHASE8C_DEPLOYMENT_HANDOVER.md
docs/ROLE_PERMISSIONS.md
docs/TESTING.md
docs/VERIFIED_PROJECT_FACTS.md
docs/diagrams/README.md
evidence/EVIDENCE_INDEX.md
evidence/PHASE8A_COMPLIANCE_MATRIX.md
evidence/PHASE8A_DISCREPANCY_REGISTER.md
evidence/PHASE8A_FACT_CHECK.md
evidence/PHASE8B_BUG_REGISTER.md
evidence/PHASE8B_TEST_MATRIX.md
evidence/PHASE8B_TEST_REPORT.md
evidence/PHASE8C_COMPLETION.md
evidence/PHASE8C_REGRESSION_RESULTS.md
evidence/phase8c_canonical_performance_sha256.json
tests/integration/test_backend_roles_real.py
tests/test_reporting.py
tests/ui/auth-persistence.test.mjs
tests/ui/experience.test.mjs
tests/ui/package.json
tests/ui/real-api.test.mjs
```

## Before an approved deployment

1. Approve the candidate and review any newer teammate changes. Record the approved commit, prior deployed source location/revision, running app image ID and Compose project name. Keep the previous release source and image available for rollback.
2. Tell the team to pause demo writes during backup and rollout. Take a fresh encrypted MariaDB logical backup from the existing production service, and a fresh BSON-preserving Atlas export of the application collections through the owner's existing approved backup path. Check archive checksums and authenticated decryption with the off-host recovery key. Verify restoration in isolated targets as appropriate. Keep backups, exports, manifests with confidential material and recovery keys outside Git. Refer to the [7E approved backup procedure](PHASE7E_SECURE_PUBLIC_RELEASE.md#verification-fixtures-and-backups) and [earlier restore rehearsal](PHASE7B_BACKUP_RESTORATION.md).
3. Stage the clean approved source in a separate release directory on the existing server. Preserve the existing project name, mounted secret directory, Nginx, Certbot, MariaDB volume and Atlas configuration.

## App-only update

For the owner to run after approval, from the new source directory on the existing EC2 host. Use the actual existing production runtime UID and secret directory from the deployed runbook. The values below follow the Phase 7E deployment.

```bash
dc() {
  sudo env APP_UID="$(id -u)" PRODUCTION_SECRET_DIR="$HOME/hawkerflow-private" \
    COMPOSE_PROJECT_NAME=hawkerflow_production docker compose \
    -f compose.production.yaml -f compose.ec2.yaml "$@"
}
dc config --quiet
dc ps app mariadb
dc build app
dc up -d --no-deps app
dc ps app mariadb
dc exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/ready', timeout=8).status)"
```

Wait for private readiness and inspect a redacted startup log. Use the existing HTTPS URL and designated team accounts for the post-deployment checks. This release has no migration or seed step. Retain both database stores.

## Rollback and verification

If readiness or a core smoke check fails, pause demo traffic. From the preserved prior source directory, use the same `dc` function, confirm the same production project/volume, and run `dc build app` followed by `dc up -d --no-deps app`. If the previous build cannot be reproduced, use the recorded prior image through the owner's existing image rollback procedure. Verify readiness and browser flows again. A code rollback reuses the current stores. Restore data only for a separately diagnosed data incident with an approved recovery plan.

- Confirm FastAPI and MariaDB are healthy and the private readiness check covers both stores.
- Confirm a browser trusts HTTPS and HTTP redirects as documented. Check the present certificate expiry and scheduled renewal. Public diagnostics should remain restricted.
- Sign in with designated Customer, Staff and Admin accounts, refresh, and verify the pending screen leads directly to the workspace, protected navigation works and logout returns to sign-in. Inspect session-cookie attributes without copying values.
- Verify **Contact email** in Customers, and Admin-only Accounts. Use read-only report filters to check 422 for year 9999 and normal results for a supported date range.
- Check order history, stock forecast, feedback insights and Yelp results against a known existing fixture. Record any legitimate count changes since the old release baseline.
- Keep rollback assets until the owner signs off. DNS work remains separate.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `3f914e2` | `5c07ff05cb64971ee54f2f19d95e1882c1448153` |
| `476f2dfbaab2cff9d382bcd10cc6fdc856c09a77` | `c311af04dea5fb753d408f5aab346b316bb3edaa` |
| `ab086e03100ab59652c7d586d9d332beddb3b2d5` | `00353cf2db45bc594e800b8805aa8ae5d83b47fc` |
