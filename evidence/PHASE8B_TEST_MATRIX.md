# Phase 8B test matrix

**P** public HTTPS read; **D** isolated Docker and real HTTP or catalogue; **R** real engines in disposable test schemas; **U** backend tests with substitutes unless marked integration; **J** jsdom; **J+HTTP** jsdom with real isolated HTTP. A pass in one environment does not certify another.

| Area and check | Environment | Result and observation |
|---|---|---|
| Public site and TLS | P | PASS. GET 200, certificate verification result 0. Unauthenticated only. |
| Live Customer, Staff, Admin protected-page/browser refresh | Production browser | NOT PERFORMED. Browser host unavailable and assigned account file not supplied at time of this run. |
| Login and roles | D/U | PASS. Three logins, wrong credentials 401, anonymous protected read 401, wrong role 403. |
| Cookie persistence and logout | D/U/J | PASS. HTTP cookie reused independently of DOM, logout invalidated cookie and prior bearer. Existing DOM session tests model refresh. Actual multi-tab Chrome persistence not verified. |
| Session expiry and Secure production cookie behaviour | U | PASS simulated expiry and HTTPS-only behaviour in supporting tests. No two-hour browser soak or production login. |
| Private diagnostics | J | PASS for intentional 404 without false outage and true failure showing unavailable. Actual public response verified separately. |
| Customer menu, history, profile, shared feedback, loyalty | D/J/J+HTTP | PASS for reads and synthetic names/emails, profile/review workflows in successful adapted case. Customer checkout correctly denied; role boundary is expected. |
| Review validation, ownership and replies | R/U/J+HTTP | PASS in real-engine stock/ownership/validator case and in working real HTTP role flows. Four separate real-role fixture savepoint failures retained as harness failures. |
| Staff branch selection, purchasing, stock and replies | D/R/J+HTTP | PASS for branch selection, operational cash sale, stock receipt/movement, reply, forecasts and authorised analytics. Role grants operations across branches; branch list/filter is not an assignment-based ACL. |
| Staff menu edits and ingredient reads | U/J/D | PASS for supported menu/recipe paths and stock choices. Separate ingredient and branch CRUD unavailable by design. Staff cannot perform Admin recipe writes or stock corrections. |
| Staff contact edit and authentication distinction | D | FAIL usability. HF8B-01. Actual login authority did not change. |
| Admin customer/staff account, activation, edit, delete eligibility | J+HTTP/U/R | PASS for successful adapted paths. Additional stale account field-set assertion in real-role suite is recorded separately. |
| Admin stock and loyalty corrections | J+HTTP/R | Database effects and role checks reached before old UI assertions failed. Competing writes, preserved orders and controlled corrections covered by R. See HF8B-04. |
| DB keys, duplicate detection, checkout atomicity, inadequate stock, rollback and concurrency | R | PASS on executed real-engine integrity suites. Asserted concrete resulting orders, balances, movements and ledgers; not merely status codes. |
| Duplicate checkout and deliveries, points redemption | R | PASS. Real concurrent retries recorded one operation; a rejected competing sale did not partially update state. |
| Reviews/profiles schema, unique review per order & bounded replies | R/U | PASS in applicable real validator/ownership and concurrency coverage; fixture failures in the separate role suite documented. |
| Sales/ranking, spend, forecast and branch/date filters | D/R/U | PASS for supported reads, real forecast calculations and zero-sales filtered result. Numeric source cross-check also reproduced in 8A on a different local dataset. |
| Ratings, complaint tags, operational sentiment, Yelp themes / confusion matrix | D/R/U/J | PASS for endpoints, known Yelp totals and confusion, empty/narrow filters and independent fixture theme checks. 8A contains independent aggregate checks against local source rows. |
| Empty state, restrictive filters, reversed dates | D/J | PASS for empty/zero responses and 422 reversed date; stale plain-text assertion in older real-HTTP suite (HF8B-04). |
| Upper year limit | D | FAIL. HF8B-02 confirmed via real HTTP. |
| Navigation, forms, chart interactions, loaders and DOM controller errors | J/J+HTTP | PASS within 101 default-plus-targeted tests and ten successful adapted workflows. The raw real-HTTP suite failed due to cookie transport. Native rendering, mobile/desktop geometry and actual browser console remain unverified. |
| Dependency failure | U/J | PASS for existing simulated readiness/outage behaviour. Isolated MongoDB service-stop attempt rejected by automatic approval review; service was not stopped. |
