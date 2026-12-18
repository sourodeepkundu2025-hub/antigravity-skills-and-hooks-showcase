#!/usr/bin/env python3
import argparse
import csv
import json
from pathlib import Path

PAPER_REQUIRED = {
    "paper_id", "track", "title", "year", "venue", "publisher_url", "legal_fulltext_url",
    "google_scholar_query_url", "citation_proxy_source", "citation_proxy_count",
    "dataset", "prediction_unit", "split_and_validation_protocol", "method",
    "primary_metrics", "figures_and_tables_schema", "direct_comparability",
    "comparison_caveat", "verification_status", "is_retracted", "identifier_type",
    "identifier_value", "access_status", "license_or_access_basis", "backend_status",
    "hardware_or_simulator_name", "qubits", "shots",
    "preprocessing_and_leakage_controls", "tuning_protocol", "uncertainty_method",
    "field_evidence_level", "field_evidence_locator", "retraction_check_source",
    "retraction_check_date",
}
VENUE_REQUIRED = {
    "rank", "venue", "publisher", "ranking_status", "official_scope_url",
    "official_author_guide_url", "access_model", "apc_snapshot", "fit_after_required_uplift",
    "current_preview_decision", "primary_risk",
}
VENUE_RANKING_REQUIRED = {
    "ranking_system", "ranking_year", "quartile", "category_detail", "quartile_evidence_url",
}

def load_csv(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))

def check_rows(rows, required, identity, errors):
    if not rows:
        errors.append(f"{identity}: no rows")
        return
    missing_headers = sorted(required - set(rows[0]))
    if missing_headers:
        errors.append(f"{identity}: missing headers {missing_headers}")
    for index, row in enumerate(rows, start=2):
        for field in required:
            if field in row and not str(row[field]).strip():
                errors.append(f"{identity}:{index}: blank required field {field}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--papers", required=True)
    parser.add_argument("--venues", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--expected-papers", type=int)
    parser.add_argument("--required-paper-field", action="append", default=[])
    parser.add_argument("--required-quartile", action="append", default=[])
    args = parser.parse_args()

    papers, venues, errors, warnings = load_csv(args.papers), load_csv(args.venues), [], []
    check_rows(papers, PAPER_REQUIRED | set(args.required_paper_field), "papers", errors)
    check_rows(venues, VENUE_REQUIRED, "venues", errors)
    dois = [r.get("doi", "").lower().strip() for r in papers if r.get("doi", "").strip()]
    identifiers = [(r.get("identifier_type", "").lower().strip(), r.get("identifier_value", "").lower().strip()) for r in papers]
    ids = [r.get("paper_id", "").strip() for r in papers]
    if len(dois) != len(set(dois)): errors.append("papers: duplicate nonblank DOI")
    if len(identifiers) != len(set(identifiers)): errors.append("papers: duplicate identifier_type/identifier_value")
    if len(ids) != len(set(ids)): errors.append("papers: duplicate paper_id")
    if args.expected_papers is not None and len(papers) != args.expected_papers:
        errors.append(f"papers: expected {args.expected_papers}, found {len(papers)}")
    retracted = [r.get("paper_id") for r in papers if r.get("is_retracted", "").lower() == "true"]
    if retracted: errors.append(f"papers: retracted records retained {retracted}")
    for row in papers:
        doi = row.get("doi", "")
        identifier_type = row.get("identifier_type", "")
        identifier_value = row.get("identifier_value", "")
        if identifier_type == "doi" and not doi.startswith("10."):
            errors.append(f"papers: invalid DOI form for {row.get('paper_id')}")
        if not identifier_value:
            errors.append(f"papers: missing identifier_value for {row.get('paper_id')}")
        if not doi and identifier_type not in {"arxiv", "pmid", "pmcid", "proceedings"}:
            errors.append(f"papers: missing supported identifier for {row.get('paper_id')}")
        if "scholar.google.com/scholar?q=" not in row.get("google_scholar_query_url", ""):
            errors.append(f"papers: missing Scholar title query for {row.get('paper_id')}")
    quartiles = sorted({r.get("quartile", "") for r in venues})
    decisions = sorted({r.get("current_preview_decision", "") for r in venues})
    for index, venue in enumerate(venues, start=2):
        if venue.get("ranking_status") != "NOT_REQUESTED":
            for field in VENUE_RANKING_REQUIRED:
                if not venue.get(field, "").strip():
                    errors.append(f"venues:{index}: blank ranking field {field}")
    for required_quartile in args.required_quartile:
        if not any(required_quartile in q for q in quartiles):
            errors.append(f"venues: required quartile not present: {required_quartile}")
    tracks = sorted({r.get("track", "") for r in papers})
    report = {
        "status": "PASS" if not errors else "FAIL",
        "paper_count": len(papers), "venue_count": len(venues),
        "paper_track_counts": {t: sum(r.get("track") == t for r in papers) for t in tracks},
        "venue_quartiles": quartiles, "venue_decisions": decisions,
        "errors": errors, "warnings": warnings,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    raise SystemExit(1 if errors else 0)

if __name__ == "__main__":
    main()
