# Phase 8D: domain and Cloudflare configuration

Primary: **https://hawkerflow.app/**. Direct fallback: **https://3.27.224.75/**.
The infrastructure owner implemented this manually. This phase only retrieves public
configuration, performs read-only checks and synchronises documentation on a separate
Git branch. It does not deploy the Phase 8C application candidate or change production.
See [actual evidence](../evidence/phase8d_inspection.json) and [completion](../evidence/PHASE8D_COMPLETION.md).

## Ownership and operating scope

Owner-reported Cloudflare Registrar purchase: 29 November 2026, US$8.20 before
applicable taxes, one-year registration, automatic domain renewal disabled, quoted
renewal US$14.20/year. These billing/account settings were not independently inspected.
The domain requires a separate manual renewal decision before expiry in November 2027.
Certificate renewal does not renew domain registration. No additional paid Cloudflare
service is reported; AWS hosting costs continue. This phase purchased nothing.

Owner-reported DNS is `A @ -> 3.27.224.75`, Proxied, TTL Auto, SSL/TLS **Full (strict)**.
Cloudflare manages browser-facing HTTPS. Nginx independently serves a publicly trusted
Let's Encrypt domain certificate for the Cloudflare-to-origin connection. These are
different certificates: both were independently chain/hostname/date validated.
[Full (strict) requirements](https://developers.cloudflare.com/ssl/origin-configuration/ssl-modes/full-strict/).

EC2, MariaDB and Atlas remain as previously deployed according to the owner; this
phase does not audit records or alter them. Local Compose remains independent and
the owner's local app stays stopped. Production source revision was not reconciled
with the Phase 8C candidate; a Git push is not a deployment.

## Exact Nginx configuration

The following repository files are byte-for-byte UTF-8/LF copies of the inspected
server files; their SHA-256 checksums are recorded in the evidence:

| Repository file | Actual server path | Scope |
|---|---|---|
| [hawkerflow-ip.conf](../deployment/nginx/hawkerflow-ip.conf) | `/etc/nginx/sites-available/hawkerflow` | Existing default IP HTTP/HTTPS servers and shared login limit zone |
| [hawkerflow-domain.conf](../deployment/nginx/hawkerflow-domain.conf) | `/etc/nginx/sites-available/hawkerflow-domain` | Domain HTTP redirect, ACME webroot, HTTPS proxy |
| [cloudflare-realip.conf](../deployment/nginx/cloudflare-realip.conf) | `/etc/nginx/conf.d/cloudflare-realip.conf` | Trusted Cloudflare IPv4/IPv6 ranges and real-IP header |

Enabled symlinks are `sites-enabled/hawkerflow` and `sites-enabled/hawkerflow-domain`,
each targeting its corresponding file above. The IP file defines the shared
`hawkerflow_login` zone **once**; the domain file reuses it. Do not duplicate the zone
or disable the IP file without relocating that shared definition deliberately.
Both sites proxy to `http://127.0.0.1:8080`, overwrite forwarded headers, limit login
and signup to 5 requests/minute with burst 5, cap request bodies at 1 MiB, and retain
HSTS, nosniff, referrer policy and frame denial. Private health/readiness are generic
404 responses; API docs are also externally unavailable. FastAPI and MariaDB remain
behind the existing deployment boundary; no Compose/network settings changed here.

The trusted-IP include has 15 IPv4 and seven IPv6 ranges and
`real_ip_header CF-Connecting-IP`. All 22 match the official lists at inspection.
Only trusted peers should supply this header; the include is global to both sites.
Actual visitor-IP restoration was **not** independently verified. No sensitive access
logs were collected. [Header semantics](https://developers.cloudflare.com/fundamentals/reference/http-headers/#cf-connecting-ip),
[official ranges](https://www.cloudflare.com/ips/).

For future approved updates, preserve both sites, this include and `/etc/letsencrypt`.
Do not replay `prepare_ip_https.sh`, `enable_public_https.sh` or initial server
provisioning against this working installation. App-only updates need no Nginx copy.
If restoring Nginx configuration later, review/diff all three files first, preserve
both symlinks and the single limit zone, then run `sudo nginx -t` before any authorised
reload. Never overwrite server configuration merely because a source archive was copied.
The [Phase 8C handover](PHASE8C_DEPLOYMENT_HANDOVER.md) still requires separate approval
for application deployment; no deployment commands were executed in this phase.

## Certificates and renewal

| Lineage | Origin expiry observed, UTC | Role |
|---|---|---|
| `hawkerflow-ip` | 5 December 2026 21:51:30 | Direct IP, short-lived certificate |
| `hawkerflow-domain` | 27 February 2027 07:25:40 | Domain origin certificate |

Certbot is `/opt/hawkerflow-certbot/bin/certbot`, version 5.10.0. Shared HTTP-01
webroot: `/var/www/hawkerflow-acme`. Each site exposes `/.well-known/acme-challenge/`
on port 80 without the normal redirect. Preserve challenge reachability through
Cloudflare; future cache/WAF/redirect changes must not intercept ACME validation.
Certificate material stays only on the server; Git contains path references, never keys.

The active `hawkerflow-certbot-renew.timer` checks at 00:00, 06:00, 12:00 and 18:00 UTC,
with up to 15 minutes random delay and persistent scheduling. Its service calls
`certbot renew --quiet` for **all** due lineages. The deploy hook runs `nginx -t`
then reloads Nginx. The service description still mentions the IP certificate but
its command is not restricted to that certificate. Cloudflare edge TLS is separately
managed by Cloudflare. Owner reports both renewal dry runs, including hooks, passed;
they were not repeated here. No certificates were issued, replaced or force-renewed.

Read-only routine checks on the server:

```bash
sudo nginx -t
systemctl is-active nginx hawkerflow-certbot-renew.timer
systemctl list-timers hawkerflow-certbot-renew.timer
systemctl show hawkerflow-certbot-renew.service -p Result -p ExecMainStatus
sudo /opt/hawkerflow-certbot/bin/certbot certificates
sudo openssl x509 -in /etc/letsencrypt/live/hawkerflow-domain/cert.pem -noout -dates
sudo openssl x509 -in /etc/letsencrypt/live/hawkerflow-ip/cert.pem -noout -dates
curl --fail --silent http://127.0.0.1:8080/api/ready
```

A future **separately scheduled/approved** rehearsal can use `certbot renew --cert-name
hawkerflow-domain --dry-run --run-deploy-hooks` and the equivalent for `hawkerflow-ip`.
These are not read-only checks: deploy hooks can reload Nginx. Do not run them as part
of this synchronisation or use `--force-renewal`. Monitor both expiry dates; future
unattended renewals have not yet been observed. Inspect failure logs privately.

## Reproduce this read-only inspection

From the repository root with Python and existing `certifi` installed:

```powershell
python deployment/ec2/inspect_domain.py --identity 'PATH_TO_EXISTING_KEY.pem'
node docs/diagram-tools/render.mjs system-architecture.dot
```

The collector uses strict SSH host checking, exports only three selected Nginx files,
reads selected service/public certificate metadata, checks anonymous endpoints and
verifies TLS with Certifi. It writes `evidence/phase8d_inspection.json` and refreshes
the three local configuration copies. Review differences before committing. It does
not log in, query records, export keys, restart services or alter remote files.
The renderer uses the existing installed/pinned diagram dependencies; only the
architecture exports and their manifest entry are regenerated.

## Controlled rollback to DNS-only (instructions, not executed)

1. In the existing Cloudflare DNS record for the apex, confirm the current EC2 origin
   IPv4, then change **Proxied** to **DNS only**. Keep the record, domain registration,
   nameservers and Full (strict) setting; purchase nothing.
2. Wait for DNS/cache propagation. The browser then reaches the existing domain
   Nginx site directly, using `hawkerflow-domain`, not the Cloudflare edge certificate.
   Verify `https://hawkerflow.app/`, the preserved headers and private endpoint 404s.
3. Keep both Nginx sites, the trusted-IP include, both certificates and the renewal
   timer unchanged. Direct requests are not from a trusted Cloudflare range, so Nginx
   should use the direct peer address. Actual visitor-IP behaviour still needs checking.
4. If needed, use `https://3.27.224.75/` while investigating. Restore **Proxied** only
   after origin TLS and normal checks pass. The two hostnames use separate host-only
   cookies; sign in separately. No credential, cookie or database synchronisation is implied.

## Remaining limitations

- Direct IP access intentionally bypasses Cloudflare protection. DNS-only also bypasses it.
- Cloudflare IP ranges need periodic comparison with the official lists and a reviewed
  update/test/reload if changed; no automatic updater was introduced.
- Future unattended renewals and actual visitor-IP restoration remain unverified.
- EC2 public IPv4 may change after stop/start; update the origin A record, fallback
  server name/certificate, Atlas allowlist and authorised deployment references as needed.
- Domain ownership does not eliminate AWS hosting costs. Auto domain renewal is disabled.
- Browser authentication was owner-verified, not retested here. The later Phase 8C
  HF8B-06 refresh fix is retained in the integrated candidate; production deployment
  remains pending. The Phase 8D completion report preserves its original scope.
