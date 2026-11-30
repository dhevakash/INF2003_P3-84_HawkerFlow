# Phase 8C completion

29 November 2026 (Singapore). Phase 8C is on local `main`, with tested application commit `ab086e03100ab59652c7d586d9d332beddb3b2d5`. At final fetch, `origin/main` matched the Phase 7E handover base. Phase 8C is ready for infrastructure-owner review.

## Resolved backlog

| Finding | Root cause and correction | Verification |
|---|---|---|
| HF8B-01 / A8-13 | Customers displayed “Email” for an operational contact field and left sign-in ownership implicit. Labelled it **Contact email** and pointed to Admin Accounts. | Real HTTP changed the fictional contact, confirmed the original login and rejected the contact-only address. Native browser showed the new wording. |
| HF8B-02 / A8-10 | The shared report guard checked only a final-day overflow at the upper bound. Both bounds now enforce the advertised calendar-year range. | Unit cases exercise both ends. Real MariaDB-backed HTTP rejected 9999 and accepted the supported endpoints. |
| HF8B-03 | The Node fetch wrapper had no session-cookie handling. Each simulated window now stores its own fixture cookie and supplies its Origin for mutations. | Fixture-only real-HTTP suite reached all workflows and passed all 15 cases. |
| HF8B-04 | Tests assumed empty views had no paging buttons, obsolete empty-state text and 404 for methods rejected with 405. Assertions now check supported navigation, specific forbidden controls and the actual HTTP contract. | The final UI suite verified customer, staff and admin workflows. |
| HF8B-05 | Nested FastAPI dependencies reused one SQL connection with competing savepoints. Each test now runs independent sessions and narrowly seeded UUID-named disposable stores. Account list assertions include the supported display name and still reject exposed passwords. | All 53 opt-in real-engine cases passed, including the 26 role checks. |
| A8-02, A8-04, A8-08, A8-09, A8-11, A8-12 | Corrected the deployment narrative, profile CRUD permissions, figure scope, service versus DB guarantees and workload-specific interpretations. | Generated schema and diagram checks passed. The [factsheet](../docs/FINAL_PROJECT_FACTSHEET.md) ties claims to source or dated evidence. |
| A8-05 and A8-06 | Verified the legacy validator upgrade on fresh local MongoDB. Recomputed saved performance statistics and created a canonical LF hash manifest. | All dataset tests passed and all 14 historical source hashes matched after LF normalisation. Existing historical source evidence stayed intact. |

Phase 8A/8B established no critical production defect. The corrected files add no application features, dependencies or database changes. The staged index was reviewed for credential patterns, secret/backup paths, database snapshots and temporary files. Local fixture addresses and published test defaults are the only test identities needed by the candidate.

## HF8B-06 refresh follow-up

The HF8B-06 follow-up fixed the homepage flash on refresh. The initial HTML
shows a pending status while the existing cookie session is checked. Native
Chrome verified the result for all three roles. See the
[follow-up regression results](PHASE8C_REGRESSION_RESULTS.md#hf8b-06-refresh-follow-up).

## Owner sign-off and remaining work

- A8-01/A8-03 require the finished Version 0.3 PDF, corrected deck/script, recorded MP4 and package verification. See the [section-by-section actions](../docs/FINAL_REPORT_CORRECTIONS.md).
- A8-05 production validator metadata and A8-07 private sources remain outside Phase 8C. Historical reports and isolated regression provide the support recorded in the [factsheet](../docs/FINAL_PROJECT_FACTSHEET.md).
- A8-12 current production readiness, resource use and unattended renewal remain owner checks. Phase 8C validated the local deployment-shaped Compose files, local functionality, security and data integrity.
- Review and release remain with the infrastructure owner. Local `main` was fast-forwarded to the Phase 8C commits at the team's request. Pushing to GitHub requires owner authorisation. Deployment and DNS remain separate.

[Final regression evidence](PHASE8C_REGRESSION_RESULTS.md) · [Owner deployment and rollback procedure](../docs/PHASE8C_DEPLOYMENT_HANDOVER.md)


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `ab086e03100ab59652c7d586d9d332beddb3b2d5` | `00353cf2db45bc594e800b8805aa8ae5d83b47fc` |
