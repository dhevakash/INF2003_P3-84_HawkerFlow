# Real-world dataset integration — 25 November 2026

## Scope and implementation

Imported all 1,000 supplied UCI Yelp source rows into `external_examples`. The existing `sentiment` field remains ground truth; the separate optional `prediction` object stores VADER output. Reused the existing analyser and import CLI. Added a scoped, repeatable MongoDB validator upgrade with no SQL migration. MongoDB aggregation produces correct/incorrect totals, confusion counts, distributions, misclassified row references and duplicate checks. Independent Python counts must agree before a report is accepted.

No operational review, account, transaction, branch or Docker volume was removed or reset. No UI changes, model tuning, performance experiments, commits or pushes were performed for this task.

## Actual source and import checks

- All 1,000 Yelp lines match the official UCI archive in content and order, ignoring newline encoding. Ground truth: 500 negative and 500 positive.
- 1,000 distinct source-row identities; zero duplicate identities after import and rerun. The unique compound index rejects duplicates.
- The original UCI corpus itself contains four duplicated text/label pairs: rows 335/815, 381/844, 506/847 and 384/817. All source rows were intentionally retained, yielding 996 distinct exact texts. It would be incorrect to claim zero source-text duplicates.
- First import inserted 1,000 rows; second import inserted zero. Second evaluation changed zero predictions.
- No external document has an operational `order_id`, `customer_id` or `branch_id`.
- All 107 NEA records match the official API response; all source IDs and names are distinct. All five existing SQL branch addresses match source records exactly. The other 102 records remain available in the source CSV, not represented as fictional branches.
- Before/after fingerprints match for all 14 SQL tables and both operational MongoDB collections (40 reviews and 50 profiles). Fingerprints expose no row contents or secrets. They establish equality across this run, not a future guarantee against concurrent user activity.

## Measured VADER results

Fixed VADER 3.3.2 thresholds: score >= 0.05 positive, <= -0.05 negative, otherwise neutral. No fitting, threshold search or training split was performed. All 1,000 source rows were evaluated, including the four source duplicates.

| Measure | Actual result |
|---|---:|
| Correct / total | 646 / 1,000 |
| Accuracy | 64.60% |
| Neutral prediction rate | 24.50% (245 / 1,000) |
| Macro precision, two truth classes | 87.69% |
| Macro recall, two truth classes | 64.60% |
| Macro F1, two truth classes | 72.23% |

| Truth class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Negative | 94.00% | 47.00% | 62.67% | 500 |
| Positive | 81.39% | 82.20% | 81.79% | 500 |

Confusion matrix: rows are ground truth, columns are predictions.

| Ground truth | Negative | Neutral | Positive |
|---|---:|---:|---:|
| Negative | 235 | 171 | 94 |
| Positive | 15 | 74 | 411 |
| Prediction totals | 250 | 245 | 505 |

The 354 errors comprise 109 opposite-polarity predictions and 245 neutral abstentions. Neutral is not forced into a binary label or excluded from accuracy. For each truth class, precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2PR/(P+R); neutral predictions contribute to FN. Zero denominators produce 0. Macro metrics average the two truth classes; neutral has no ground-truth support. These definitions explain why precision can be high while recall/accuracy are much lower.

The original manually authored regression set still scores 22/24 (91.67%), but is separate from this real-source evaluation. It must not be used to claim comparable customer accuracy. Yelp contains selected, balanced English sentences with no neutral truth class; results are not representative of natural sentiment prevalence, Singlish or HawkerFlow users. VADER scores are polarity, not confidence. No claim is made that VADER's lexicon is historically independent of every sentence in this public corpus.

## Tests and evidence

Final targeted command:

```powershell
docker compose exec -T -e RUN_DATASET_INTEGRATION=1 app python -m pytest tests/test_external_sentiment.py tests/test_reporting.py tests/test_demo_data.py tests/test_forecast_demo.py -q
```

Actual result: **23 passed, 1 warning in 11.52 seconds**. The warning is the existing Starlette/httpx test transport deprecation. The opt-in tests use a uniquely named temporary collection and a uniquely named temporary database for validator-upgrade rehearsal; both are cleaned in `finally`. They do not experiment on operational data.

Checked valid and invalid input, full-source counts, source repeats, metric arithmetic, neutral/zero-denominator cases, real unique-index and validator rejection, preserved ground truth, legacy validator upgrade and rerun preservation, repeatable import/evaluation, and existing reporting/demo/forecast regressions. The exported validator and live validator were compared to `app/nosql.py`; all matched. Both public CLI entry points were exercised. `git diff --check` passed (Git emitted only line-ending conversion warnings). The full project and UI suites were not rerun for this data-only task.

- [Official source hashes and comparisons](dataset_sources.json)
- [Operational preservation, import repeatability and NEA branch mappings](dataset_integration.json)
- [Full 1,000-row prediction results and MongoDB aggregates](yelp_evaluation.json)
- [Final test output](dataset-tests.txt)
- [Initial import/evaluation output](dataset-run.txt)
- [CLI rerun and validator checks](dataset-cli.txt)
- [Original spot-check rerun](dataset-spot-check.txt)

Reproduce using [data/README.md](../data/README.md). The three dataset JSON artifacts have explicit `.gitignore` exceptions so they can be reviewed and committed later with approval. No screenshots or benchmark timings were generated. Public source downloads used normal curl TLS validation; a preliminary Python urllib download failed certificate validation and was not used as source verification evidence.

## Files for this task

Added:
- `app/services/external_sentiment.py`
- `scripts/integrate_datasets.py`
- `scripts/verify_dataset_sources.py`
- `tests/test_external_sentiment.py`
- This report and the seven evidence artifacts linked above.

Modified:
- `app/cli.py`, `app/nosql.py`, `scripts/evaluate_sentiment.py`
- `database/nosql/external_examples.schema.json`, `database/nosql/README.md`
- `data/README.md`, `README.md`, `docs/ARCHITECTURE.md`, `docs/STATUS.md`, `docs/TESTING.md`
- `evidence/CURRENT_VERIFICATION.md`, `.gitignore`

Earlier uncommitted changes to the scene, button styles, demo sentiment paths, associated tests and Docker configuration were preserved. This task's `app/cli.py` changes extend the external import path without reverting the earlier seed fix.

## Limitations and approval

No detected regression in the checks run. The original source repeats are disclosed rather than removed. NEA is a historical 2016 reference snapshot, not a current centre census. Sentiment accuracy remains limited, particularly negative recall and neutral abstentions. No production-scale performance conclusion follows from these evaluation results. The importer refuses conflicting existing source rows; it does not silently reconcile changed labels or delete records. Whole-dataset operations are restartable, not a cross-database transaction. Schema validation is additive and preserves compatible existing documents.

Ready for review and approval. No commit or push has been made.
