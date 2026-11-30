# HawkerFlow facts for the final report and presentation

Phase 8A baseline. Use the [final factsheet](FINAL_PROJECT_FACTSHEET.md)
for the Phase 8C candidate and its local regression results.

Use this wording against commit `5c082139ae970c75bc32c75ef137454b1819f8ed`. Detailed methods and limits are in the [Phase 8A fact-check](../evidence/PHASE8A_FACT_CHECK.md). “Historical” means dated recorded results, not a new measurement of the private production environment.

| Subject | Report-safe fact |
|---|---|
| Application | HawkerFlow demonstrates multi-item cash-sale recording, stock movement and loyalty history, purchase-linked feedback and reports for a fictional hawker business. It has Customer, Staff and Admin access. A recorded sale does not process a real payment. |
| Architecture | FastAPI routes browser actions to MariaDB/InnoDB or MongoDB. Local Compose uses local MariaDB and MongoDB by default. The team demo was released at [its HTTPS IP](https://3.27.224.75/) with Nginx in front of FastAPI, persistent MariaDB on EC2 in Sydney and Atlas in Singapore according to the 7D/7E deployment record. An independent 8A public check confirmed reachable trusted HTTPS, redirect and the served frontend asset. Local and production data do not synchronise. |
| Relational design | MariaDB application schema: 14 InnoDB tables, 88 columns, 25 FKs, 21 CHECK predicates and two reporting views. Orders have lines recording charged unit prices. Recipe and stock junctions use composite keys. The app retains balances and ledgers deliberately. Avoid a blanket 3NF/BCNF or trigger-enforced ledger claim. |
| Transaction | The checkout transaction uses stable lock acquisition, validates stock and redeemable points, and writes the sale, lines, deductions and points in one commit. Existing request key plus matching content/actor returns the prior order. Historical real-engine tests covered one competing last-portion purchase succeeding. |
| SQL reports | Branch revenue sums net order totals. Dish sales use gross historical line values. Use `DENSE_RANK` for ties and the nested average of spending totals among buyers. Forecasts use negative order-linked movements over completed days and an arithmetic restock target, separate from live recipe quantities. |
| Document design | `reviews` embed tags, category ratings, replies and optional sentiment. `profiles` store preference arrays; `external_examples` stores Yelp truth and a separate prediction. The app validates the SQL purchase before review creation and derives the IDs from the order. MongoDB enforces at most one review per order and supports atomic single-document operations. There is no cross-store FK, cascade or distributed commit. |
| Mongo analytics | Branch/date match feeds facets for low-star complaint tags, UTC monthly mean stars, and stored text sentiment. Yelp analytics aggregate a separate collection with keyword themes. Theme counts are multi-label mentions. Dashboard filters can change evaluated denominators; pending analysis is neither neutral nor classified. |
| Dataset | The 107 historical NEA rows and all 1,000 ordered UCI Yelp lines match their official originals. Five NEA addresses ground fictional branches. 500 Yelp lines are positive, 500 negative, and 996 texts are distinct. Use [NEA attribution](https://data.gov.sg/datasets/d_68a42f09f350881996d83f9cd73ab02f/view), [UCI DOI](https://doi.org/10.24432/C57604) and [licence notes](../data/README.md). Operational customers, stock, purchases and customer feedback are synthetic. |
| Sentiment | Fixed VADER 3.3.2 English lexicon/rules, thresholds ±0.05, no project training. 646/1,000 correct, 245 neutral errors against binary labels, 87.69% two-class macro precision, 64.60% macro recall, 72.23% macro F1. These do not estimate local hawker sentiment prevalence or accuracy. Compound polarity is not confidence. |
| Performance | 2,460 latency-layer observations and 82 configurations, each with 30 measured samples after five configured warm-ups. The same request may appear as backend and HTTP layers. p95 is the 29th sorted value, SD uses n−1. The isolated CPU/client, fixture and index conditions are historical. Indexing can reduce scan work while increasing latency. No universal engine ranking, production throughput or isolated network overhead follows. |
| Deployment and recovery | Historical 7D reports Sydney t4g.small, Ubuntu 24.04.5 ARM64, 2 logical vCPUs, nominal 2 GiB and persistent MariaDB. 30 GiB encrypted gp3 and account-level Atlas particulars are owner-reported where not independently inspected. 7E reports 54 rotated credentials, secure browser cookies, rehearsed certificate renewal, preserved records and encrypted backup verification. Prior isolated restores and archive roundtrips are not proof of a new full post-rotation disaster recovery. |
| Submission | 15 visible presentation slides, six hidden supporting slides. The 9:24 script target still needs an actual normal-speed MP4 length check and names for all five participants. Update obsolete pre-release material. Final report PDF, MP4 and ZIP were not available for Phase 8A sign-off. |

Suggested assessment phrasing: “For the matched review-tag query, both engines returned the same answers. The indexed median was higher at 10k and lower at 100k in our saved run, while MongoDB's 100k p95 rose. We measured latency for this query in this environment; we did not measure production throughput.” Keep the separate per-action checkout timings in the performance section and the 7E point-in-time resource values in the deployment section.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `5c082139ae970c75bc32c75ef137454b1819f8ed` | `c229f6a3086491c21ce7c5952d303bd4538c2ed5` |
