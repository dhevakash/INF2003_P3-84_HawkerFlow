# Advanced SQL and MongoDB operations

Phase 8C aligns the shared SQL and MongoDB report date guard with its documented
year range of 1001–9998. Date filters use half-open UTC query bounds converted
from Singapore calendar dates. Review-rating trend buckets use UTC months.

This catalogue describes implemented queries, not proposed features. Exact SQL is
generated in [queries.sql](../database/sql/queries.sql); JSON pipelines are generated
in [aggregation-pipelines.json](../database/nosql/aggregation-pipelines.json). The
sources remain `app/analytics.py`, `app/services/forecast.py`, `app/nosql.py` and
`app/services/external_sentiment.py`. Regeneration records filtered SQL using an
in-memory statement recorder; it does not execute queries or change databases.

## Relational reporting

| Query | Technique | Grain and semantics |
|---|---|---|
| v_branch_sales | LEFT JOIN, COUNT, SUM, COALESCE, GROUP BY | One row per branch, including branches with no orders; revenue uses net order totals |
| v_item_sales | LEFT JOIN over menu and order_lines, aggregate historical prices | One row per current menu item, including unsold items; gross sales before points discounts |
| RANKED_SALES | CTE over branch view and DENSE_RANK window | Equal revenues share ranks; ranks have no gaps; stable final order includes branch ID |
| ABOVE_AVERAGE_CUSTOMERS | JOIN, GROUP BY, HAVING, nested aggregate | Customers whose total spend exceeds mean spend among customers with orders; not mean order value and not mean across all registered customers |
| Filtered branch report | CTE, LEFT JOIN with predicates in ON, DENSE_RANK | Date/branch predicates keep zero-sale branches; selected branch limits the ranking population |
| Filtered item report | Inner joins and SUM(quantity * historical unit_price) | Only items with matching sales are returned, unlike unfiltered v_item_sales |
| Filtered customer report | Spending CTE and nested AVG | Average computed within the selected date/branch population |
| Stock forecast USAGE_SQL | Aggregation CTE, COUNT DISTINCT, multi-table LEFT JOIN | One row per configured branch/ingredient, including zero-usage stock rows |

The unfiltered `/api/analytics/sql` path uses the two views, ranked-sales CTE and
nested query. Any supplied branch/date filter uses the separate parameterised SQL
captured in the export. The exact unfiltered item selection is
`SELECT * FROM v_item_sales ORDER BY gross_sales DESC`. Equal item/customer totals
do not have a secondary SQL tie-breaker in those queries; do not claim deterministic
ordering within those ties.

For branch revenue, order totals include points discounts. Item gross sales use
order-line price snapshots before discounts. Those measures need not reconcile to
the same sum. No refund/tax/payment gateway calculations are implied. GROUP BY
operates at the stated grain and avoids multiplying order revenue by joining lines
into the same branch-total aggregate.

Parameters are bound as `:branch`, `:start`, `:end` or forecast `:branch_id`. Dynamic
values are not concatenated into SQL. Date filters use inclusive Singapore calendar
days converted to `[start, next-day-end)` UTC bounds. SQL stores naive UTC values.

## Stock forecasting

`USAGE_SQL` sums `-delta` only for negative, order-linked stock movements in the
lookback interval. Deliveries and manual corrections are excluded, and historical
usage is not reconstructed from today's editable recipes. The query also counts
distinct consuming orders. Its left join preserves configured stock with no usage.

Python Decimal calculations then derive average daily usage = usage / all completed
lookback days (including zero-sale days); days remaining = current stock / average,
or null if usage is zero; suggested restock = max(0, max(reorder threshold,
average * coverage days) - stock), rounded upward to 0.001. The current day is
excluded from average usage. These are explainable arithmetic estimates, not a
trained forecasting model or database window function.

## Transactional SQL techniques

Checkout performs ordered `SELECT ... FOR UPDATE` reads for menu/recipe/stock and
customer balances, then commits order, lines, stock deductions, movements and points
entries in one SQL transaction. Unique request keys plus content digests support
safe retries. Recipe editing shares the menu lock and compares expected recipe
state; stock/points corrections compare expected balances under locks. These are
implemented transactional behaviours, not performance measurements.

