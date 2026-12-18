#!/usr/bin/env python3
"""Validate corpus identity, lineage, access lanes, profiles, and derived artifacts."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

from pypdf import PdfReader


STOP = {"with", "from", "using", "based", "method", "model", "study", "classification", "learning", "deep", "acute", "paper"}


def rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def title_tokens(title: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", title.lower()) if len(t) >= 4 and t not in STOP}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--acquisition-status", required=True, type=Path)
    parser.add_argument("--structure-csv", required=True, type=Path)
    parser.add_argument("--paper-json-dir", required=True, type=Path)
    parser.add_argument("--profiles-dir", required=True, type=Path)
    parser.add_argument("--visual-dir", required=True, type=Path)
    parser.add_argument("--pdf-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    ledger = rows(args.ledger)
    acquisition = rows(args.acquisition_status)
    structure = rows(args.structure_csv)
    errors = []
    warnings = []
    ids = [r["paper_id"] for r in ledger]

    if len(ledger) != len(set(ids)):
        errors.append("ledger paper_id values are not unique")
    for label, collection in (("acquisition", acquisition), ("structure", structure)):
        collection_ids = [r["paper_id"] for r in collection]
        if collection_ids != ids:
            errors.append(f"{label} IDs/order do not exactly match the frozen ledger")

    profile_ids = sorted(p.name.split("_PHD_STUDY_PROFILE.md")[0] for p in args.profiles_dir.glob("*_PHD_STUDY_PROFILE.md"))
    if profile_ids != sorted(ids):
        errors.append("profile set does not exactly match the frozen ledger")
    json_ids = sorted(p.stem for p in args.paper_json_dir.glob("*.json"))
    if json_ids != sorted(ids):
        errors.append("paper JSON set does not exactly match the frozen ledger")

    ledger_by_id = {r["paper_id"]: r for r in ledger}
    structure_by_id = {r["paper_id"]: r for r in structure}
    canonical_pdfs = sorted(args.pdf_dir.glob("LIT-*.pdf"))
    tracked_pdf_paths = set()
    identity_checks = []

    for paper_id in ids:
        record_path = args.paper_json_dir / f"{paper_id}.json"
        if not record_path.exists():
            continue
        record = json.loads(record_path.read_text(encoding="utf-8"))
        lane = record.get("source_type")
        source = Path(record["source_file"]) if record.get("source_file") else None
        if lane == "pdf_full_text":
            if not source or not source.exists():
                errors.append(f"{paper_id}: PDF source missing")
                continue
            tracked_pdf_paths.add(source.resolve())
            with source.open("rb") as f:
                if f.read(5) != b"%PDF-":
                    errors.append(f"{paper_id}: invalid PDF signature")
            actual_hash = sha256(source)
            if actual_hash.lower() != (record.get("source_sha256") or "").lower():
                errors.append(f"{paper_id}: source hash mismatch")
            try:
                reader = PdfReader(str(source), strict=False)
                first = " ".join((p.extract_text() or "") for p in reader.pages[:2])
                expected = title_tokens(ledger_by_id[paper_id]["title"])
                observed = title_tokens(first)
                overlap = len(expected & observed) / max(1, len(expected))
                identity_checks.append({"paper_id": paper_id, "title_token_overlap": round(overlap, 3)})
                if overlap < 0.55:
                    errors.append(f"{paper_id}: PDF title identity overlap too low ({overlap:.3f})")
            except Exception as exc:
                errors.append(f"{paper_id}: PDF parse failed: {exc}")
            if not (args.visual_dir / f"{paper_id}_VISUAL_AUDIT_CONTACT_SHEET.png").exists():
                errors.append(f"{paper_id}: visual-audit contact sheet missing")
        elif lane == "metadata_only":
            row = structure_by_id[paper_id]
            if int(row.get("word_count_extracted") or 0) != 0 or row.get("source_file"):
                errors.append(f"{paper_id}: metadata-only row contains full-text-derived values")
        else:
            errors.append(f"{paper_id}: unsupported source_type {lane!r}")

    untracked = [str(p) for p in canonical_pdfs if p.resolve() not in tracked_pdf_paths]
    if untracked:
        errors.append(f"untracked canonical PDFs: {untracked}")
    if len(canonical_pdfs) != len(tracked_pdf_paths):
        errors.append(f"canonical PDF count {len(canonical_pdfs)} != tracked full-text PDF count {len(tracked_pdf_paths)}")

    acquisition_counts = {}
    for row in acquisition:
        acquisition_counts[row["status"]] = acquisition_counts.get(row["status"], 0) + 1
    metadata_count = sum(r["source_type"] == "metadata_only" for r in structure)
    if metadata_count != acquisition_counts.get("full_text_not_recovered", 0):
        errors.append("metadata-only count does not match acquisition unrecovered count")

    report = {
        "status": "PASS" if not errors else "FAIL",
        "corpus_count": len(ledger),
        "pdf_full_text_count": len(tracked_pdf_paths),
        "metadata_only_count": metadata_count,
        "profile_count": len(profile_ids),
        "canonical_pdf_count": len(canonical_pdfs),
        "acquisition_status_counts": acquisition_counts,
        "identity_checks": identity_checks,
        "errors": errors,
        "warnings": warnings,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if not errors else 1)


if __name__ == "__main__":
    main()
