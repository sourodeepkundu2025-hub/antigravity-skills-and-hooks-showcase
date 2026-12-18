#!/usr/bin/env python3
"""Audit a Generic IDF DOCX before patent release.

The script checks the repeated failure modes that have caused rework:
weak/draft prose, wrong IDF section order, prior-art table schema drift,
local-path or tool metadata leakage, Word comments/revisions, external links,
and duplicate embedded media.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from zipfile import ZipFile

from docx import Document


DEFAULT_BANNED_TERMS = [
    "synthetic",
    "illustrative",
    "proposed",
    "candidate",
    "obviousness",
    "high risk",
    "not clinical",
    "quantum superiority",
    "AI-generated",
    "Codex",
    "paper reported",
    "needs review",
    "local path",
]

LEAKAGE_PATTERNS = [
    r"C:\\Users\\",
    r"C:/Users/",
    r"\.orchestration",
    r"generated_images",
    r"build notes?",
    r"draft marker",
    r"notebook filename",
    r"\.ipynb",
    r"\.csv",
]

PRIOR_ART_HEADERS = [
    "Patent / Publication / Date (link)",
    "Core Innovation / Key Description",
    "Technical Limitations / Gaps Identified",
    "Relevance to Present Invention",
]

REQUIRED_SECTIONS = [
    "Title of the invention",
    "Field / Area of invention",
    "Prior Patents and Publications from literature",
    "Summary and background of the invention",
    "Objectives of invention",
    "5A. Novelty and Key Advantage",
    "Working principle of the invention",
    "Workflow of the invention",
    "Description of the invention in detail",
    "Figures Description",
    "Experimental validation results",
    "What aspects of the invention need protection",
    "Detailed aspects requiring protection",
    "Technology readiness level",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def visible_blocks(document: Document) -> list[dict[str, str]]:
    blocks: list[dict[str, str]] = []
    for index, paragraph in enumerate(document.paragraphs):
        text = " ".join(paragraph.text.split())
        if text:
            blocks.append({"location": f"paragraph:{index + 1}", "text": text})
    for table_index, table in enumerate(document.tables):
        for row_index, row in enumerate(table.rows):
            for cell_index, cell in enumerate(row.cells):
                text = " ".join(cell.text.split())
                if text:
                    blocks.append(
                        {
                            "location": f"table:{table_index + 1}:row:{row_index + 1}:cell:{cell_index + 1}",
                            "text": text,
                        }
                    )
    return blocks


def find_section_positions(blocks: list[dict[str, str]]) -> dict[str, int]:
    positions: dict[str, int] = {}
    for section in REQUIRED_SECTIONS:
        section_lower = section.lower()
        for index, block in enumerate(blocks):
            if section_lower in block["text"].lower():
                positions[section] = index
                break
    return positions


def audit_prior_art_table(document: Document) -> list[str]:
    findings: list[str] = []
    found = False
    normalized_target = [h.lower() for h in PRIOR_ART_HEADERS]
    for table_index, table in enumerate(document.tables):
        if not table.rows:
            continue
        first_row = [" ".join(cell.text.split()) for cell in table.rows[0].cells]
        first_row_lower = [x.lower() for x in first_row]
        if any("patent / publication / date" in cell for cell in first_row_lower):
            found = True
            if first_row_lower[:4] != normalized_target:
                findings.append(
                    f"prior-art table {table_index + 1} header mismatch: {first_row[:4]}"
                )
    if not found:
        findings.append("prior-art table with required first column was not found")
    return findings


def audit_docx_package(path: Path) -> tuple[dict[str, object], list[str]]:
    findings: list[str] = []
    with ZipFile(path) as archive:
        names = archive.namelist()
        rel_text = "\n".join(
            archive.read(name).decode("utf-8", "ignore")
            for name in names
            if name.endswith(".rels")
        )
        body_xml = "\n".join(
            archive.read(name).decode("utf-8", "ignore")
            for name in names
            if name in {"word/document.xml", "word/header1.xml", "word/footer1.xml"}
        )
        media_hashes: dict[str, list[str]] = {}
        for name in names:
            if name.startswith("word/media/"):
                media_hashes.setdefault(hashlib.sha256(archive.read(name)).hexdigest(), []).append(name)
        duplicate_media = [items for items in media_hashes.values() if len(items) > 1]
        checks = {
            "comments_xml": any("comments.xml" in name for name in names),
            "tracked_insertions_body": bool(re.search(r"<w:ins[\s>]", body_xml)),
            "tracked_deletions_body": bool(re.search(r"<w:del[\s>]", body_xml)),
            "external_relationships": 'TargetMode="External"' in rel_text,
            "local_path_refs": ("C:\\Users" in body_xml) or ("C:/Users" in body_xml),
            "media_files": sum(1 for name in names if name.startswith("word/media/")),
            "duplicate_media_groups": len(duplicate_media),
        }
    for key in [
        "comments_xml",
        "tracked_insertions_body",
        "tracked_deletions_body",
        "external_relationships",
        "local_path_refs",
    ]:
        if checks[key]:
            findings.append(f"package check failed: {key}")
    if duplicate_media:
        findings.append(f"duplicate embedded media groups: {len(duplicate_media)}")
    return checks, findings


def audit(path: Path, banned_terms: list[str]) -> dict[str, object]:
    document = Document(str(path))
    blocks = visible_blocks(document)
    positions = find_section_positions(blocks)
    missing_sections = [section for section in REQUIRED_SECTIONS if section not in positions]
    section_order_ok = not missing_sections and all(
        positions[REQUIRED_SECTIONS[index]] < positions[REQUIRED_SECTIONS[index + 1]]
        for index in range(len(REQUIRED_SECTIONS) - 1)
    )
    weak_hits = []
    for term in banned_terms:
        for block in blocks:
            if term in block["text"]:
                weak_hits.append(
                    {"term": term, "location": block["location"], "excerpt": block["text"][:240]}
                )
    leakage_hits = []
    for pattern in LEAKAGE_PATTERNS:
        rx = re.compile(pattern, re.IGNORECASE)
        for block in blocks:
            if rx.search(block["text"]):
                leakage_hits.append(
                    {"pattern": pattern, "location": block["location"], "excerpt": block["text"][:240]}
                )
    package_checks, package_findings = audit_docx_package(path)
    prior_art_findings = audit_prior_art_table(document)
    findings = []
    if missing_sections:
        findings.append(f"missing IDF sections: {', '.join(missing_sections)}")
    if not section_order_ok:
        findings.append("IDF sections are not in canonical order")
    if weak_hits:
        findings.append(f"weak/draft prose hits: {len(weak_hits)}")
    if leakage_hits:
        findings.append(f"visible leakage hits: {len(leakage_hits)}")
    findings.extend(prior_art_findings)
    findings.extend(package_findings)
    status = "passed" if not findings else "failed"
    return {
        "status": status,
        "document": str(path),
        "sha256": sha256(path),
        "paragraphs": len(document.paragraphs),
        "tables": len(document.tables),
        "inline_shapes": len(document.inline_shapes),
        "missing_sections": missing_sections,
        "section_order_ok": section_order_ok,
        "weak_hits": weak_hits,
        "leakage_hits": leakage_hits,
        "prior_art_findings": prior_art_findings,
        "package_checks": package_checks,
        "package_findings": package_findings,
        "findings": findings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit a Generic IDF DOCX for submission readiness.")
    parser.add_argument("docx", type=Path)
    parser.add_argument("--out", type=Path, help="Write JSON report to this path.")
    parser.add_argument(
        "--allow-term",
        action="append",
        default=[],
        help="Remove a default banned term for cases where it is required by evidence wording.",
    )
    args = parser.parse_args()
    if not args.docx.exists():
        print(f"missing DOCX: {args.docx}", file=sys.stderr)
        return 2
    banned_terms = [term for term in DEFAULT_BANNED_TERMS if term not in set(args.allow_term)]
    report = audit(args.docx, banned_terms)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
