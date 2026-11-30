# HawkerFlow verified project facts

## Current website update (Phase 8D)

Primary team URL: **https://hawkerflow.app/** through Cloudflare; direct fallback:
**https://3.27.224.75/**. The owner manually added the domain and proxy; this branch
synchronises infrastructure configuration/documentation, without deploying the
Phase 8C application candidate. See [verification](../evidence/PHASE8D_COMPLETION.md).

Phase 8C is on local `main`, based on `5c082139ae970c75bc32c75ef137454b1819f8ed`. This sheet distinguishes the Phase 8C isolated regression, the prior independent Phase 8A audit, and dated production release records.

## Database design and queries

| Subject | Assessment-ready explanation and source |
|---|---|
| Application and data ownership | FastAPI serves the browser application. MariaDB/InnoDB owns accounts, branches, menu, recipes, stock, completed cash sales and loyalty. MongoDB owns purchase reviews and embedded replies, customer preferences, and external Yelp examples. Local Compose has its own SQL and MongoDB volumes. Local data and production data evolve independently. [Models](../app/models.py), [document initialisers](../app/nosql.py) |
| Relational schema | 14 tables, 88 columns, 25 foreign keys, 21 CHECK constraints, 10 secondary UNIQUE definitions and two views. The audited MariaDB catalogue lists 30 secondary indexes including unique and FK-supporting indexes. Composite primary keys support recipes and branch ingredient balances. Order lines store paid unit prices. Cached stock/points balances are reconciled by service transactions alongside their ledgers. [SQL data dictionary](RELATIONAL_DATA_DICTIONARY.md), [schema catalogue audit](../evidence/PHASE8A_FACT_CHECK.md), [ERD](diagrams/relational-erd.svg) |
| Checkout and inventory | Combine ingredient demand across lines, lock relevant records, validate stock and points, and commit all sale and ledger writes together. The unique request key and digest return an existing order for an identical authorised retry. Concurrent, insufficient-stock and rollback paths ran on real local MariaDB. [Checkout](../app/services/checkout.py#L69), [regression results](../evidence/PHASE8C_REGRESSION_RESULTS.md) |
| Relational analytics | Two views expose net branch revenue and gross line sales. A CTE and `DENSE_RANK()` rank branch totals with ties. A nested average compares spending among purchasing customers. Forecast SQL aggregates negative order-linked movements over completed Singapore days. Estimated days use current stock divided by mean daily use. With no recent use the UI shows a reorder-threshold basis. [Sales SQL](../app/analytics.py#L5), [forecast](../app/services/forecast.py#L30) |
| MongoDB data model | Three application collections. MongoDB validators specify BSON types, including date fields and embedded objects. Reviews have unique `order_id`, profiles unique `customer_id`, external examples unique `(source, source_row)`. The API validates review ownership against SQL and derives the linked IDs. Atomic MongoDB document operations protect embedded updates. Cross-store foreign keys, cascades and atomic commits are absent. [Validators and indexes](../app/nosql.py#L12), [document dictionary](MONGODB_DOCUMENT_DICTIONARY.md), [cross-store diagram](diagrams/cross-database-relationships.svg) |
| Document analytics | Branch/date match feeds facets for low-star complaint tags (`$unwind` and `$group`), UTC monthly mean stars and text sentiment counts. Yelp uses separate truth/prediction and theme aggregations. Keyword themes can overlap. [Operational pipelines](../app/nosql.py#L93), [Yelp pipeline](../app/services/external_sentiment.py#L45), [theme pipeline](../app/services/feedback_insights.py#L17) |

The database constraints and service-level checks support different guarantees. Explain the intentional ledger redundancy and paid-price snapshots when discussing normalisation. The application records cash sales and preserves placed orders. It has no payment gateway, refund workflow or direct edit/delete of placed orders. Staff can reply to reviews, Customer can manage their own review and upsert their preferences, and Admin can delete preference profiles. [Role matrix](ROLE_PERMISSIONS.md)

## Data and sentiment

- NEA is the source of 107 historical reference rows. Five addresses anchor fictional branch locations. Operational accounts, transactions, stock and reviews are demonstration records. [Dataset provenance and licensing](../data/README.md)
- UCI's Yelp subset contains 1,000 rows and 996 distinct texts. Phase 8C imported all 1,000 and reproduced the confusion matrix with VADER 3.3.2. The rules use compound polarity thresholds −0.05 and +0.05. Neutral predictions count as errors against the binary source labels. Scores express polarity. [Sentiment implementation](../app/services/sentiment.py#L11), [evaluation method](../app/services/external_sentiment.py#L73)

| Source label | Predicted negative | Predicted neutral | Predicted positive |
|---|---:|---:|---:|
| Negative | 235 | 171 | 94 |
| Positive | 15 | 74 | 411 |

Accuracy **64.60%** (646/1,000), neutral rate **24.50%**, two-class macro precision **87.69%**, macro recall **64.60%**, macro F1 **72.23%**. VADER applies a fixed English lexicon and rules. Local expressions, sarcasm and mixed opinions limit generalisation from this corpus to hawker feedback.

## Performance evidence

The offline recomputation confirmed **2,460 latency-layer observations**, **2,040 timed operations** and **82 statistical rows** from Phases 4B, 4C and 5D. Each row has 30 measured values after five configured warm-ups. p95 is the 29th sorted sample and SD is sample SD. Backend and HTTP observations can represent the same request. At 10k rows both indexed medians increased. At 100k MariaDB median moved from 184.468 to 168.190 ms and MongoDB from 157.905 to 155.401 ms, while MongoDB p95 rose from 198.406 to 216.824 ms. Present comparisons as latency for the stated fixture, system and measurement layer. Throughput, production capacity, general engine superiority and isolated network overhead were outside the experiment. [Methods, tables and charts](FINAL_PERFORMANCE_EVIDENCE.md), [canonical evidence hashes](../evidence/phase8c_canonical_performance_sha256.json)

## Production evidence and security

Phase 7D/7E records Ubuntu 24.04.5 ARM64 on Sydney EC2 `t4g.small` with two vCPUs and nominal 2 GiB RAM. MariaDB 11.4.14 ran on EC2 with a persistent volume. Atlas 8.0.39 was reported in Singapore. The encrypted 30 GiB gp3 configuration and account-level Atlas particulars are owner-reported. The browser reaches Nginx over trusted Let's Encrypt IP HTTPS, then FastAPI over loopback. FastAPI reaches Atlas over TLS. Phase 8A independently observed trusted HTTPS and the redirect. Phase 8C exercised local code and parsed production Compose without private settings.

Phase 7E records password rotation, mounted secrets, Nginx request limits and Secure, HttpOnly, SameSite=Strict session cookies scoped to `/api`. Account/role and session-version checks run on the API. Public Nginx restricts diagnostics. Historical resource readings were point-in-time: application 66.79 MiB and MariaDB 95.96 MiB at 07:07:55 UTC on 29 November. The renewal timer and rehearsed deploy hook are evidence from release day. Operational limitations include one EC2 host, no demonstrated HA, no production load test, and monitoring and backup scheduling still requiring ownership. [Phase 7E verification](../evidence/PHASE7E_COMPLETION.md), [release runbook](PHASE7E_SECURE_PUBLIC_RELEASE.md)

An earlier isolated restore and a later post-rotation encrypted archive roundtrip answered different questions. Phase 7E reports authenticated decryption and tamper rejection of the new archives. A full post-rotation recovery was outside the recorded checks. [Restore rehearsal](PHASE7B_BACKUP_RESTORATION.md), [recovery handover](PHASE8C_DEPLOYMENT_HANDOVER.md)

## Final verification and submission

Local results: 452 backend passes with six skipped and 56 deselected in the default invocation, 53 real-engine integration passes, 10 analytics-module passes, 98 standard DOM passes, three session/health DOM passes, 15 real-HTTP UI passes and three roles verified in desktop/mobile-width Chromium. See the [detailed regression counts](../evidence/PHASE8C_REGRESSION_RESULTS.md) for overlap and limits. Final PDF, MP4 and submission archive still need assessment verification. [Report corrections](FINAL_REPORT_CORRECTIONS.md)


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `5c082139ae970c75bc32c75ef137454b1819f8ed` | `c229f6a3086491c21ce7c5952d303bd4538c2ed5` |
