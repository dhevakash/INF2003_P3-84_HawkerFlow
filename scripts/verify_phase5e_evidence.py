"""Offline verification of the three final performance evidence sets.

Reads saved artifacts only. Does not connect to either database or rerun benchmarks.
"""
import csv
import hashlib
import json
import math
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "evidence"


def read_csv(name):
    with (E / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def read_json(name):
    return json.loads((E / name).read_text(encoding="utf-8"))


def same(a, b):
    return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-7)


def check_samples(csv_name, expected, key_fields):
    rows = read_csv(csv_name)
    actual = {}
    for row in rows:
        key = tuple(str(row[field]) for field in key_fields)
        if key in actual:
            raise AssertionError(f"duplicate measurement key in {csv_name}: {key}")
        actual[key] = float(row.get("client_latency_ms", row.get("latency_ms")))
    assert actual.keys() == expected.keys(), f"source/CSV keys differ: {csv_name}"
    assert all(same(actual[key], value) for key, value in expected.items()), csv_name
    return rows


def check_statistics(rows, stats_name, key_fields):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[field] for field in key_fields)].append(
            float(row.get("client_latency_ms", row.get("latency_ms")))
        )
    stats = read_csv(stats_name)
    assert len(stats) == len(groups), stats_name
    seen = set()
    for row in stats:
        key = tuple(row[field] for field in key_fields)
        assert key in groups and key not in seen, (stats_name, key)
        seen.add(key)
        values = groups[key]
        assert len(values) == int(row["n"]) == 30, (stats_name, key)
        calculated = {
            "mean_ms": statistics.mean(values),
            "median_ms": statistics.median(values),
            "p95_ms": sorted(values)[math.ceil(.95 * len(values)) - 1],
            "sample_stddev_ms": statistics.stdev(values),
            "min_ms": min(values),
            "max_ms": max(values),
        }
        assert all(same(row[field], value) for field, value in calculated.items()), (
            stats_name, key
        )
    return len(stats)


def phase4b():
    expected = {}
    sources = sorted(E.glob("benchmark_*.json"))
    assert len(sources) == 3
    for path in sources:
        run = json.loads(path.read_text(encoding="utf-8"))
        for phase, detail in run["phases"].items():
            for database, sample_key in (("mariadb", "mariadb_ms"), ("mongodb", "mongodb_ms")):
                for repetition, value in enumerate(detail["samples_ms"][sample_key], 1):
                    expected[(str(run["rows"]), phase, database, str(repetition))] = value
    rows = check_samples("phase4b_raw_measurements.csv", expected,
                         ("rows", "phase", "database", "repetition"))
    count = check_statistics(rows, "phase4b_statistics.csv", ("rows", "phase", "database"))
    return len(rows), count, [path.name for path in sources]


def phase4c():
    source = "phase4c_raw_hf_perf_2e5752c29707.json"
    run = read_json(source)
    expected = {}
    for operation, detail in run["operations"].items():
        samples = ({"backend_processing": detail["backend_samples_ms"],
                    "http_client": detail["http_samples_ms"]} if operation.startswith("api_")
                   else {"database_client": detail["samples_ms"]})
        for layer, values in samples.items():
            for repetition, value in enumerate(values, 1):
                expected[(run["isolated_database_id"], operation, layer, str(repetition))] = value
    rows = check_samples("phase4c_raw_measurements.csv", expected,
                         ("run_id", "operation", "layer", "repetition"))
    count = check_statistics(rows, "phase4c_latency_statistics.csv", ("operation", "layer"))
    return len(rows), count, [source]


