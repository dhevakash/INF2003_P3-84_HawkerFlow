"""Offline existence and disclosure checks for the curated Phase 5E documentation."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOCS = (
    "docs/MASTER_TECHNICAL_EVALUATION.md",
    "docs/FINAL_PERFORMANCE_EVIDENCE.md",
    "docs/MONGODB_COMPASS_GUIDE.md",
    "docs/ACADEMIC_REQUIREMENTS_AUDIT.md",
    "evidence/EVIDENCE_INDEX.md",
    "evidence/PHASE5E_COMPLETION.md",
)
LINK = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
SENSITIVE = re.compile(
    r"(?i)(?:mongodb(?:\+srv)?|mysql\+pymysql)://[^\s`<>]+@|"
    r"(?:JWT_SECRET|DATABASE_URL|MONGO_URI)\s*[:=]\s*[^\s`]+|"
    r"(?:password|passwd)\s*[:=]\s*[^\s`]+"
)


def main():
    missing_links = []
    sensitive_matches = []
    for relative in DOCS:
        path = ROOT / relative
        content = path.read_text(encoding="utf-8")
        for match in LINK.finditer(content):
            target = match.group(1).split("#", 1)[0]
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            if not (path.parent / target).exists():
                missing_links.append({"file": relative, "target": target})
        if SENSITIVE.search(content):
            sensitive_matches.append(relative)
    diagram_names = (
        "relational-erd", "relational-sales-points", "relational-stock",
        "mongo-reviews", "mongo-profiles", "mongo-external_examples",
        "system-architecture", "cross-database-relationships",
    )
    diagrams = all((ROOT / "docs/diagrams" / f"{name}.{ext}").stat().st_size > 0
                   for name in diagram_names for ext in ("dot", "svg", "png"))
    charts = all((ROOT / "evidence" / f"phase{phase}_{name}.{ext}").stat().st_size > 0
                 for phase, names in (("4b", ("scalability", "index_effect")),
                                      ("4c", ("crud", "analytics", "api")),
                                      ("5d", ("operations", "api", "scalability")))
                 for name in names for ext in ("svg", "png"))
    performance = json.loads((ROOT / "evidence/phase5e_evidence_verification.json")
                             .read_text(encoding="utf-8"))
    result = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Curated documentation/figure files only; no secret files, backups or databases opened",
        "documentation_files_checked": len(DOCS),
        "local_markdown_links_resolve": not missing_links,
        "missing_links": missing_links,
        "no_connection_uri_or_secret_assignment_in_curated_docs": not sensitive_matches,
        "sensitive_matches": sensitive_matches,
        "eight_diagrams_have_source_svg_png": diagrams,
        "eight_chart_pairs_present": charts,
        "performance_evidence_passed": performance["passed"] and
                                       performance["total_layer_observations"] == 2460,
    }
    result["passed"] = all(result[key] for key in (
        "local_markdown_links_resolve", "no_connection_uri_or_secret_assignment_in_curated_docs",
        "eight_diagrams_have_source_svg_png", "eight_chart_pairs_present",
        "performance_evidence_passed",
    ))
    (ROOT / "evidence/phase5e_documentation_verification.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": result["passed"], "missing_links": len(missing_links),
                      "diagram_count": len(diagram_names), "chart_count": 8}))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
