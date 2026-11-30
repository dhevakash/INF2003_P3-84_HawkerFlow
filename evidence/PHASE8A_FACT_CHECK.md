# Phase 8A independent technical fact-check

Audit baseline: `main`, commit `5c082139ae970c75bc32c75ef137454b1819f8ed`, 29 November 2026 (Singapore). A clean checkout fast-forward pull found it already current. This audit used the committed code, raw data and experiment logs, a read-only local database catalogue, the public HTTPS page and static asset, the official course documents supplied beside the repo, and the available presentation files. It did not use production logins, SSH, AWS/Atlas controls or database connections, and did not rerun a timed workload. Phase 8B is a separate approval step.

- **Independent** means reproduced in this audit from source, on local engines, from raw evidence, or through an ordinary public HTTPS check. The method is stated with each result.
- **Historical** means the Phase 7D/7E evidence reports the result. A matching evidence checksum confirms the archived file, not the current private server state.
- The [discrepancy register](PHASE8A_DISCREPANCY_REGISTER.md), [academic matrix](PHASE8A_COMPLIANCE_MATRIX.md) and [report-safe facts](../docs/VERIFIED_PROJECT_FACTS.md) are the decision outputs.

## MariaDB

Read-only metadata on local MariaDB **11.4.13** was compared against [generated DDL](../database/sql/schema.generated.sql) and the 14 models in [app/models.py](../app/models.py). The running local container's model source matched the audited revision after newline normalisation. I observed 14 InnoDB tables, 88 columns, 14 primary keys, 25 foreign keys, 10 secondary unique index definitions, 21 CHECKs, 30 secondary indexes in total, and two views. The 30 includes the ten unique indexes, FK support indexes and the explicit branch/date index. Named predicates, key columns, nullability, types and FK destinations matched. Local physical column order differed for `birthday`, receipt fields and the movement adjustment field because they were added by migrations. MariaDB renders the loyalty reason check as `octet_length(trim(reason)) > 0`, equivalent to the declared length test for nonblank text.

| Table | Columns | Primary key | FKs | Secondary UNIQUE keys | CHECKs |
|---|---:|---|---:|---|---:|
| branches | 4 | id | 0 | name | 0 |
| customers | 6 | id | 0 | email | 1 |
| ingredients | 3 | id | 0 | name | 0 |
| menu_items | 4 | id | 0 | name | 1 |
| branch_stock | 4 | branch_id, ingredient_id | 2 | — | 2 |
| recipe_components | 3 | menu_item_id, ingredient_id | 2 | — | 1 |
| users | 7 | id | 1 | email, customer_id separately | 3 |
| loyalty_adjustments | 9 | id | 2 | — | 4 |
| orders | 10 | id | 3 | request_key | 2 |
| stock_adjustments | 8 | id | 3 | — | 1 |
| stock_receipts | 11 | id | 3 | request_key, nullable for legacy rows | 1 |
| loyalty_transactions | 6 | id | 2 | order_id + kind | 2 |
| order_lines | 5 | id | 2 | order_id + menu_item_id | 1 |
| stock_movements | 8 | id | 5 | — | 2 |

The [full DOT ERD](../docs/diagrams/relational-erd.dot) contains exactly the 25 FK endpoints in the DDL. The Mermaid and focused sales/stock views show associative relationships and optional FKs. An order can have zero or many line rows at the SQL schema level; the checkout service requires a nonempty cart. A nullable, unique `users.customer_id` makes the SQL link optional one-to-one; a business rule requires a link for the Customer role. Money and quantities are decimal; historical line price is a paid-price snapshot independent of today's menu price. Junctions reduce repetition, but no formal universal 3NF/BCNF proof is supplied. Current balance plus historical ledger and stored order totals are intentional redundancy. There is no trigger proving that every direct write reconciles histories, that a loyalty row's customer matches its order's customer, or that a movement's copied branch/ingredient matches its source row. The application supplies those values.

