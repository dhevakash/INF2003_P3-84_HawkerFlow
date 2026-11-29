# INF2003 academic requirements audit

**Reviewed:** `../../Template and Briefs/INF2003_project_description.pdf`
(six pages), `../../Template and Briefs/[GroupID 00x] INF2003 Projec Final Report - Template.docx`,
the team's `../../84_INF2003_Progress_Report.docx`, the repository's
[assessment map](RUBRIC_MAP.md) and the user-relayed lecturer request for
individual application-action latency in Phase 4C. These academic source
files are beside the repository and are **not** copied into the evidence
package. No separate written lecturer-feedback document or `Project_QA1` file
was found in the supplied workspace; any additional feedback must be checked
by the team. This audit judges implementation/evidence, not a submitted grade.

| Brief/template requirement | Status | Supporting implementation | Verification evidence / remaining gap |
|---|---|---|---|
| Application using relational and non-relational DBMSs with GUI | **Implemented locally** | `app/main.py`, `app/routes.py`, `app/models.py`, `app/nosql.py`, `app/static/`; [architecture](diagrams/system-architecture.svg) | [Phase 5C API](../evidence/PHASE5C_VERIFICATION.md), [Phase 3 tests](../evidence/SCHEMA_SYNCHRONISATION.md). Public deployment is not claimed. |
| Appropriate, sufficient datasets and honest provenance | **Completed for demo** | `data/raw/`, [data source notes](../data/README.md), `scripts/integrate_datasets.py` | [Phase 1 source checks](../evidence/DATASET_INTEGRATION.md): 107 historical NEA rows, 1,000 real Yelp rows, synthetic operational records identified. Explain limited representativeness in final report. |
| Relational ERD, varied relationships/types, constraints | **Completed** | `app/models.py`, migrations 001–006, [14-table ERD](diagrams/relational-erd.svg), [dictionary](RELATIONAL_DATA_DICTIONARY.md) | [Phase 2 coverage](../evidence/DATABASE_DESIGN_VERIFICATION.md) and [Phase 3 live after-audit](../database/documentation/phase3-after-schema-audit.json); 14 tables, 88 columns, 25 FKs. Use focused diagrams for legibility. |
| SQL construction and CRUD | **Completed** | `app/services/`, `app/routes.py`, `app/cli.py` | [Phase 4C isolated CRUD](../evidence/PHASE4C_COMPLETION.md), [Phase 3 tests](../evidence/SCHEMA_SYNCHRONISATION.md). Presentation still needs a concise live demonstration. |
| Advanced SQL, integrity and transactional behavior | **Completed** | `app/services/checkout.py`, `app/reporting.py`, `app/services/forecast.py`, [query catalogue](ADVANCED_QUERIES.md), `database/sql/queries.sql` | [Phase 3 workflow/tests](../evidence/SCHEMA_SYNCHRONISATION.md), [4C checkout and plans](../evidence/PHASE4C_COMPLETION.md). Explain service-enforced invariants separately from SQL constraints. |
| NoSQL schema/data model and substantial CRUD | **Completed** | `app/nosql.py`, `app/routes.py`, [document dictionary](MONGODB_DOCUMENT_DICTIONARY.md), [document diagrams](diagrams/README.md) | [Phase 5C roles/CRUD](../evidence/PHASE5C_VERIFICATION.md), [Phase 3 validator audit](../database/documentation/phase3-after-schema-audit.json). Explicitly disclose lack of cross-store FKs/atomic commit. |
| Advanced NoSQL operations and useful analytics | **Completed** | `app/services/feedback_insights.py`, `app/services/external_sentiment.py`, [pipeline export](../database/nosql/aggregation-pipelines.json) | [Phase 2A aggregate/UI tests](../evidence/FEEDBACK_INSIGHTS_VERIFICATION.md), [Yelp evaluation](../evidence/yelp_evaluation.json), [5C Atlas API](../evidence/PHASE5C_VERIFICATION.md). Manual Compass screenshots remain to collect. |
| Necessary analysis, reflection and rigorous DB comparison | **Measured and documented** | `scripts/benchmark.py`, `scripts/benchmark_actions.py`, `scripts/benchmark_local_atlas.py`, [performance synthesis](FINAL_PERFORMANCE_EVIDENCE.md) | [2,460-observation offline check](../evidence/phase5e_evidence_verification.json), raw files and plans. Team must select defensible claims for the ten-page report and add personal reflections. |
| Lecturer's individual action timing request | **Completed in Phase 4C** | `scripts/benchmark_actions.py`, `scripts/report_benchmark_actions.py` | [4C results](../evidence/PHASE4C_COMPLETION.md): 20 operations; 30 measured repetitions; database, backend and HTTP layers distinguished. The request was relayed in conversation; no separate written feedback file was available. |
| Reliability, security and scalability discussion in final template | **Technical evidence ready** | [design](DATABASE_DESIGN.md), [schema sync](SCHEMA_SYNCHRONISATION.md), [performance](FINAL_PERFORMANCE_EVIDENCE.md), [Atlas integration](ATLAS_APPLICATION_INTEGRATION.md) | Address generic health-route HTTP 200 on Mongo failure, no distributed transaction, development-only secrets/configuration, shared-host/Free-tier measurement limits and future backup/monitoring. Do not call this production hardened. |
| Final report, max 10 body pages, Calibri Body 12 | **Outstanding team deliverable** | [master technical source](MASTER_TECHNICAL_EVALUATION.md), existing preliminary draft outside repo | Populate the supplied template, reconcile the outdated preliminary draft, keep cover/references/appendix treatment aligned with brief, export **PDF**, proofread figure legibility/citations. This master report does not itself satisfy page/format rules. |
| Slides and video, prescribed order, all five members, max 10 minutes | **Outstanding team deliverable** | [demo walkthrough](DEMO_WALKTHROUGH.md), [diagram and chart catalogue](../evidence/EVIDENCE_INDEX.md) | Build PPTX; present background/data → SQL design/functions → NoSQL design/functions → optional performance, all members identified; record/review an MP4 within 10 minutes. No slides/video verification is claimed. |
| Source code plus data and runnable user manual in one submission ZIP | **Partly prepared** | [README](../README.md), [testing guide](TESTING.md), `requirements-lock.txt`, `data/raw/` | Test a fresh extraction/run on another machine; create ZIP containing report PDF, slides PPTX, video MP4 and source/data/manual as specified by the brief. Exclude `secrets/`, `.env`, `backups/`, Docker volumes, caches and sensitive raw database dumps. Submission/package not yet made. |
| References and academic attribution | **Sources identified; final formatting outstanding** | [dataset citations](../data/README.md), [evidence index](../evidence/EVIDENCE_INDEX.md) | Cite NEA/data.gov.sg, UCI/Kotzias, VADER and any diagrams or borrowed methods in one consistent reference style in the final PDF. Credit original public data; distinguish generated examples. |
| Peer review | **External course step outstanding** | None in application | Team members must complete the course's peer-review form when invited. |

