# Testing and evidence

## Repeatable local checks

```powershell
.\.venv\Scripts\python.exe -m pytest -m "not integration" -q
npm ci --prefix tests/ui
npm test --prefix tests/ui
```

These checks cover domain/API logic with temporary SQLite fixtures and browser
interactions in jsdom. They include role/ownership rejections, pagination, date
boundaries, checkout/receiving retries, points, recipes, sentiment, graph controls
and sign-in expiry. DOM tests do not establish native-browser layout or GPU FPS.

## Checks on the real application databases

```powershell
docker compose exec app python scripts/run_real_checks.py
```

This runner uses the databases already configured for the app. It creates only
uniquely labelled temporary fixture rows and a uniquely named MongoDB collection.
Fixtures verify their ownership before cleanup. Existing business rows, collections
and schema are preserved. The checks cover competing sales for the final portion,
concurrent safe retries, concurrent points redemption, shortage rollback, delivery
retries, simultaneous receiving/selling, actual forecast SQL, MongoDB validator and
unique-index rejection, and a purchase-ownership rejection against real SQL data.

Other historical integration suites in tests/integration remain opt-in and have
separate environment/database guards. Running the command above does not mean
those suites were run. Consult the source and current evidence before quoting a pass.

## Sentiment spot-check

```powershell
docker compose exec app python scripts/evaluate_sentiment.py
```

The 24 manually authored English examples in data/sentiment_validation.csv are
small regression/spot-check examples, not a representative customer corpus. The
report includes every prediction, a confusion matrix and limitations. VADER uses
review text, not star ratings. Compound scores are polarity, not confidence.
Check mixed feedback, negation, sarcasm and local expressions before making claims.
The generated evidence/sentiment_evaluation.json is ignored by Git; the concise
actual results are recorded in evidence/CURRENT_VERIFICATION.md.

## Matched performance experiment

```powershell
docker compose exec app python scripts/benchmark.py --rows 1000 --repetitions 10
docker compose exec app python scripts/benchmark.py --rows 10000 --repetitions 10
```

The runner verifies SQL and MongoDB answers against a Python reference, warms each
query three times, alternates execution order, and records all timings. Each size
is measured before and after secondary indexes. Reports include SQL EXPLAIN,
MongoDB executionStats, versions, CPU information and available container limits.
Only tables/collections with this run's generated names are removed afterwards.
Raw reports remain in the app container's /code/evidence directory; copy the exact
reported files out if needed. Never generalise one workload into a universal winner.

## Manual acceptance and fresh-machine rehearsal

Follow DEMO_WALKTHROUGH.md. Check desktop, narrow windows, browser zoom, keyboard
navigation and chart focus/selection. A teammate should then run only README.md
from a fresh checkout on their laptop. Local port conflicts require local overrides;
source control does not share live database volumes or generated records.
