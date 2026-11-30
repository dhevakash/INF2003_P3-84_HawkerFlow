# Phase 7C lightweight deployment compatibility audit

Completed 2026-11-26 (Asia/Singapore). **Audit ready for review; deployment awaits the actual VPS connection details.** No application features, operational records, database configuration or deployment resources were changed. No build, benchmark, commit or push was performed.

## Findings

- Both production upstream images publish native Linux ARM64/v8 artifacts. Current manifests identify Python 3.12.16 slim/trixie and MariaDB 11.4.13 noble. Docker supports Ubuntu 24.04 ARM64. The existing Compose/Dockerfile does not force amd64.
- All 33 exact Python pins have published CPython 3.12/aarch64 manylinux wheels or platform-independent wheels. Architecture-sensitive wheel families are pydantic-core, greenlet, PyMongo, SQLAlchemy and optional charset-normalizer acceleration. The source scan found no architecture-specific binaries under `app/`.
- Logical MariaDB SQL dumps are portable across the proposed architectures. The recorded source is 11.4.13; the current target image is the same release. Actual ARM64 imports, native application startup, and cross-architecture restoration remain unexecuted deployment gates. Never transfer the x86 data directory or Docker volume as the migration method.
- Current production code includes HTTP-only cookie sessions, identity restoration, session-version revocation, expiry/role checks and same-origin mutation validation. Production cookies are Secure, SameSite Strict, host-only, scoped to `/api`, with a two-hour maximum age. Nginx overwrites forwarding headers; the backend is loopback-bound. The original Nginx template still needs a real certificate/TLS server block, which the new runbook explicitly supplies.
- The post-reconciliation backup manifest `phase7b_manifest_20261126T025814Z.json` and its SQL/Mongo archive checksums were reverified without printing contents. Existing preservation evidence covers 50 customer/email pairs, 54 users, unchanged other operational tables, and unchanged 40 reviews/50 profiles/1,000 Yelp documents. Cutover requires a fresh backup and local/Atlas comparison after writes stop.

## Files generated or updated

| File | Purpose |
| --- | --- |
| `scripts/audit_arm64_compatibility.py` | Reproducible stdlib-only registry/PyPI metadata and local artifact audit; no database connections |
| `docs/PHASE7C_ARM64_DEPLOYMENT.md` | Compatibility findings, secure cookie review, Ubuntu commands, restoration comparisons, HTTPS setup, gates and blockers |
| `docs/PRODUCTION_DEPLOYMENT_READINESS.md` | Links the proposed ARM64 deployment to the updated runbook |
| `evidence/phase7c_arm64_compatibility.json` | Actual package filenames, metadata URLs, image digests/platforms, timestamps, source hashes, backup checksum checks and existing preservation summary |
| `evidence/phase7c_verification.json` | Actual check outcomes and explicit unavailable test rerun |
| `evidence/PHASE7C_COMPATIBILITY_AUDIT.md` | This completion report |

The JSON artifacts remain locally retained under the existing ignore policy. No secrets or backup archives are included in the report. Generated files are not committed.

## Actual verification

| Check | Result |
| --- | --- |
| Published image manifests | 2/2 include Linux ARM64 |
| Pinned package metadata | 33/33 have a compatible wheel; 0 unresolved |
| Production/auth static assertions | 9/9 passed |
| Application source native-binary scan | 0 bundled binaries found |
| Existing archive SHA-256 checks | SQL and Mongo both match their post-email manifest |
| Production Compose parsing | `docker compose -f compose.production.yaml config --quiet` passed |
| Frontend auth regression | `node --test tests/ui/auth-persistence.test.mjs`: 1 passed, 0 failed |
| Python syntax | Audit script and embedded runbook Python parsed successfully |
| Bash syntax | All 8 runbook blocks passed `bash -n`; commands were not executed |
| Backend auth/security/readiness test rerun | Could not start: Docker Desktop Linux engine pipe unavailable. The daemon was not started for this audit. |
| Earlier backend evidence | Prior to commit `23f34c3`, 448 passed, 9 skipped, 1 deprecation warning. This is prior evidence, not a new result. |

## Remaining deployment gates

Actual VPS host/key/SSH details and resources, DNS/domain control, OCI/host firewall verification, Atlas allowlisting from the server, native build/import checks, a fresh restored backup comparison, retained Admin access and demonstration credential rotation, HTTPS certificate issuance/renewal, final-domain browser/role/ownership checks, and encrypted off-host backups remain outstanding. There is no demonstrated architecture incompatibility in the inspected artifacts; artifact availability does not prove runtime success. Tags remain mutable and must be recorded again at deployment.

Use the command sequence in the linked runbook only after the actual server details and deployment authorization are supplied. Local MongoDB remains the local default; no Atlas cutover occurred.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `23f34c3` | `065d716a059f2e6a242b7e29ad5d02309aef3f02` |
