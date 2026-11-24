# HawkerFlow frontend and sample-data update - 24 November 2026

## Reference and implementation

Reviewed https://github.com/talizen/lunar-rover-3d-scroll at commit
411003681be8ed29f4e57764c570a768844aba85. Its procedural Three.js scene,
scroll progress and rotation choreography informed an original hawker rice bowl.
HawkerFlow retains FastAPI and vanilla JavaScript; no React migration, Node build,
external model or runtime CDN is needed. MIT notices and font licences remain local.

The coral/oxblood/cream interface uses self-hosted Manrope and Space Grotesk.
Signing in collapses the public landing page and opens the existing sidebar
workspace. Role permissions remain unchanged, including Admin-only recipe writes.

## Layout and performance fixes

- Removed overlapping secondary notes, the "Interactive illustration" caption,
  decorative backdrop, duplicate promotional section and repeated feature tags.
- Replaced independently positioned headline/notes/controls with intrinsic grid
  rows. The stage grows to fit content. Screens at most 640px high use normal
  document flow and direct chapter switching rather than pinned scrolling.
- Three.js loads during an idle period after initial content. Reduced motion and
  data-saving preferences leave the static SVG until the user enables 3D.
- Replaced continuous bobbing, steam and pointer animation with on-demand frames.
  Scroll and manual turns settle, then stop requesting frames. Changed frames
  are capped at 30 renders/second; this is a budget, not measured device FPS.
- Pixel ratio capped at 1.25 desktop and 1 for small/low-core devices; fewer rice
  instances (420/180), simpler meshes, no dynamic shadows or environment prepass.
- Offscreen, signed-in and background states suspend work. Pause freezes scroll
  rotation; manual rotation remains available. Back/forward-cache returns keep
  renderer resources, and context loss shows the fallback illustration.

## Sample data

`app/demo_data.py` contains 50 fictional customer names, 5 named branches, 20 dishes,
matching ingredient recipes, sample prices and varied rating-appropriate review
text. Fresh seeds use these values. `python -m app.cli refresh-demo-data` upgrades
recognised legacy fixtures; it is explicit and never runs at app startup.

Applied locally: 5 branches, 50 customer labels, 2 ingredient labels, 20 dishes,
20 untouched random recipes and 40 untouched seed review texts. No new orders
were generated. Historical prices and ingredient movements were not recalculated.
Existing custom entries and edited review text are protected. SQL commits before
MongoDB; repeating the command completes a partial cross-store refresh safely.

The 500,000g opening-stock examples and historical sample sale dates are retained;
this task does not claim to make every quantity a realistic operational forecast.
Old email addresses are intentionally retained so existing logins keep working.

## Verification

- 77 interface/controller tests passed. These exercise the actual scene geometry
  with a renderer spy, zero queued frames after settling, scroll coalescing,
  pause, mobile pixel budget, fallback, reduced motion, session transitions,
  permissions and the existing business forms.
- Broader Python regression run: 397 passed, 6 skipped, 49 integration checks
  deselected (`pytest -m "not integration"`), in 115.05 seconds. This includes
  fixture preservation, repeatability, fresh seeding, checkout and asset caching.
  The existing Starlette/httpx TestClient deprecation warning remains. This run
  is not a claim that the optional real-engine integration suite was executed.
- 5 read-only live checks passed: 3 DOM role/stock flows, refreshed menu/customer/
  recipe/review/receipt data, and exact file matches for all 8 frontend resources.
  Both MariaDB and MongoDB health checks returned connected.
- Before/after hashes match for every protected SQL column/table and all MongoDB
  content apart from intended seed review text. Retained: 200 orders, 200 order
  lines, 200 points entries, 75 stock receipts, 675 stock movements, 53 users,
  40 reviews and 50 profiles. A second refresh reported zero modifications.
- Local SQL and MongoDB recovery copies were saved outside the repository.
- JavaScript/Python syntax and Git whitespace checks passed.

DOM and renderer-spy checks do not establish native-browser layout, GPU quality
or measured frame rate. A native-browser visual/performance audit was unavailable
in this session. Changes are local, not committed or pushed.

## Credits

Reference MIT notice: `app/static/vendor/TALIZEN-LICENSE.txt`.
Three.js MIT notice: `app/static/vendor/THREE-LICENSE.txt`.
Font SIL OFL notices: `app/static/fonts/`.
The food model, fallback illustration, layout and HawkerFlow content are custom.

## Multi-item checkout completion

Staff/Admin now use Orders to select named branches/customers/dishes and build a
bill. Repeated additions combine, individual quantities can be edited, dishes can
be removed, and integer-cent previews show subtotal, points discount and total.
Available customer points are displayed. The existing API caps remain 20 different
dishes and 100 servings per dish. Prices/stock/points are checked by the server.

