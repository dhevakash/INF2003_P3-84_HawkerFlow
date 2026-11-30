# Phase 8D completion: domain infrastructure synchronisation

Date: 29 November 2026. Primary **https://hawkerflow.app/**; direct fallback
**https://3.27.224.75/**. Infrastructure was manually implemented by the owner.
This work only synchronises selected configuration, diagrams and documentation.

## Independent verification

The [machine-readable inspection](phase8d_inspection.json) was collected at
**2026-11-29 08:50:41 UTC**, based on remote main `fec6633`, on the separate
`phase8d-domain-infrastructure` branch. The three incoming teammate commits were
retained; initial local working tree was clean. No merge into main is requested.

| Check | Actual result |
|---|---|
| Actual Nginx files retrieved | IP site, domain site, Cloudflare trusted-IP include; SHA-256 recorded |
| Enabled sites | Both `hawkerflow` and `hawkerflow-domain`, correct symlink targets |
| Server Nginx validation | `sudo nginx -t`: exit 0, syntax/test successful |
| Services | Nginx and renewal timer active |
| HTTPS anonymous endpoints | Both hosts: `/` 200; `/api/ready`, `/api/health`, `/docs`, `/redoc`, `/openapi.json` 404 |
| HTTP redirects | Both hosts: 301 to their corresponding HTTPS URL |
| TLS validation | Cloudflare edge, direct domain origin with SNI, direct IP: trusted certificate/date/hostname checks passed; TLS 1.3 |
| Direct domain origin | HTTP/1.1 200 with domain Host/SNI, bypassing DNS proxy |
| Cloudflare response | `server: cloudflare`, actual collector edge SIN; owner earlier observed SYD |
| Headers | HSTS, nosniff, referrer policy, frame denial retained on both HTTPS roots |
| Private application readiness | Loopback readiness HTTP 200; no response records collected |
| Trusted ranges | All 22 entries match current official lists (15 IPv4, seven IPv6) |
| Renewal configuration | Certbot 5.10.0, four daily checks, unrestricted `renew --quiet`, validation/reload hook |

14 ordinary endpoint GETs plus one direct-origin GET were used, with three explicit
TLS checks. The HTTP collector uses **HTTP/1.1**; it does not independently establish
HTTP/2 support. Response bodies, cookies, account information and access logs were
not saved. This is not a new full regression, performance experiment or data audit.

Owner-reported only: Cloudflare DNS/Proxied/TTL/Full (strict) dashboard settings;
domain purchase, registration/renewal prices and auto-renew status; both certificate
renewal rehearsals with hooks; earlier HTTP/2/SYD response; browser authentication;
unchanged AWS and database configurations. These are explicitly separated in the
JSON. No Cloudflare account API access was used.

## Deliverables and scope

- Added actual public configuration: `deployment/nginx/hawkerflow-domain.conf` and
  `deployment/nginx/cloudflare-realip.conf`. Existing IP file exactly matches the
  server after LF normalisation and needs no semantic change.
- Added reproducible read-only `deployment/ec2/inspect_domain.py` and the JSON above.
- Added [configuration, renewal and DNS-only rollback guide](../docs/PHASE8D_DOMAIN_CONFIGURATION.md).
- Updated README, current status, teammate setup, production preparation/AWS guide,
  operations runbook, architecture notes, factsheet, diagram catalogue and evidence index.
- Updated architecture DOT, SVG, high-resolution PNG and render manifest; the other
  seven diagrams remain unchanged. Renderer accepts an optional diagram filename.
- Added only the specific sanitised Phase 8D JSON to the Git ignore allowlist.

Historical Phase 7 evidence and Phase 8A–8C work remain intact. Earlier single-site
shutdown instructions now include both proxy sites. Future app updates are warned
against replaying one-time Nginx provisioning or overwriting manual domain settings.

## Final local checks and security

See [lightweight validation](phase8d_validation.md) for actual syntax, checksum,
endpoint expectations, diagram rendering, document-link and staged-content audit
results. Only the named infrastructure/docs/diagram/evidence paths are staged.
No private keys, certificate private material, credentials, backups, database exports,
response bodies or sensitive logs are included. No application files changed.

No production writes, deployment, certificate renewal, Nginx reload, container
build/restart, database modification, credential rotation, AWS/Cloudflare change or
benchmark was performed. No new database preservation claim is inferred from merely
reading readiness; the earlier preservation evidence remains historical.

## Limitations and handover

Direct IP bypass remains intentional; ranges require maintenance; future unattended
renewals and visitor-IP restoration remain unverified; EC2 IP can change after
stop/start; AWS charges continue; domain auto-renew is disabled. Dashboard settings
and Phase 8C deployment revision were not independently verified. The reported
authentication rendering flicker remains with the Phase 8B–8C teammate.

Ready for branch review. Push the separate branch without force and do not merge into
main. Commit hash and verified branch link are supplied in the GitHub handover. Stop
after that handover; no deployment follows this documentation synchronisation.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `fec6633` | `592db3d1f8ea8e7d85cfc599a50c1f60375102ac` |