def phase5d():
    expected = {}
    source = "phase5d_operations.json"
    run = read_json(source)
    for operation, detail in run["measurements"].items():
        for target, values in detail["samples_ms"].items():
            for repetition, value in enumerate(values, 1):
                expected[("representative", operation, "none", "db_client", target,
                          str(repetition))] = value
    for operation, detail in run["api"].items():
        for target, layers in detail["samples"].items():
            for scope in ("backend_ms", "http_ms"):
                for repetition, value in enumerate(layers[scope], 1):
                    expected[("representative", operation, "none", scope, target,
                              str(repetition))] = value
    sources = [source]
    for size in (1000, 10000, 100000):
        name = f"phase5d_scale_{size}.json"
        sources.append(name)
        run = read_json(name)
        for phase, detail in run["phases"].items():
            for target, values in detail["samples_ms"].items():
                for repetition, value in enumerate(values, 1):
                    expected[(str(size), "review_tag_aggregation", phase, "db_client",
                              target, str(repetition))] = value
    rows = check_samples("phase5d_raw_measurements.csv", expected,
                         ("workload", "operation", "phase", "scope", "target", "repetition"))
    count = check_statistics(rows, "phase5d_statistics.csv",
                             ("workload", "operation", "phase", "scope", "target"))
    return len(rows), count, sources


def main():
    phases = {"phase4b": phase4b(), "phase4c": phase4c(), "phase5d": phase5d()}
    counts = [value[0] for value in phases.values()]
    assert counts == [360, 780, 1320] and sum(counts) == 2460
    assert [value[1] for value in phases.values()] == [12, 26, 44]
    existing = {name: read_json(name)["passed"] for name in
                ("phase4b_verification.json", "phase4c_verification.json",
                 "phase5d_verification.json")}
    assert all(existing.values())
    normalized = []
    fields = ("mean_ms", "median_ms", "p95_ms", "sample_stddev_ms", "min_ms", "max_ms")
    for row in read_csv("phase4b_statistics.csv"):
        normalized.append({"phase": "4B", "workload": f'{row["rows"]} reviews',
                           "operation": "review_tag_aggregation", "variant": row["phase"],
                           "layer": "database_client", "target": row["database"],
                           "n": row["n"], **{field: row[field] for field in fields},
                           "source_csv": "phase4b_statistics.csv"})
    for row in read_csv("phase4c_latency_statistics.csv"):
        target = ("mariadb" if row["operation"].startswith("mariadb_") else
                  "mongodb" if row["operation"].startswith("mongodb_") else "local_api")
        normalized.append({"phase": "4C", "workload": "individual_action",
                           "operation": row["operation"], "variant": "none",
                           "layer": row["layer"], "target": target, "n": row["n"],
                           **{field: row[field] for field in fields},
                           "source_csv": "phase4c_latency_statistics.csv"})
    for row in read_csv("phase5d_statistics.csv"):
        normalized.append({"phase": "5D", "workload": row["workload"],
                           "operation": row["operation"], "variant": row["phase"],
                           "layer": row["scope"], "target": row["target"], "n": row["n"],
                           **{field: row[field] for field in fields},
                           "source_csv": "phase5d_statistics.csv"})
    assert len(normalized) == 82
    with (E / "phase5e_latency_statistics.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(normalized[0]))
        writer.writeheader()
        writer.writerows(normalized)
    files = sorted({name for _, _, sources in phases.values() for name in sources} |
                   {f"{phase}_{kind}.csv" for phase, kind in
                    (("phase4b", "raw_measurements"), ("phase4b", "statistics"),
                     ("phase4c", "raw_measurements"), ("phase4c", "latency_statistics"),
                     ("phase5d", "raw_measurements"), ("phase5d", "statistics"))})
    output = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "method": "Offline source-JSON-to-CSV equality and recomputed nearest-rank P95, sample SD and other statistics; no database operations",
        "passed": True,
        "phase_counts": {name: {"observations": value[0], "statistical_rows": value[1]}
                         for name, value in phases.items()},
        "total_layer_observations": sum(counts),
        "independent_requests_warning": "Phase 4C and 5D backend and HTTP rows are paired measurement layers of the same requests; 2,460 is not a count of independent requests.",
        "prior_verifiers_passed": existing,
        "source_sha256": {name: hashlib.sha256((E / name).read_bytes()).hexdigest()
                          for name in files},
    }
    path = E / "phase5e_evidence_verification.json"
    path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": True, "observations": sum(counts),
                      "statistical_rows": sum(value[1] for value in phases.values())}))


if __name__ == "__main__":
    main()
