# External Yelp feedback insights

The Feedback Insights page retains the operational HawkerFlow charts and adds a
separate, read-only **External Yelp review analytics** section for Staff and Admin.
Customers and unauthenticated requests cannot access `/api/analytics/yelp`.
No model was added, VADER was not replaced, and no application dependency was added.
No collection migration or backfill is required for this feature.

## Sources and scope

- `reviews` contains HawkerFlow purchase feedback. `synthetic_purchase` identifies
  seeded examples; `application_purchase` identifies submissions made through the
  application. The dashboard displays actual source counts rather than assuming
  all operational reviews are real. Branch and Singapore-day filters apply here.
- `external_examples`, restricted to `source = UCI_YELP`, contains the 1,000 real-world
  Yelp sentences imported in Phase 1. These are external examples, not HawkerFlow
  orders or Singapore hawker reviews. Yelp has no applicable branch/date fields.
- The original integer `sentiment` is binary ground truth. The separate `prediction`
  object stores existing VADER results. The dashboard never imports, trains,
  reanalyses or modifies these records. Source provenance/licensing remains in
  [data/README.md](../data/README.md).

The two datasets are never pooled into one distribution. Theme counts and shares
are shown side by side using the same rules. The current sample has 40 operational
reviews, all marked synthetic_purchase, versus 1,000 external source rows.
These populations do not support claims that one business performs better.

## Database queries and drill-down

`app/services/feedback_insights.py` reuses the existing evaluator's source match and
expected/predicted-label expressions. A `$set` stage uses six `$regexMatch` rules
to build a theme array, followed by `$match` for the user's selection and a `$facet`
for total, truth distribution, prediction distribution, confusion cells, outcomes,
theme counts and the paginated review list. A theme is emitted at most once per
review; `$unwind` and `$group` count those memberships. The operational comparison
uses the same theme expression after its own branch/date match, with a source-count
facet. Exact default pipelines are exported in
[aggregation-pipelines.json](../database/nosql/aggregation-pipelines.json) as
`yelp_dashboard` and `operational_themes`.

The endpoint accepts `theme`, `predicted`, `expected`, `outcome`, literal `text`,
`offset` and `limit`; branch/date parameters affect only the operational comparison.
Enum filters are validated, text is limited to 100 characters and escaped before
regex use, and pages are bounded to 100 rows. Sorting by the unique source_row
provides stable paging. Selected filters combine with AND. Changing a filter resets
the offset; Reset clears Yelp filters. Distribution buttons, outcome buttons, theme
buttons and confusion cells apply the corresponding filters. Metrics and counts
cover all matching rows, independently of the displayed page.

This is a read-only API. Results include only source row, review text, derived
labels/outcome and matched themes, with no operational identity or credentials.
The external section has its own retry/empty states so failures do not remove the
existing HawkerFlow report. Navigation discards late external responses.

## Keyword rules, version 1

All rules are case-insensitive whole-word alternatives. Punctuation separates
words. Only review text is scanned; existing HawkerFlow tags and star ratings are
not used, because Yelp has no equivalent fields. Matching is multi-label and
denominators include every review in the corresponding selection, even if it
matches no theme. Percentages can sum above or below 100%.

| Theme | Whole words / explicit variants |
|---|---|
| Food quality | food, tasty, taste, tastes, tasted, tasteless, delicious, bland, fresh, stale, flavor, flavour, overcooked, undercooked |
| Waiting time | wait, waited, waiting, queue, queues, queued, slow, slower, quick, quickly, fast, minutes, hour, hours |
| Customer service | service, staff, server, servers, waiter, waitress, friendly, rude, polite, helpful |
| Cleanliness | clean, cleaner, cleanliness, dirty, hygiene, hygienic, filthy, sticky |
| Portion size | portion, portions, serving, servings, size, sizes, small, tiny, generous, filling |
| Value | value, price, prices, priced, pricey, expensive, cheap, cheaper, affordable, worth, overpriced, cost |

Rules identify **mentions**, not complaints or aspect-level sentiment. For example,
“fast service” and “slow service” both match waiting time and customer service.
“Small” may describe a room, and “fast” may describe food rather than speed.
Negation, sarcasm, synonyms, spelling variations and local expressions are not
resolved. No stemming, training or inferred classifier accuracy is claimed for
these theme rules. The dashboard exposes the exact regexes.

