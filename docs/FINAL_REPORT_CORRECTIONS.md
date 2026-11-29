# Final report Version 0.3 correction list

Use the [academic compliance matrix](../evidence/PHASE8A_COMPLIANCE_MATRIX.md) and [verified factsheet](FINAL_PROJECT_FACTSHEET.md) as the source for revisions. This list maps findings to the official template. Verify pagination and claims against the finished Version 0.3 export when it is available.

| Report section | Correction and evidence |
|---|---|
| Cover and introduction | Name all members and scope the system to fictional hawker branches, multi-item cash sales, stock, loyalty and purchase-linked feedback. Say that checkout records a cash sale. Describe the separate local and deployed environments. |
| Architecture and datasets | Replace future-tense first deployment wording with dated 7E evidence. Caption the existing architecture graphic as logical. Add a production figure showing browser → HTTPS/Nginx → FastAPI, MariaDB on Sydney EC2 and TLS to Atlas, reported in Singapore. Label the 107 historical NEA reference rows, five fictional branch locations, synthetic operational rows and the UCI Yelp corpus separately. |
| Relational implementation | Use a readable order/points or stock figure in the body and the full 14-table ERD in the appendix. Explain paid prices, composite keys, constraint examples, scope of a checkout transaction and the distinct roles of constraints and service checks. Remove any blanket normal-form guarantee, trigger-reconciled ledger claim, or promise to edit/refund placed orders. Include one test that checks the resulting database state. |
| SQL queries and application | Walk through CTE and dense rank for net branch sales, the nested above-average spending query among buyers, and historical negative movements for the forecast. Distinguish net branch revenue from gross item-line revenue. Explain the completed-day denominator, date bounds, and threshold-only forecast fallback. |
| Non-relational implementation | Include one review document with a separate embedded staff reply, the unique purchase key, BSON types, and where SQL ownership is checked. Cover review CRUD and preference upsert with Admin-only profile deletion. Avoid asserting MongoDB foreign keys, cascades, or a distributed transaction. The external examples validator upgrade was exercised on local MongoDB. |
| NoSQL analytics and sentiment | Show an operational facet or complaint-tag pipeline and distinguish it from the Yelp pipeline. Explain the binary Yelp truth and three predicted labels. Include the 2×3 confusion matrix, neutral errors, two-class macro metrics and limitations of fixed text rules. Treat overlapping themes as keyword mentions. |
| Discussions and optional performance | Cover reliability, security, scalability limits and separation of environments. State the original lab setup and workload, 30 measured repetitions and five configured warm-ups. Report 2,460 observations and 2,040 timed operations as distinct counts. Show the indexed 10k reversal and 100k MongoDB tail increase. Avoid workload-to-engine generalisations, claims about throughput and claims that HTTP minus backend medians isolates network overhead. |
| Discussions and recovery | Cite historical 7D/7E topology, cookie controls and backup evidence. Separate the earlier restore from the later archive verification, and qualify certificate renewal and resource measurements as dated. State that 8C ran locally. |
| Reflection and takeaways | Each member should explain their actual contribution and one trade-off they observed. Candidate topics include cross-store integrity, readable data modelling and a stronger repeatable recovery drill. Keep individual reflections factual. |
| References and Appendix I | Add current source/dataset links, attribution, detailed measurement tables, full-size diagrams and targeted tests. Keep the report body within 10 pages using Calibri Body 12 per the supplied brief. Exclude the cover, references and appendix from that body count. |

## Figures, slides and package checks

| Asset | Required action |
|---|---|
| Logical architecture | Retain with the new caption. Add a separate production topology to describe the network boundary. |
| Full ERD and document diagrams | Use existing verified assets. Enlarge the ERD in the appendix, and use one narrow relational and one review-document diagram in body slides/pages. |
| Benchmark charts | Re-caption the index effect and analytics log-scale figures where used. Label milliseconds, workload, client/engine/HTTP layer and sample size. If the layout reads like a race chart, replace it with labelled points or a short table. |
| Screenshots | Replace screenshots containing legacy roles, payment wording, or pre-release notes. Capture a worked result from the isolated demo, and any approved evidence imagery with identifiers masked. The Phase 8C browser run did not produce assessment screenshots. |
| Redesigned PPTX slide 21 and Felix close/Q&A script | Replace the proposed first hosted launch with the existing 7E release and dated limitations. Keep certificate monitoring, backup automation or tested recovery as future work. Update any claim that profile deletion is self-service. |
| User manual | Use the current README and connected walkthrough. Retire the standalone guide with Manager/Cashier labels, old port and old seeding command. Include the Contact email versus Accounts distinction. |
| Final deliverables | Verify the final PDF, PPTX, MP4 and source ZIP inside the outer submission ZIP. Include current source, dataset inputs and manual. Verify the normal-speed MP4 is at most ten minutes with all five presenters identified and background → SQL → NoSQL → optional evaluation order. Test a clean extraction and run. Exclude secrets, private logs, backups and database volumes. |

Phase 9A/9C still needs the finished exports, exact recording duration, page count and archive contents. The prior 9:24 figure was a script target.
