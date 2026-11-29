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

The opt-in role suite uses local MariaDB and MongoDB. Set
`RUN_BACKEND_ROLE_INTEGRATION=1`, `ROLE_API_TEST_DATABASE_URL` to a local
SQLAlchemy URL ending in a `_test` database, and `ROLE_API_TEST_MONGO_URI`
to a local standalone MongoDB server. Use dedicated Docker test servers; the
SQL user needs permission to create and drop the fixture databases. Each test
creates and removes its UUID-named SQL and MongoDB databases. No demo seed
is required. See [Phase 8C regression results](../evidence/PHASE8C_REGRESSION_RESULTS.md)
for the exact invocation and the separate real-HTTP UI fixture.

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

## Real-world dataset evaluation

For dataset evaluation (not a performance benchmark), see
[dataset verification](../evidence/DATASET_INTEGRATION.md). Run:

```powershell
docker compose exec -T -e RUN_DATASET_INTEGRATION=1 app python -m pytest tests/test_external_sentiment.py tests/test_reporting.py tests/test_demo_data.py tests/test_forecast_demo.py -q
docker compose exec -T app python scripts/evaluate_sentiment.py --dataset yelp
```

The opt-in dataset tests create a UUID-named MongoDB collection and a separate
UUID-named test database for legacy validator upgrades. Both are cleaned in `finally`.
They test actual validators/indexes/import/aggregation without operational fixtures.
Ordinary runs skip this case. The 1,000 source rows include four repeated sentences.
Neutral predictions are not forced into a binary class or excluded from metrics.

## Matched performance experiment

```powershell
Get-Content scripts/benchmark.py -Raw | docker compose exec -T app python - --rows 1000 --repetitions 30
Get-Content scripts/benchmark.py -Raw | docker compose exec -T app python - --rows 10000 --repetitions 30
Get-Content scripts/benchmark.py -Raw | docker compose exec -T app python - --rows 100000 --repetitions 30
```

The runner verifies SQL and MongoDB answers against a Python reference, warms each
query five times, alternates execution order, and records all timings. Use at least
30 measured repetitions for each size. Each size
is measured before and after secondary indexes. Reports include SQL EXPLAIN,
MongoDB executionStats, versions, CPU information and available container limits.
Only tables/collections with this run's generated names are removed afterwards.
Raw reports remain in the app container's /code/evidence directory; copy the exact
reported files out if needed. Run `python scripts/report_benchmark.py` on the host
after copying one report for each required size to produce CSV tables and charts.
See `database/documentation/PERFORMANCE_EVALUATION.md` for the Phase 4B results.
Never generalise one workload into a universal winner.

## Individual action latency experiment (Phase 4C)

```powershell
python scripts/run_benchmark_actions.py
python scripts/report_benchmark_actions.py
python scripts/verify_benchmark_actions.py
```

The runner creates dedicated UUID-named MariaDB and MongoDB databases, measures
SQL and MongoDB CRUD, checkout, replies, analytics, and six real-HTTP API actions,
then removes the test databases and temporary MariaDB grant. It runs five warm-ups
and 30 measured repetitions per action. API backend timing is provided only by
the runner's temporary ASGI wrapper; normal application middleware is unchanged.
See `database/documentation/APPLICATION_LATENCY_ANALYSIS.md` for the actual
measurements, scope distinctions, charts, plans and limitations.

## Manual acceptance and fresh-machine rehearsal

Follow DEMO_WALKTHROUGH.md. Check desktop, narrow windows, browser zoom, keyboard
navigation and chart focus/selection. A teammate should then run only README.md
from a fresh checkout on their laptop. Local port conflicts require local overrides;
source control does not share live database volumes or generated records.
