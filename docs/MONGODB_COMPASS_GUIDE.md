# MongoDB Compass and Atlas inspection guide

This is a **manual, read-only inspection** plan for the final report. The
database screenshot checklist below is not evidence that screenshots were
taken. Keep passwords, complete URIs, account identifiers, private review
contents and Atlas project IDs out of captured images. Use the already saved
performance measurements rather than rerunning benchmarks. MongoDB's current
[Compass connection guide](https://www.mongodb.com/docs/compass/connect/)
and [pipeline Explain guide](https://www.mongodb.com/docs/compass/agg-pipeline-builder/view-pipeline-explain-plan/)
describe these controls; UI labels can change with Compass version.

## Connect to the default local database

1. Start the existing local stack with `docker compose up -d` from the
   repository root. Confirm `docker compose ps` shows the MongoDB service
   healthy. This uses the existing persistent volume; do not run a seed/import
   command for inspection.
2. In Compass, select **New Connection** and enter
   `mongodb://127.0.0.1:27017/?directConnection=true`.
   The project's local Compose MongoDB port is host-bound to 127.0.0.1 and
   currently has no MongoDB authentication. This URI contains no password.
3. Select **Connect**, then open database `hawkerflow_current`. The expected
   application collections at the last verified snapshot are `reviews` (40),
   `profiles` (50) and `external_examples` (1,000). Record a new inspection
   timestamp; counts may change after legitimate application writes.

## Connect to the verified Atlas alternative

1. In Atlas **Security → Network Access**, ensure the current machine's public
   egress IP is allowlisted. Do not broaden access to the public internet.
   The existing scoped database user needs its current `readWrite` role on
   `hawkerflow_current`; no broader role is needed just to inspect documents,
   indexes, validation or Explain plans. Compass's
   [privilege table](https://www.mongodb.com/docs/compass/connect/required-access/)
   lists the needed read operations.
2. In Atlas **Database → Clusters → HawkerFlow → Connect → Compass**, use the
   generated `mongodb+srv` string for that cluster. Supply the existing
   database user's password **inside Compass only**. Alternatively, copy the
   complete URI from the ignored local `secrets/mongo_atlas_uri` file directly
   into Compass's connection field. Do not display or paste it into a terminal,
   screenshot, report, issue or Git file. Keep normal TLS certificate and
   hostname validation enabled.
3. Open `hawkerflow_current`. The last read-only comparison on 26 November
   found the same 40/50/1,000 documents, validators and indexes as local.
   Local and Atlas do **not** automatically replicate later writes. If the
   counts differ now, record the actual counts rather than assuming migration
   failed or silently copying data.

## Reproducible inspection queries

In Compass, use each collection's **Documents** filter with these JSON values.
Use the **Documents** count or a MongoDB shell session for `countDocuments({})`;
Compass's displayed estimate may differ from an exact count after writes.

| Collection | Filter | What it checks |
|---|---|---|
| `external_examples` | `{ "source": "UCI_YELP" }` | 1,000 source rows at last snapshot |
| `external_examples` | `{ "source": "UCI_YELP", "sentiment": 0, "prediction.label": "positive" }` | 94 false positives in saved evaluation |
| `external_examples` | `{ "prediction.label": "neutral" }` | 245 neutral predictions in saved evaluation |
| `reviews` | `{ "replies.0": { "$exists": true } }` | Review documents with embedded replies, if any |
| `profiles` | `{ "dietary_preferences.0": { "$exists": true } }` | Profiles with at least one dietary preference |

The latter two counts are intentionally **not** asserted; they may reflect
later app use. In **Schema**, sample the field types and nesting; in
**Validation**, compare collection rules to
[`reviews`](../database/nosql/reviews.schema.json),
[`profiles`](../database/nosql/profiles.schema.json) and
[`external_examples`](../database/nosql/external_examples.schema.json).
In **Indexes**, record names, key order, uniqueness and index count. The
[document dictionary](MONGODB_DOCUMENT_DICTIONARY.md) explains each field and
declared index. Keep the sample size and analysis timestamp visible when
showing Compass's sampled Schema tab; it is not a complete-record proof.

In **Aggregations**, create these stages in order and run them on
`external_examples`:

```json
[
  { "$match": { "source": "UCI_YELP" } },
  { "$group": { "_id": { "truth": "$sentiment", "predicted": "$prediction.label" }, "count": { "$sum": 1 } } },
  { "$sort": { "_id.truth": 1, "_id.predicted": 1 } }
]
```

This six-cell result is the stored confusion matrix, including neutral
predictions. For the full implemented sentiment, theme and filtered dashboard
pipelines, import/copy `yelp_dashboard` and `operational_themes` from
[the exact generated pipeline export](../database/nosql/aggregation-pipelines.json).
Those exports contain aggregation expressions and no credentials. The simple
confusion pipeline is suitable for a compact screenshot; it does not replace
the application's evaluation calculation.

For a plan, use Compass's **Explain** button at the upper right of the
aggregation builder after entering a pipeline. Record scan stage, index name,
documents/keys examined and any server execution time Compass actually shows.
`executionStats` from the original workloads is already saved in
[Phase 5D plan evidence](../evidence/phase5d_plan_summary.csv) and
[Phase 4B plan evidence](../evidence/phase4b_plan_summary.csv). Running the
small read-only pipeline above is a new inspection, **not** a replacement
performance sample. Do not create benchmark indexes or 100,000-document
fixtures in Compass. MongoDB's
[Explain documentation](https://www.mongodb.com/docs/compass/agg-pipeline-builder/view-pipeline-explain-plan/)
describes the Query Performance Summary; unavailable fields should be marked
unavailable rather than inferred from client latency.

## Atlas configuration and monitoring

In Atlas **Database → Clusters**, capture the cluster's displayed name,
Free/M0 tier, provider, Singapore region, MongoDB version, replica-set type
and logical size if visible. Avoid connection-string dialogs and user/IP
access-list screens in screenshots. In the cluster's **Metrics** view, record
only displayed series with a visible time window and timestamp. MongoDB's
[Free cluster limits](https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/)
list **Connections, Logical Size, Network and Opscounter** as the Free-tier
monitoring metrics. The [Atlas metrics guide](https://www.mongodb.com/docs/atlas/monitor-cluster-metrics/)
notes monitoring may pause after seven days without activity. CPU, WiredTiger
cache, node disk IOPS and full serverStatus were unavailable to the application
user in Phase 5D; do not invent them or imply the 512 MiB allowance is a
measured free-space value. The saved
[Phase 5D configuration](../evidence/phase5d_config.json) and
[configuration report](ATLAS_PERFORMANCE_EVALUATION.md) are the existing
measurements to cite.

## Screenshot checklist for the team

These are **requested captures**, not generated artifacts. Put actual files in
an approved report-assets folder only after manual inspection, and note time,
target and Compass/Atlas version for each.

- [ ] Local `hawkerflow_current` collection list and exact 40/50/1,000 counts
      (or the changed actual counts with timestamp).
- [ ] Safe sample of `reviews` nesting (`replies`, category ratings and
      sentiment) and `profiles` preferences, with private identifiers/text
      concealed.
- [ ] Safe `external_examples` schema showing separate ground-truth
      `sentiment` and derived `prediction`, with source credit.
- [ ] Validation rules and index lists for all three collections on local and
      Atlas; show names/key order without connection details.
- [ ] Confusion-matrix aggregation results and a theme aggregation result;
      cite the saved 1,000-row source/evaluation evidence.
- [ ] Explain plan for a chosen read-only aggregation, with the actual scan,
      index and examined counts visible; identify it as an inspection run.
- [ ] Atlas cluster tier/region/version/replica-set configuration and whatever
      Free-tier Metrics charts are actually available, with time windows.

The screenshot set is supplementary. Count/fingerprint equality, benchmark
samples and plan statistics in the repository's JSON/CSV remain the reproducible
evidence; no screenshot or unavailable Atlas metric is fabricated here.