The points-history API combines two separately queried result streams in Python:
order-linked `loyalty_transactions` and account-wide `loyalty_adjustments`. It is
**not a SQL UNION query**. Branch filtering excludes account-wide adjustments, since
those rows have no branch relationship. Ownership predicates are applied before
counts and paging. Offset paging can shift when new records are inserted.

## Operational MongoDB aggregation

`/api/analytics/mongo` applies one outer `$match` for branch/date bounds, followed
by `$facet`. All facets see the complete filtered input, not a paginated review list.

| Facet | Operators | Actual interpretation |
|---|---|---|
| negative_tags | $match rating <= 2, $unwind tags, $group, $sort | Counts tag occurrences on low-star reviews; it is NOT a VADER-negative filter |
| monthly_ratings | $group, $dateToString, $avg, $sum, $sort | Mean star rating and count per branch and UTC month |
| sentiments | $cond/$in, $group, $sort | Positive/neutral/negative labels; missing or unrecognised analysis is separately unanalysed |
| branch_sentiments | Same label expression grouped with branch ID | Counts by branch and text sentiment; frontend calculates shares |
| total | $count | Total matching documents; route converts an empty facet to zero |

Date filters use Singapore day boundaries; monthly labels intentionally group UTC
months. They can differ for records near a month boundary. `$avg` here is star-rating
average, not polarity or confidence. Operational sentiment grouping reads stored
results and does not reanalyse text during a report request. Fresh analysis runs on
review create/edit, synthetic generation or the explicit backfill path.

## Yelp MongoDB aggregation

The CLI checks all 1,000 stored
source rows against the supplied file, refreshes derived `prediction` fields using
the shared VADER analyser, and aggregates `external_examples` alone.

1. `$match` restricts to `source: UCI_YELP`.
2. `$set` derives the expected label from binary ground truth and checks the stored
   prediction label/method. Missing or old-method predictions become unanalysed.
3. `$facet` computes truth and prediction distributions, confusion counts,
   correct/incorrect totals, ordered misclassified source-row references, duplicate
   identities and repeated text groups.
4. An independent Python pass must agree with the MongoDB confusion counts.
   Precision/recall/F1 and neutral rate are calculated in Python from those counts.

Calling `yelp_pipeline()` alone does not validate text hashes or refresh stale text;
the evaluator performs those checks first. Ground truth `sentiment` is never
replaced by `prediction.label`. Neutral predictions count as errors in this binary
truth corpus. All source rows remain, including four repeated original texts.
This aggregation uses neither `$lookup` into SQL nor invented operational links.
Measured results and definitions are in [Phase 1 evidence](../evidence/DATASET_INTEGRATION.md).

The read-only `/api/analytics/yelp` endpoint now exposes a filtered dashboard variant.
It reuses the source/label stages, adds shared keyword themes using `$regexMatch`,
matches the requested selection, then facets metrics counts and paginated examples.
The companion operational pipeline applies identical rules to HawkerFlow review
text after branch/date filtering. Both default pipelines are exported alongside
the existing four pipelines. See [Feedback Insights](FEEDBACK_INSIGHTS.md) for exact
rules, filter semantics, aggregation-derived measurements and sampling limitations.

## Atomic document operations and indexes

Review insert relies on a unique order index. Review edit sets text and computed
sentiment in one update. Reply append uses a conditional document update with a
reply-count predicate and `$push`; the array validator also caps it at 20. Admin
reply editing/removal builds a replacement array in Python, then uses `$set` with
the original complete array in the match predicate to reject concurrent changes.
It is not a MongoDB aggregation update pipeline. Profile updates use `$set` and upsert with a unique
customer ID. Input and server validators have separate responsibilities.

Declared review indexes cover unique order ID, branch/date, rating/tags,
sentiment/date and stable date/_id paging. The rating/tags index is multikey because
tags is an array. Profiles have unique customer ID; external examples have unique
source/source_row. Every collection also has MongoDB's default unique _id index.
No additional index specifically optimises every Yelp facet. An index declaration
is not proof that the optimiser chooses it or that it improves runtime.

The SQL model explicitly declares the orders branch/date secondary index; PK and
UNIQUE constraints and engine-created FK indexes account for other observed keys.
The Phase 3 schema synchronisation applied the receipt retry unique key and the
missing review indexes. See the [before/after audit](../evidence/SCHEMA_SYNCHRONISATION.md).
Index presence alone does not establish query-plan use or a runtime improvement;
no benchmark was measured for this synchronisation.