| Fact | Exact implementation | Examiner's conclusion |
|---|---|---|
| Sales and reporting | [app/analytics.py:4](../app/analytics.py#L4), [queries.sql](../database/sql/queries.sql) | `v_branch_sales` counts orders and sums net totals, retaining zero-sale branches with a LEFT JOIN. `v_item_sales` uses historical line prices before discount. `RANKED_SALES` uses a CTE and DENSE_RANK. Above-average spending compares customer totals among customers with orders, not order averages or all registered customers. Filtered mode uses bound predicates and separate CTEs, with branch scope affecting the rank population and only sold items shown in the filtered item result. |
| Usage forecast | [app/services/forecast.py:11](../app/services/forecast.py#L11) | Group order-linked negative movements by branch and ingredient. Use all completed Singapore days, including zero-sale days. Days left = stock / daily average when nonzero. Suggested delivery = max(0, max(reorder threshold, daily average × cover days) − stock), rounded up to 0.001. No model training, lead-time or seasonality. |
| Checkout | [app/services/checkout.py:19](../app/services/checkout.py#L19), [real-engine tests](../tests/integration/test_stock_planning_real.py) | Actor-bound digest and unique request key; identical retry returns the existing order, mismatched retry conflicts. Stable `FOR UPDATE` reads on menu, recipe, branch stock and customer rows. Recipe editing shares the menu lock. Sale, lines, movements and points commit or roll back as one SQL transaction. Lost-response retry is scoped to the same key/payload. Lock order reduces deadlock risk; shared menu rows can serialize operations across branches. |
| Inventory and loyalty | [inventory.py](../app/services/inventory.py), [loyalty.py](../app/services/loyalty.py), [routes.py:436](../app/routes.py#L436) | Delivery idempotency is separate from sale idempotency. Movement origin CHECK enforces exactly one origin and signs for sale/receipt. A multiple-of-100 redemption is checked against balance/subtotal; earning floors the net SGD total. Unique (order_id, kind), sign CHECKs and expected-balance Admin adjustments protect normal writes. Points history merges queries in Python, without a SQL UNION. |
| Indexes | [models.py](../app/models.py), [local index audit](../docs/RELATIONAL_INDEXES.md), [4B plans](phase4b_plan_summary.csv) | `ix_orders_branch_created` is declared and present locally, but synthetic review benchmark indexes and their plans do not establish production order-query speed. |

On the separate local installation, a read-only SQL transaction checked the actual unfiltered branch and item views, ranks and above-average-spender subset against independently aggregated source rows. All five branch results and 21 dish rows matched. The local forecast's 90 branch/ingredient usage totals matched independently summed order-linked deductions over the 90-day window. These are local fixture results, not production row counts.

## MongoDB

Local MongoDB **8.0.34** exposes exactly the three application collections. `reviews` and `profiles` validators match the current JSON Schema exports. All three use strict/error mode. The local `external_examples` validator has the four required source fields and the composite unique index, but lacks the optional `prediction` validation present in current source/export. This is confirmed local configuration drift, not evidence of production Atlas drift. See A8-05.

| Collection | Fields and integrity | Indexes in the local catalogue |
|---|---|---|
| reviews | Integer/long identifiers and rating 1–5, text, BSON dates, distinct string tag array, optional category object, bounded embedded replies (20), optional nested sentiment object. The validator still uses the legacy reply actor key `manager_user_id`. | Default `_id`, unique order_id, branch/date, multikey rating/tags, sentiment/date, date and _id paging. |
| profiles | Integer customer_id, bounded preference and favourite-tag arrays, optional audit identifiers/timestamp. Points remain in SQL. | Default `_id` and unique customer_id. |
| external_examples | Required source, ordinal source_row, text and binary truth label. The current declared schema also types the optional prediction subdocument separately from truth. | Default `_id` and unique (source, source_row). No SQL purchase, customer or branch link. |

[app/nosql.py:11](../app/nosql.py#L11) is authoritative for validators and indexes. Review create/edit/delete calls [owned_order](../app/routes.py#L50); creation derives branch and customer from SQL. Role and session guard rechecks the SQL user before write. Replies target existing Mongo documents without a new order lookup, using atomic conditional `$push`; Admin edits/removals compare the prior array. Profile upsert uses `$set` plus unique customer identifier; Admin routes validate SQL customer existence. Neither the writer lock nor MongoDB's single-document guarantees are a cross-database FK, atomic commit or cascade.

`feedback_pipeline` uses outer branch/date `$match` then `$facet`. The complaints output is low-star tagged reviews (`$unwind`, `$group`, `$sort`); the monthly output uses UTC month and `$avg` star score; the sentiment outputs group stored labels and count unanalysed separately. Filter bounds use Singapore calendar days, so a late-night review can legitimately belong to a different UTC month. [External analytics](../app/services/feedback_insights.py) use a distinct source match, `$set`, `$regexMatch`, facets and paged examples. Individual Yelp filters change the evaluated subset; pending or obsolete predictions are excluded from the dashboard denominator, while a neutral prediction on binary ground truth is an error. Historical deployment documents report Atlas Singapore for production. Local or opt-in Atlas development and the EC2 production stack are separate environments with independent records.

Read-only local execution compared four facet outputs (complaint tags, monthly rating, total sentiment and branch sentiment) with separate Python counts over projected fields. All agreed on the local 193-review fixture, including 25 branch/month groups. This does not replace the separately dated Atlas snapshot.

## Datasets and sentiment

Independent source fetches and ordered comparisons matched [the official UCI archive](https://archive.ics.uci.edu/dataset/331/sentiment%2Blabelled%2Bsentences) for all 1,000 Yelp lines and [the official NEA dataset](https://data.gov.sg/datasets/d_68a42f09f350881996d83f9cd73ab02f/view) for all 107 supplied records. There are 500 original labels per class and 996 distinct exact texts. NEA is 2016 reference data; five addresses locate fictional branches. Operational accounts, sales, stock, points and reviews are synthetic.

I ran the installed VADER **3.3.2** directly against every original line, independently applied the project thresholds (positive ≥ +0.05, negative ≤ −0.05, otherwise neutral), compared all scores and labels to [the raw evaluation](yelp_evaluation.json), and recomputed the metrics. The predictions agree exactly. This is an English lexicon/rule baseline with fixed thresholds and no project training; compound polarity is not confidence.

| True label | Pred. negative | Pred. neutral | Pred. positive | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Negative | 235 | 171 | 94 | 94.00% | 47.00% | 62.67% |
| Positive | 15 | 74 | 411 | 81.39% | 82.20% | 81.79% |
| Two-truth-class macro | — | — | — | 87.69% | 64.60% | 72.23% |

Accuracy **646/1,000 = 64.60%**; neutral **245/1,000 = 24.50%**, included as incorrect in accuracy and false negatives in class recall. Balanced English Yelp is neither a Singapore hawker validation set nor an estimate of sentiment prevalence. Keyword themes are case-insensitive whole-word rules with multiple categories allowed; one document can contribute once to each matching theme. I independently counted Yelp theme hits: food quality 196, waiting time 57, service 137, cleanliness 13, portion size 18, value 42. These are mentions, without negation, aspect polarity or audited topic accuracy.

## Performance

Independent offline recalculation compared every recorded JSON sample against its indexed raw CSV entry, grouped 30 measurements per configuration, sorted for median and one-based nearest-rank p95 (29th), and computed mean, sample standard deviation (n−1), minimum and maximum with high-precision arithmetic. All six statistics for all rows matched the phase CSVs and the 5E rollup; the 4B index-change and 1k scaling ratios also matched.

| Phase | Raw layer observations | Rows | Design checked |
|---|---:|---:|---|
| 4B | 360 | 12 | Three sizes (1k/10k/100k) × two engines × two index conditions. Identical generator; expected histogram independently regenerated at each size. |
| 4C | 780 | 26 | 14 direct calls × 30 plus six HTTP actions × 30 measured at two layers. Backend arrays paired by index with HTTP arrays. Pilot excluded. |
| 5D | 1,320 | 44 | 480 direct representative calls, 240 API calls tracked at two layers, 360 local/Atlas scaling calls. Checked raw pairings and expected scaling histograms. |
| Total | **2,460** | **82** | 2,040 timed calls when the second layer for each paired request is counted only once. |

The raw metadata and runner loops declare five untimed warm-ups before 30 timed samples. Warm-up latencies were not retained. The 4B and 5D scaling generator reproduced **416/4,072/40,047** qualifying records (low rated) and **832/8,144/80,094** tag counts at the respective sizes; the recorded runners checked returned answers. Historical fixture state/cleanup flags are evidence of the recorded runs, not a new database equivalence test performed today. The local/Atlas experiment uses the same client and matched fixtures on that test path, not equivalent hardware/deployment conditions or an EC2-to-Atlas Sydney–Singapore latency measurement.

The [4B plan summary](phase4b_plan_summary.csv) records MariaDB `ALL → range` for the review table (child ref lookup remains) and MongoDB `COLLSCAN → IXSCAN`. At 100k, 40,047 review rows/documents remained to examine in the indexed diagnostic; Mongo examined 80,094 keys. The one-off server plan times are not the client latency experiment. At 100k both 4B medians improve (MariaDB 184.468 → 168.190 ms; MongoDB 157.905 → 155.401 ms); both rise at 10k. MongoDB p95 at 100k rises from 198.406 to 216.824 ms. The 5D baseline at 100k was 224.656 ms local versus 198.439 ms Atlas, while the 1k comparison reverses. No overall engine winner, scaling law, cold-cache claim, network-overhead estimate or throughput conclusion follows. 4C checkout medians (8.717 ms DB-client, 16.530 ms backend, 17.996 ms HTTP) are different measurement paths; do not subtract medians to estimate overhead.

Reviewed all eight SVG/PNG pairs against their axis labels, series definitions, generating code and source statistics: 4B scalability/index effect, 4C CRUD/analytics/API, 5D operations/API/scalability. They use client medians in ms unless the label specifies backend processing. The 4B log-scale index bars and 4C log analytics bars must be read by tick/value, not by apparent bar-length ratio. 5D scalability uses a logarithmic document axis and linear latency axis. A visual/source review is not a bit-for-bit re-render of plots. [Phase 4A system configuration](../database/documentation/SYSTEM_CONFIGURATION.md), [Phase 5D config](phase5d_config.json) and [the synthesis](../docs/FINAL_PERFORMANCE_EVIDENCE.md) label the original Windows/Docker i7-1165G7/15.79 GiB experiment and MariaDB 11.4.13, local MongoDB 8.0.34 and Atlas 8.0.39 evidence separately from the production EC2 VM. The source-data hashes in the old 5E manifest have a newline convention discrepancy (A8-06); the sample values match.

## Production and recovery

| Claim | Phase 8A status and supporting evidence |
|---|---|
| Public trusted HTTPS and current entry page | Independently observed on 29 November: HTTP redirects 301 to HTTPS; valid host/IP-checked TLS via Windows curl, root HTTPS GET 200. Leaf issuer Let's Encrypt YE2, valid 29 Nov 05:51:31 UTC through 5 Dec 21:51:30 UTC. Public `/api/health`, `/api/ready`, `/docs`, `/redoc`, `/openapi.json` returned 404. Served `app.js` SHA matches Phase 7E metadata and audited source with CRLF/LF normalisation. This checks the static asset only, not the running backend Git revision. |
| EC2 and database placement | [Phase 7D host and restore evidence](PHASE7D_COMPLETION.md), [snapshot metadata](phase7d_release_evidence.json), [Compose](../compose.production.yaml), [EC2 overrides](../compose.ec2.yaml) and [Nginx](../deployment/nginx/hawkerflow-ip.conf) support a historical Sydney t4g.small, ARM64 Ubuntu 24.04.5, two logical CPUs, 2 GiB nominal (1,924,116,480 Linux-visible bytes), persistent local-to-EC2 MariaDB volume and Atlas Singapore. Atlas region/tier and AWS account-level 30 GiB gp3/EBS encryption are owner-reported in the materials; filesystem size does not establish encryption. No fresh account-level check. |
| Cookies, rotation and renewal | Current code sets browser cookies Secure in production, HttpOnly, SameSite strict and `/api` path. The API bearer mode is separate. [72 archived public assertions](phase7e_public_api.json), [release metadata](phase7e_release_metadata.json) and [Phase 7E report](PHASE7E_COMPLETION.md) record historical cookie/logout/rate-limit checks, 54 rotated passwords and revoked old sessions, dry-run renewal and deploy hook. No login, renewal or credential operation was performed in Phase 8A. A configured timer and rehearsal do not prove an unattended future renewal. |
| Preservation/restoration | Phase 7D reported SQL restore and parity across 14 tables/two views, 1,630 rows including users, with 200 orders and lines. Atlas parity at 40/50/1,000 and zero invalid links was recorded historically. [7E preservation](phase7e_preservation.json) and [restart](phase7e_restart_verification.json) report only intentional password/session changes and persisted data through restart. Phase 7B rehearsed isolated recovery; 7E new encrypted backups were authenticated/decrypted/tamper-checked. Do not describe that as a fresh full post-rotation SQL and Atlas restore. Private evidence is intentionally omitted; public verification boundaries are in A8-07. |
| Resource use | [Phase 7E consolidated snapshot](phase7e_release_evidence.json): app 66.79 / 512 MiB and 0.31% CPU; MariaDB 95.96 / 768 MiB and 0.01% CPU at the recorded instant. These are historical point samples, without current, peak or sustained capacity claims. |

## Documentation and figures

Reviewed the README, team setup, design and query catalogues, schema exports, current status, master evaluation, academic audit, evidence index and phase records covering import, schema synchronisation, benchmarks, Atlas and public release. The eight diagram pairs reviewed were full ERD, sales/loyalty, stock, reviews, profiles, external examples, system architecture and cross-store references. The individual model diagrams are fit for their named scope. The architecture figure describes software flow and must be captioned as logical; its direct browser-to-FastAPI line does not represent the production Nginx/HTTPS deployment. Use focused diagrams at normal report scale and the full diagram as an enlarged appendix.

The supplied PPTX and DOCX script contain the core assessed sequence and analysis, but their closing architecture/roadmap predates Phase 7E. The old start guide and progress report are historical. A final report, final MP4 and final submission ZIP were not located in the supplied project/deliverables; their contents, timing and completeness cannot be signed off. No fixes or report rewrites were made in Phase 8A.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `5c082139ae970c75bc32c75ef137454b1819f8ed` | `c229f6a3086491c21ce7c5952d303bd4538c2ed5` |
