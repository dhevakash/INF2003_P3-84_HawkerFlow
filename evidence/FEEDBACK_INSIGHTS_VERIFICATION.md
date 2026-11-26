# Feedback Insights extension: verification

Date: 25 November 2026. Ready for review with the visual-verification limitation below.

## 1. Implemented

- Separate Staff/Admin external Yelp section within the existing Feedback Insights page.
- Actual MongoDB aggregate distributions, evaluation metrics and clickable confusion matrix.
- Six shared keyword theme rules with counts and percentages for Yelp versus operational feedback.
- Filters for theme, predicted label, ground truth, correct/incorrect/unanalysed outcome and literal review text; stable paginated source-row inspection.
- Visible real-world/synthetic provenance, metric denominators, rule disclosure, limitations and independent error/empty states.
- Existing VADER metric arithmetic and website components reused; no new model, training, application dependency, schema migration or record update.

## 2. Files added or modified for this task

| Files | Change |
|---|---|
| app/services/feedback_insights.py | Read-only MongoDB pipelines, shared theme rules and report assembly |
| app/routes.py | Staff/Admin GET /api/analytics/yelp with bounded validated filters |
| app/static/app.js | External insights UI, comparison, drill-down, pagination and provenance labels |
| tests/test_feedback_insights.py | API permissions/validation and isolated real-MongoDB aggregation checks |
| tests/ui/insights.test.mjs | Four additional UI tests for the external section |
| scripts/verify_feedback_insights.py | Reproducible live read-only checks, optional HTTP smoke and preservation evidence |
| scripts/generate_database_docs.py | Export the two new analytical pipelines |
| database/nosql/aggregation-pipelines.json | Current six pipeline exports |
| docs/FEEDBACK_INSIGHTS.md | Methodology, queries, exact rules, measured results and reproduction |
| docs/ARCHITECTURE.md; docs/ADVANCED_QUERIES.md | Replace outdated CLI-only claims |
| docs/diagrams/system-architecture.{dot,svg,png}; docs/diagrams/render-verification.json | Update architecture diagram to include Yelp dashboard analytics |
| database/documentation/feedback-insights-results.json | Measured aggregate results, independent checks and before/after fingerprints |
| database/documentation/feedback-insights-http.json | Initial live HTTP smoke results |
| evidence/feedback-insights-backend-tests.txt; evidence/feedback-insights-ui-tests.txt | Actual full test logs |
| evidence/FEEDBACK_INSIGHTS_VERIFICATION.md | This report |

Earlier Phase 1/2 changes remain in the uncommitted working tree. They are not new
changes in this task. The documentation renderer regenerated its existing exports;
only the architecture source changed.

## 3. Tests performed and actual results

| Check | Result |
|---|---|
| Full backend suite with RUN_FEEDBACK_INTEGRATION=1 | **415 passed, 61 skipped**, one existing Starlette/httpx deprecation warning |
| Full existing UI suite including four new tests | **98 passed, 0 failed** |
| Isolated real MongoDB test | Passed: multi-theme/repeated-word rules, pagination-independent metrics, combined filters, missing predictions, empty results and literal regex escaping |
| Live HTTP smoke | Staff/Admin 200, Customer 403, unauthenticated 401; full Yelp 1,000; negative-truth/positive-prediction filter 94; waiting-time filter 57; existing feedback endpoint 200 |
| Live independent source cross-check | Passed: six theme counts, all six truth/prediction cells, all 1,000 source IDs through pagination, matching stored prediction hashes |
| Record preservation | Passed: before/after counts and canonical fingerprints unchanged across all 14 SQL tables and all three MongoDB collections |

Skipped backend tests are separately opted-in integration scenarios, not asserted
passes. Existing backend/UI regressions were not observed in the executed suites.
Tests wrote only disposable SQLite fixtures and uniquely named temporary MongoDB
test collections; test collections were cleaned up. Operational records were read,
not changed. The app container alone was restarted to serve the updated code;
database containers and Docker volumes were preserved.

## 4. Evidence generated

- [Measured results and preservation](../database/documentation/feedback-insights-results.json).
- [HTTP smoke results](../database/documentation/feedback-insights-http.json).
- [Backend log](feedback-insights-backend-tests.txt) and [UI log](feedback-insights-ui-tests.txt).
- [Methodology and exact measurements](../docs/FEEDBACK_INSIGHTS.md).
- [Current aggregation queries](../database/nosql/aggregation-pipelines.json).

Actual all-source accuracy is **64.60%**, macro precision **87.69%**, macro recall
**64.60%**, macro F1 **72.23%**, neutral prediction rate **24.50%**. Yelp themes:
food quality 196, waiting time 57, customer service 137, cleanliness 13, portion size
18 and value 42. The 40 operational reviews are all marked synthetic_purchase.
No benchmark timings or screenshots were invented.

## 5. Limitations and remaining issues

- The browser access host was unavailable. UI behavior was checked in jsdom and
  served assets/live endpoints were checked over HTTP, but no real-browser visual
  inspection or screenshot was completed. A manual desktop/mobile visual pass
  remains advisable before presentation.
- Keyword themes are mentions, not validated aspect sentiment. Ambiguous words,
  missing synonyms and local language can affect counts.
- Balanced selected English Yelp sentences, including four repeated texts, are
  not representative of Singapore hawker customers; no neutral truth class exists.
- Filtered metrics are conditional on the selected subset. Missing/old-method
  predictions are excluded; neutral predictions count as errors. Reads do not
  refresh predictions. Current stored hashes were verified against all source text.
- Regex aggregation scans selected text. No performance/scaling claim is made.
  Operational and Yelp aggregates are separate reads, not one cross-store snapshot.
- Existing migration 006 and review-validator/index drift documented in Phase 2
  remains outside this task and was not altered.

## 6. Approval readiness

Ready for code/documentation approval with the disclosed browser visual-check gap.
No commit or push was performed. Existing records, accounts, transactions and
Docker volumes were preserved.