One submission sends all lines with one retry key. While saving, controls are
locked. Network/unknown server outcomes retain the exact bill/key and offer Retry
sale safely; definitive validation failures keep the bill editable. A successful
sale clears the bill, refreshes choices/points and opens its saved receipt. A failed
receipt read does not invite creating the sale again. Drafts are cleared on sign-out,
account/role changes or browser reload; unknown outcomes must be retried beforehand.

Six new DOM tests cover line merging, totals, quantities, points validation, receipt
display, retained drafts, retries, double submission and role/session behaviour.
The resulting full UI suite passed 77/77 tests. Eighteen focused Python checkout/
asset tests also passed, with the existing TestClient deprecation warning.

A real HTTP/DOM flow used labelled temporary records in the existing MariaDB:
one dish at $5.50 plus two at $4.20, 100 points redeemed, total $12.90. A shared
ingredient fell from 100g to 92g and the customer balance became 12 points.
The first successful POST response was deliberately discarded; retrying sent the
identical request/key. SQL verification found one order, two order lines, one
combined stock movement and two points entries. The actual receipt opened and
the cart cleared. Only those temporary records were removed afterwards. Native
browser visual checks remain unavailable; no schema, roles or MongoDB changes
were needed. Docker was rebuilt and the updated app is served on localhost:8080.

## Sales and ratings charts

Added a horizontal branch revenue ranking chart to Sales insights and a multi-series
monthly branch-rating SVG line chart to Feedback insights. These use the existing
SQL view/CTE/ranking results and MongoDB monthly aggregation; queries, permissions
and database records were unchanged. Charts have readable branch names, legends,
exact-data tables, no-data states and local responsive styling without a chart
library or animation. Revenue uses SGD after points discounts; ratings use a 1-5
scale and the existing UTC month boundaries. Missing review months break lines;
a single month renders markers without inventing a trend. Marker titles include
average ratings and review counts.

Six new interaction tests cover ranking order/ties, zero sales, exact figures,
branch labels, rating scale, missing/single months, empty results, safe text,
permissions and stale navigation. All 83 UI tests passed. A read-only live HTTP/
DOM check matched 5 bars and 12 rating markers to actual MariaDB/MongoDB report
results and verified that the served script matches the local source. Both database
health checks passed. Native-browser visual verification remains unavailable.
The local Docker application was rebuilt; changes have not been committed or pushed.

## Complete sample monthly review coverage

The explicit CLI command `python -m app.cli fill-review-months` now fills branch/
month review coverage across the existing seed-purchase period. Fresh MongoDB
seeding also calls it. It uses only unreviewed seed purchases with matching branch,
customer and purchase-month dates, and adds visibly labelled `[Sample review]`
MongoDB documents with synthetic provenance. It never invents purchases or changes
SQL records. Insufficient purchase coverage is reported instead of fabricated.

Applied locally: 13 new sample reviews, increasing the total from 40 to 53. All five
branches now have at least three reviews in each of July, August and September
2026 (15 branch-month aggregates). Every original review/document field and every
SQL table hash matched its pre-update snapshot. Purchase references and dates were
verified on the real databases. A repeat run added zero documents. Seven Python
sample-data tests passed. The live chart check matched all 15 markers to MongoDB
results; the existing chart logic still leaves genuine missing-data months as gaps.
Existing-record snapshots are outside Git. Changes are local, not pushed.

## Sliding navigation and clipped-table fixes

Added a header Navigation toggle with slide/collapse behaviour on desktop and a
fixed drawer on viewports up to 900px. Mobile navigation includes a close button,
backdrop, Escape dismissal, focus containment, inert background, selection dismissal
and focus return. Sidebar state is reset on sign-out, account/role changes and
responsive breakpoint changes. Drawer content scrolls vertically with padded focus
outlines; reduced-motion settings disable transitions.

The results container previously scrolled as a whole, allowing explanatory text
and the first columns to move out of view. Removed its shared scroll class. Generic
data tables now receive their own labelled, keyboard-focusable horizontal scroll
region. Text cells preserve whole words; branch/ingredient/basis columns have useful
minimum widths and numeric values stay together. Descriptive paragraphs remain in
normal document flow outside table scrolling. Database logic and records are unchanged.

Five new navigation/table tests passed, bringing the UI regression suite to 88/88.
Read-only live HTTP/DOM checks confirmed all 75 forecast rows, table-local scrolling,
full explanatory text, desktop toggle, mobile modal state and selection dismissal.
The Docker app was rebuilt and served JavaScript matched the local source.
Computer-use inventory was attempted; the browser access host reported unavailable,
so a native browser screenshot/visual confirmation could not be completed. The user's
screenshot was the visual evidence used to diagnose the original clipping.
Changes remain local and have not been pushed.
