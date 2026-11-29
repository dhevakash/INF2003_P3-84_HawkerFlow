# Phase 8D lightweight validation

Checked 2026-11-29T08:55:45.836435+00:00. All 26 assertions passed.

- PASS: Collector Python syntax
- PASS: Renderer JavaScript syntax
- PASS: Twelve HTTPS statuses match root 200/private 404 expectations
- PASS: Both HTTP redirects match HTTPS host
- PASS: Three verified TLS 1.3 observations
- PASS: Direct domain origin 200
- PASS: Nginx validation and active services
- PASS: Private readiness 200
- PASS: 22 official Cloudflare ranges match
- PASS: Remote checksum matches deployment/nginx/hawkerflow-ip.conf
- PASS: Remote checksum matches deployment/nginx/hawkerflow-domain.conf
- PASS: Remote checksum matches deployment/nginx/cloudflare-realip.conf
- PASS: Four security headers: hawkerflow.app
- PASS: Four security headers: 3.27.224.75
- PASS: Architecture 3600 x 4045, zero render warnings
- PASS: PNG dimensions match
- PASS: Other seven diagram exports unchanged
- PASS: All changed Markdown relative links resolve
- PASS: Staged whitespace
- PASS: 24 staged files exactly match reviewed allowlist
- PASS: No staged private-key material, AWS access keys, MongoDB URIs or JWT tokens
- PASS: 54 private production passwords loaded only in memory
- PASS: All private password values absent from staged text
- PASS: No app, Compose, database, secret or backup paths staged
- PASS: Git blob matches remote checksum: deployment/nginx/hawkerflow-domain.conf
- PASS: Git blob matches remote checksum: deployment/nginx/cloudflare-realip.conf

Commands: `python deployment/ec2/inspect_domain.py --identity PATH_TO_EXISTING_KEY.pem`,
`python -m py_compile deployment/ec2/inspect_domain.py`,
`node --check docs/diagram-tools/render.mjs`,
`node docs/diagram-tools/render.mjs system-architecture.dot`,
`git diff --cached --check`. Assertions additionally check saved HTTP/TLS evidence,
configuration SHA-256 values (including staged blobs), official ranges, diagram
dimensions, document links and the exact staged path allowlist. The architecture
PNG was visually inspected for readable labels and topology.

Staged Git blobs were scanned for private-key material, AWS access keys, MongoDB
URIs, JWT tokens and all 54 retained production password values: zero matches.
Credentials were read only in memory and never printed. This staged-content audit
does not establish that all historical Git content is secret-free.

The first link check correctly identified this not-yet-created validation report;
after creating it, the check passed. The initial architecture renderer reported an
em-dash font-width warning; replacing that label punctuation with ASCII removed it.

## Reviewed changed files

- `.gitignore`
- `README.md`
- `deployment/ec2/inspect_domain.py`
- `deployment/nginx/cloudflare-realip.conf`
- `deployment/nginx/hawkerflow-domain.conf`
- `docs/ARCHITECTURE.md`
- `docs/FINAL_PROJECT_FACTSHEET.md`
- `docs/PHASE7D_AWS_DEPLOYMENT.md`
- `docs/PHASE7E_SECURE_PUBLIC_RELEASE.md`
- `docs/PHASE8C_DEPLOYMENT_HANDOVER.md`
- `docs/PHASE8D_DOMAIN_CONFIGURATION.md`
- `docs/PRODUCTION_DEPLOYMENT_READINESS.md`
- `docs/STATUS.md`
- `docs/TEAM_SETUP.md`
- `docs/diagram-tools/render.mjs`
- `docs/diagrams/README.md`
- `docs/diagrams/render-verification.json`
- `docs/diagrams/system-architecture.dot`
- `docs/diagrams/system-architecture.png`
- `docs/diagrams/system-architecture.svg`
- `evidence/EVIDENCE_INDEX.md`
- `evidence/PHASE8D_COMPLETION.md`
- `evidence/phase8d_inspection.json`
- `evidence/phase8d_validation.md`

No full regression, login/visitor-IP experiment, renewal rehearsal, benchmark or
database fingerprint scan was run. Historical evidence remains unchanged.