## Evaluation definitions

The confusion matrix uses negative/positive ground-truth rows and
negative/neutral/positive/unanalysed prediction columns. Missing, invalid-label or
old-method predictions are unanalysed, displayed separately and excluded from
metric denominators. Current-method neutral predictions count as incorrect.
Stored prediction hashes are checked by the verification script; the dashboard
does not recompute hashes or VADER results during reads. External records should
remain immutable; run the existing evaluator after an authorised source correction.

Accuracy is diagonal count / evaluated rows. Per-class precision is TP/(TP+FP),
recall is TP/(TP+FN), and F1 is their harmonic mean. Neutral predictions contribute
false negatives. Undefined class denominators produce zero; a completely empty
evaluated set displays N/A, not zero accuracy. Macro metrics average the two truth
classes equally, including when a filter removes one class. Neutral rate is neutral
predictions / evaluated rows. All inputs are MongoDB aggregation counts; the
existing Python `metrics` function performs the arithmetic. No statistics are
hard-coded in the UI.

## Actual results: 25 November 2026

All-source read-only measurements, independently cross-checked against the stored
documents, are saved in [feedback-insights-results.json](../database/documentation/feedback-insights-results.json).

| Metric | Result |
|---|---:|
| Yelp source rows / evaluated rows | 1,000 / 1,000 |
| Ground truth | 500 negative; 500 positive |
| Predicted distribution | 250 negative; 245 neutral; 505 positive |
| Accuracy | 64.60% |
| Macro precision | 87.69% |
| Macro recall | 64.60% |
| Macro F1 | 72.23% |
| Neutral prediction rate | 24.50% |

| Ground truth | Predicted negative | Predicted neutral | Predicted positive |
|---|---:|---:|---:|
| Negative | 235 | 171 | 94 |
| Positive | 15 | 74 | 411 |

| Theme | Yelp count / 1,000 | Yelp share | HawkerFlow count / 40 | HawkerFlow share |
|---|---:|---:|---:|---:|
| Food quality | 196 | 19.6% | 24 | 60.0% |
| Waiting time | 57 | 5.7% | 16 | 40.0% |
| Customer service | 137 | 13.7% | 24 | 60.0% |
| Cleanliness | 13 | 1.3% | 0 | 0.0% |
| Portion size | 18 | 1.8% | 0 | 0.0% |
| Value | 42 | 4.2% | 0 | 0.0% |

The balanced, selected, short English Yelp sentences are not a random sample of
restaurant feedback. Four repeated source texts are retained (996 distinct texts),
so rows are not all independent. There is no neutral ground-truth class. These
figures evaluate the fixed VADER rules on this dataset, not future performance.
Zero theme matches mean no listed keyword was found, not absence of that concern.

The source/source_row index supports source selection and stable identity. Dynamic
regex theme calculation and facets scan the selected text and are not indexed
theme lookups. No performance benchmark or scaling claim was made. Two collection
queries are not a cross-database snapshot transaction; concurrent operational
changes can affect comparisons between requests.

## Verification and reproduction

```powershell
docker compose exec -T -e RUN_FEEDBACK_INTEGRATION=1 app python -m pytest tests/test_feedback_insights.py -q
npm.cmd test --prefix tests/ui
docker compose exec -T app python scripts/verify_feedback_insights.py
docker compose exec -T app python scripts/generate_database_docs.py --check
```

Use an app image containing the current repository. Integration tests create only
uniquely named temporary MongoDB collections and remove those test collections.
The verifier performs read-only operations against the real datasets, independently
checks themes and confusion filters, traverses every external row, and compares
record fingerprints. `--baseline PATH` can compare against a snapshot captured
before development; without it, preservation covers the verification interval only.
Add `--http` inside the running app container to verify live HTTP role restrictions,
known dataset counts and the served JavaScript. This uses existing active accounts
and holds temporary tokens only in memory; it neither changes accounts nor prints tokens.
See [verification report](../evidence/FEEDBACK_INSIGHTS_VERIFICATION.md) for actual
test outcomes and remaining limitations.
