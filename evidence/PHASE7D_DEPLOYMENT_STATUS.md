# Phase 7D AWS EC2 deployment checkpoint

**Later update:** Phase 7E has completed trusted IP HTTPS and production credential rotation. The current public release is https://3.27.224.75/; see [Phase 7E](PHASE7E_COMPLETION.md). Both checkpoint descriptions below are retained as historical phase boundaries.

**Superseded checkpoint, updated 2026-11-29:** The user confirmed the Atlas entry is Active and explicitly resumed deployment. Phase 7D is now complete for restricted operation: the application and restored MariaDB are healthy on EC2 with verified Atlas access. Public Nginx still returns 503; HTTPS and password rotation remain Phase 7E gates. See the [completion report](PHASE7D_COMPLETION.md) and [AWS runbook](../docs/PHASE7D_AWS_DEPLOYMENT.md). The text below is retained as historical evidence of the initial pause, not current status.

Original checkpoint recorded 2026-11-29 (Asia/Singapore). The deployment target is AWS EC2, not Oracle Cloud. No application or database had been deployed at that initial checkpoint.

## Actual host verification

SSH succeeded using the existing private key through the authorised Windows account with strict known-host checking and batch mode. Key contents were not read into scripts, copied, printed or permission-modified. The reproducible redacted inspector is `deployment/ec2/inspect_server.py`; `scripts/phase7d_remote.py` sends reviewed script text over SSH stdin. Evidence is `evidence/phase7d_server_before.json`.

| Item | Measured result |
| --- | --- |
| OS | Ubuntu 24.04.5 LTS |
| Architecture | aarch64 / ARM64 |
| Instance type and region | t4g.small, ap-southeast-2 (IMDSv2 identity-document check) |
| CPU | 2 logical CPUs |
| RAM visible to Linux | 1,924,116,480 bytes |
| Available RAM at inspection | 1,523,392,512 bytes |
| Swap | 0 bytes |
| Root filesystem | 30,083,776,512 bytes total; 27,651,100,672 bytes free |
| Host Python | 3.12.3 |
| Kernel | 7.0.0-1018-aws |
| SSH | Active, port 22, public-key authentication enabled, password and keyboard-interactive authentication disabled |
| Root SSH setting | `without-password` (key-only root login is not disabled by this setting) |
| Docker / Nginx | Not active/installed as services at inspection |
| Host firewall | UFW inactive; initial iptables/ip6tables policies ACCEPT |
| Reboot marker | Absent at inspection |

The user's encrypted gp3 volume, security-group restrictions and IMDSv2 enforcement are supplied configuration claims; this audit confirmed a successful IMDSv2 request, not the AWS account's complete security-group, EBS-encryption or metadata-enforcement configuration. The initial shell-only SSH inspection had a quoting failure in its SSH-settings filter; the subsequent Python inspector produced the authoritative settings above.

## Atlas prerequisite

`scripts/phase7d_atlas_network_probe.py` reads only the hostname from the existing local Atlas secret, sends no URI/password to the VPS, resolves SRV records there and attempts verified TLS. The 3 discovered nodes were TCP-reachable, but all 3 rejected TLS with `TLSV1_ALERT_INTERNAL_ERROR`. No MongoDB authentication or document query was performed from the VPS. Evidence: `evidence/phase7d_atlas_network_probe.json`.

This error alone does not prove an absent allowlist entry. Before proceeding, the user must check the correct Atlas project's **Network Access → IP Access List**, add or confirm **3.27.224.75/32**, and wait until the entry is Active. Use a descriptive comment such as `HawkerFlow AWS EC2 production Sydney`. Preserve existing restricted entries; never enable unrestricted access. Re-run the probe once the entry is active; if TLS still fails, investigate TLS/network/service causes without disabling certificate verification.

## Work performed and current boundary

Read the approved request, inspected the current local files and production configuration, verified SSH/host resources/security, and ran public DNS/TLS tests. The runtime source remains the current local workspace, including uncommitted changes. The private key is outside the repository. No package installation, security update, swap/firewall change, production secret generation, file transfer, image build, SQL restoration, Atlas write or operational data mutation has occurred.

Local Docker Engine was unavailable. A launch attempt at a conventional installation path failed because that executable path is absent; Docker Desktop CLI was subsequently found and its supported `start` command checked. No database container/volume was reset or deleted. Fresh backup and local/Atlas consistency checks remain pending, so older snapshots must not be presented as a fresh cutover source.

## Reproduction commands executed

From the repository root in PowerShell (replace the private-key path with the existing authorised path; never print/copy its contents):

```powershell
python scripts/phase7d_remote.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --script deployment/ec2/inspect_server.py --interpreter python3 --output evidence/phase7d_server_before.json
python scripts/phase7d_atlas_network_probe.py --identity 'PATH_TO_EXISTING_KEY.pem' --host ubuntu@3.27.224.75 --output evidence/phase7d_atlas_network_probe.json
docker compose ps --format '{{.Service}} {{.State}} {{.Health}}'
docker desktop start --help
```

Both read-only Python probes ran successfully and produced the results above; the Docker Compose query could not reach its local engine. All three new Python files passed syntax parsing. No commit or push occurred.

## Pending continuation after manual Atlas confirmation

1. Recheck verified Atlas TLS, then perform credential/access checks using the existing mounted-secret verifier.
2. Prepare EC2 with security updates, native Docker/Compose, modest resource limits and an assessed swap file on existing storage. Add a host firewall with the current SSH connection permitted before enabling it; verify a new SSH connection immediately.
3. Start only the existing local database services as needed, quiesce writes, capture fresh fingerprints, backups, customer identity checks and local/Atlas comparison; create and verify an encrypted off-host backup before cutover.
4. Transfer a minimal archive of current local application files with checksum inventory. Transfer runtime secrets and restricted deployment backup separately.
5. Restore into an empty production volume, verify all 14 tables/two views and complete content/schema preservation, build natively and check imports/readiness/resource use with lightweight fixtures.
6. Keep application access private/restricted. Phase 7E requires a domain/DNS decision, HTTPS configuration and certificate renewal checks, plus production demonstration-account credential rotation before public traffic.

**This is a checkpoint report, not Phase 7D completion.** Deployment is explicitly paused by the user while the team prepares presentation materials. An active Atlas entry alone does not resume it; wait for the user's approval after the GitHub release.

References: [Atlas IP access list](https://www.mongodb.com/docs/atlas/security/ip-access-list/), [Atlas connection troubleshooting](https://www.mongodb.com/docs/atlas/troubleshoot-connection/), [Docker on Ubuntu](https://docs.docker.com/engine/install/ubuntu/).
