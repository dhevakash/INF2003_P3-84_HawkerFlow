# Connected demonstration walkthrough

Use fictional, clearly labelled records. Rehearse within the brief's presentation
time limit, and give every team member a clear contribution to explain.

1. Introduce the problem: sales consume shared ingredients, points must stay
   consistent, and customer feedback should be useful to branch staff.
2. Explain the database split: MariaDB owns the connected operational records;
   MongoDB owns reviews, nested replies, preferences and predicted sentiment.
3. Customer signs up and signs in. Show the four-second confirmation, their own
   points and order history. Show that management reports are unavailable to them.
4. Admin creates a Staff account or explains its protected creation. Demonstrate
   that Staff cannot manage accounts, correct points or edit recipes.
   On Customers, **Contact email** is the operational address. Change the
   sign-in email in **Accounts** as Admin.
5. Staff adds/edits a dish; Admin configures its recipe. Explain the menu/ingredient
   many-to-many relationship and why a sale needs a configured recipe.
6. Staff selects named branch/customer choices and adds two different dishes to
   one bill. Adjust a quantity, redeem available points and complete the cash sale.
   Reopen the saved receipt: paid prices are snapshots, not today's menu prices.
7. Show corresponding stock deductions and points entries. Use an ingredient
   delivery to explain the difference between a balance and movement history.
8. Open Stock forecast and select a `(sample)` ingredient. The 28-day fixture
   gives about 2-6 days of stock across branches. Explain average daily use,
   days remaining, reorder threshold and coverage target. Receiving a real sample
   delivery increases stock; refresh the forecast to see its effect. Avoid calling
   this a trained demand model.
9. In Sales insights, explain the view, CTE/window rank and above-average-spend
   query. Apply branch/date filters, change bar sorting and activate a bar to
   inspect the corresponding orders. Show older orders through Next/Previous.
10. Customer writes or edits a review for an owned purchase. Everyone can read
    anonymous shared feedback. Staff adds a separate business reply.
11. Feedback insights: toggle rating lines, focus/tap points, filter the period,
    inspect positive/neutral/negative shares and open a selected sentiment's reviews.
    Explain MongoDB match/group/unwind/facet operations. The star rating is not the
    input to the text classifier; pending analysis is separate from neutral.
12. Show actual verification evidence: final-portion concurrency, retries,
    rollback, permissions, MongoDB validation and matched-query timings. Explain
    the sentiment spot-check mistakes and benchmark limits candidly.
13. Finish with current limitations and one justified improvement, rather than
    claiming every possible business function is complete.

Use background -> SQL -> NoSQL -> optional evaluation as required by the brief.
Native-browser screenshots and a teammate fresh-machine rehearsal are separate
from automated DOM tests. Do not present the small synthetic dataset as real usage.