The supplied brief states that the project is 50% of the module grade, with
relational and non-relational halves; project components are proposal 10%,
presentation 25%, final report 25% and quality/implementation 40%. Its stated
final submission deadline is **29 November 2026, 11:30 PM**, subject to the
course's live instructions. The listed final deliverables are a report PDF,
presentation slides, video and source archive. Verify the current XSite
instructions before submission; this audit does not claim submission.

## Remaining academic and deployment tasks

1. Select a small set of legible ERD/document/architecture diagrams and
   statistical charts for the ten-page final PDF; put dense full figures and
   detailed tables in an appendix or cited repository evidence.
2. Capture genuine Compass/Atlas screenshots using the
   [inspection guide](MONGODB_COMPASS_GUIDE.md); mask secrets and private
   identifiers. A real-browser visual pass of Feedback Insights is also open.
3. Update the team's preliminary narrative, write each member's actual
   contribution/reflection, format references and proofread the final PDF.
4. Rehearse all-five-member presentation in the required order, validate the
   ten-minute MP4 and package the prescribed files.
5. Fresh-extraction test the user manual and archive without secrets or
   backups. Do not perform a production switch as a substitute for a classroom
   reproducibility check.

This audit originated in Phase 5E. The subsequent [Phase 7E public release](../evidence/PHASE7E_COMPLETION.md)
records the production topology and dated verification. For current assessment
scope and outstanding deliverables see the [Phase 8A compliance matrix](../evidence/PHASE8A_COMPLIANCE_MATRIX.md)
and [report correction list](FINAL_REPORT_CORRECTIONS.md). Candidate deployment
requires separate infrastructure-owner approval.
