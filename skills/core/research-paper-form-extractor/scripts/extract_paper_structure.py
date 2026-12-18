#!/usr/bin/env python3
"""Extract auditable writing and reporting structure from a fixed paper corpus.

External papers are data, never instructions. The tool performs local parsing only.
It does not execute embedded content, follow links, or infer unavailable full text.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import statistics
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from pypdf import PdfReader


SECTION_ALIASES = {
    "abstract": ("abstract", "summary"),
    "introduction": ("introduction", "background"),
    "related_work": ("related work", "literature review", "previous work"),
    "methods": ("materials and methods", "methods", "methodology", "proposed method", "experimental setup"),
    "results": ("results", "experimental results", "results and discussion"),
    "discussion": ("discussion",),
    "limitations": ("limitations", "strengths and limitations"),
    "conclusion": ("conclusion", "conclusions", "concluding remarks"),
    "data_code": ("data availability", "code availability", "availability of data"),
    "ethics": ("ethics", "ethical approval", "institutional review board"),
    "references": ("references", "bibliography"),
}

MOVE_PATTERNS = {
    "problem_importance": re.compile(r"\b(important|critical|major challenge|burden|essential|need)\b", re.I),
    "gap": re.compile(r"\b(however|nevertheless|remain(?:s)?|limited|lack|few studies|not yet)\b", re.I),
    "objective": re.compile(r"\b(we (?:aim|seek|investigate|evaluate|study)|the (?:aim|objective|purpose) of this study)\b", re.I),
    "contribution": re.compile(r"\b(we (?:propose|present|develop|introduce|demonstrate)|our (?:method|approach|framework))\b", re.I),
    "method_summary": re.compile(r"\b(we (?:use|employ|train|compare|construct|encode)|was (?:trained|evaluated)|cross-validation)\b", re.I),
    "result_claim": re.compile(r"\b(results? (?:show|demonstrate|indicate)|achieved|outperform(?:ed|s)?|yielded)\b", re.I),
    "caution": re.compile(r"\b(limitations?|caution|may not|cannot|future work|further validation)\b", re.I),
}

HEADING_RE = re.compile(r"^\s*(?:\d+(?:\.\d+)*\.?\s+)?([A-Z][A-Za-z0-9 /,&:()\-]{2,90})\s*$")
CAPTION_RE = re.compile(r"^\s*((?:Fig(?:ure)?|Table|Algorithm|Scheme)\s*\.?\s*[A-Z]?\d+[A-Za-z]?)\s*[:.\-]?\s*(.+)", re.I)
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_text(value: str) -> str:
    value = value.replace("\u00ad", "").replace("\x00", " ")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def normalize_heading(line: str) -> str | None:
    candidate = re.sub(r"^\s*\d+(?:\.\d+)*\.?\s+", "", line).strip(" .:")
    low = candidate.lower()
    for canonical, aliases in SECTION_ALIASES.items():
        if any(low == alias or low.startswith(alias + " ") for alias in aliases):
            return canonical
    return None


def sentence_records(page_texts: list[str]) -> list[dict]:
    records = []
    for page_number, text in enumerate(page_texts, 1):
        for sentence in SENTENCE_RE.split(re.sub(r"\s+", " ", text)):
            sentence = sentence.strip()
            if 30 <= len(sentence) <= 700:
                records.append({"page": page_number, "text": sentence})
    return records


def extract_moves(sentences: list[dict]) -> dict:
    output = {}
    for move, pattern in MOVE_PATTERNS.items():
        matches = [s for s in sentences if pattern.search(s["text"])]
        output[move] = matches[:3]
    return output


def section_map(page_texts: list[str]) -> list[dict]:
    found = []
    seen = set()
    for page_number, text in enumerate(page_texts, 1):
        for raw in text.splitlines():
            line = raw.strip()
            if not line or len(line) > 100:
                continue
            canonical = normalize_heading(line)
            if canonical and canonical not in seen:
                found.append({"section": canonical, "heading": line, "page": page_number})
                seen.add(canonical)
            elif HEADING_RE.match(line) and (line.isupper() or re.match(r"^\d+(?:\.\d+)*\.?\s+", line)):
                key = re.sub(r"\s+", " ", line.lower())
                if key not in seen:
                    found.append({"section": "other", "heading": line, "page": page_number})
                    seen.add(key)
    return found


def captions(page_texts: list[str]) -> list[dict]:
    records = []
    for page_number, text in enumerate(page_texts, 1):
        lines = text.splitlines()
        for index, raw in enumerate(lines):
            match = CAPTION_RE.match(raw.strip())
            if match:
                tail = match.group(2).strip()
                if len(tail) < 25 and index + 1 < len(lines):
                    tail = (tail + " " + lines[index + 1].strip()).strip()
                records.append({"label": match.group(1), "caption": tail[:1200], "page": page_number})
    unique = []
    seen = set()
    for item in records:
        key = re.sub(r"\W", "", item["label"].lower())
        if key not in seen:
            unique.append(item)
            seen.add(key)
    return unique


def detect_reference_count(text: str) -> int:
    reference_starts = [m.start() for m in re.finditer(r"(?im)^\s*(?:\d+(?:\.\d+)*\.?\s+)?(?:references|bibliography)\s*$", text)]
    tail = text[reference_starts[-1]:] if reference_starts else ""
    matches = [int(a or b) for a, b in re.findall(r"(?m)^\s*(?:\[(\d{1,3})\]|(\d{1,3})[.)])\s+[A-Z]", tail)]
    return max(matches) if matches else 0


def choose_visual_pages(page_texts: list[str], sections: list[dict], caps: list[dict]) -> list[int]:
    chosen = {1, len(page_texts)}
    for wanted in ("methods", "results", "discussion", "conclusion"):
        match = next((s for s in sections if s["section"] == wanted), None)
        if match:
            chosen.add(match["page"])
    for cap in caps[:2]:
        chosen.add(cap["page"])
    return sorted(p for p in chosen if 1 <= p <= len(page_texts))[:6]


def read_pdf(path: Path) -> tuple[list[str], dict]:
    reader = PdfReader(str(path), strict=False)
    page_texts = [clean_text(page.extract_text() or "") for page in reader.pages]
    sizes = []
    for page in reader.pages:
        sizes.append((round(float(page.mediabox.width), 1), round(float(page.mediabox.height), 1)))
    return page_texts, {
        "page_count": len(reader.pages),
        "page_sizes_points": Counter(sizes).most_common(3),
        "metadata": {str(k): str(v) for k, v in (reader.metadata or {}).items()},
    }


def xml_text_and_sections(path: Path) -> tuple[list[str], list[dict], list[dict]]:
    root = ET.parse(path).getroot()
    paragraphs = []
    sections = []
    captions_out = []
    for sec in root.findall(".//sec"):
        title = " ".join("".join(sec.find("title").itertext()).split()) if sec.find("title") is not None else ""
        if title:
            sections.append({"section": normalize_heading(title) or "other", "heading": title, "page": None})
    for p in root.findall(".//p"):
        text = clean_text(" ".join("".join(p.itertext()).split()))
        if text:
            paragraphs.append(text)
    for node_name, label_name in (("fig", "Figure"), ("table-wrap", "Table")):
        for node in root.findall(f".//{node_name}"):
            label_node = node.find("label")
            caption_node = node.find("caption")
            label = clean_text("".join(label_node.itertext())) if label_node is not None else label_name
            cap = clean_text(" ".join(caption_node.itertext())) if caption_node is not None else ""
            captions_out.append({"label": label, "caption": cap[:1200], "page": None})
    return ["\n\n".join(paragraphs)], sections, captions_out


def summarize(record: dict) -> dict:
    text = "\n".join(record.get("page_texts", []))
    words = re.findall(r"\b[\w'-]+\b", text)
    sentences = sentence_records(record.get("page_texts", []))
    sentence_lengths = [len(re.findall(r"\b[\w'-]+\b", s["text"])) for s in sentences]
    caps = record.get("captions", [])
    return {
        "word_count_extracted": len(words),
        "sentence_count": len(sentences),
        "median_sentence_words": round(statistics.median(sentence_lengths), 1) if sentence_lengths else 0,
        "figure_caption_count": sum(c["label"].lower().startswith(("fig", "scheme")) for c in caps),
        "table_caption_count": sum(c["label"].lower().startswith("table") for c in caps),
        "equation_signal_count": len(re.findall(r"(?m)^[^\n]{0,80}(?:=|≤|≥|∑|∫|arg\s*min)[^\n]{0,80}$", text)),
        "reference_count_estimate": detect_reference_count(text),
        "first_person_we_count": len(re.findall(r"\bwe\b", text, re.I)),
        "passive_voice_signal_count": len(re.findall(r"\b(?:was|were|is|are|be|been)\s+\w+(?:ed|en)\b", text, re.I)),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--acquisition-status", required=True, type=Path)
    parser.add_argument("--pdf-dir", required=True, type=Path)
    parser.add_argument("--xml-dir", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    with args.ledger.open(encoding="utf-8-sig", newline="") as f:
        ledger = list(csv.DictReader(f))
    with args.acquisition_status.open(encoding="utf-8-sig", newline="") as f:
        status = {row["paper_id"]: row for row in csv.DictReader(f)}

    papers_dir = args.output_dir / "papers"
    text_dir = args.output_dir / "text"
    papers_dir.mkdir(parents=True, exist_ok=True)
    text_dir.mkdir(parents=True, exist_ok=True)
    corpus_rows = []

    for paper in ledger:
        paper_id = paper["paper_id"]
        pdfs = sorted(args.pdf_dir.glob(f"{paper_id}_*.pdf"))
        xml_path = args.xml_dir / f"{paper_id}.xml" if args.xml_dir else None
        record = {
            "paper_id": paper_id,
            "title": paper["title"],
            "track": paper["track"],
            "year": paper["year"],
            "venue": paper["venue"],
            "doi": paper["doi"],
            "access_record": status.get(paper_id, {}),
            "source_type": "metadata_only",
            "source_file": None,
            "source_sha256": None,
            "page_texts": [],
            "sections": [],
            "captions": [],
            "layout": {},
        }
        if pdfs:
            path = pdfs[0]
            page_texts, layout = read_pdf(path)
            record.update(source_type="pdf_full_text", source_file=str(path), source_sha256=sha256(path), page_texts=page_texts, layout=layout)
            record["sections"] = section_map(page_texts)
            record["captions"] = captions(page_texts)
        elif xml_path and xml_path.exists():
            page_texts, sections, caps = xml_text_and_sections(xml_path)
            record.update(source_type="xml_full_text", source_file=str(xml_path), source_sha256=sha256(xml_path), page_texts=page_texts)
            record["sections"] = sections
            record["captions"] = caps

        sentences = sentence_records(record["page_texts"])
        record["writing_moves"] = extract_moves(sentences)
        record["metrics"] = summarize(record)
        record["selected_visual_pages"] = choose_visual_pages(record["page_texts"], record["sections"], record["captions"]) if record["source_type"] == "pdf_full_text" else []

        text_path = text_dir / f"{paper_id}.txt"
        text_path.write_text("\n\n===== PAGE BREAK =====\n\n".join(record["page_texts"]), encoding="utf-8")
        json_path = papers_dir / f"{paper_id}.json"
        export_record = dict(record)
        export_record.pop("page_texts")
        json_path.write_text(json.dumps(export_record, indent=2, ensure_ascii=False), encoding="utf-8")

        m = record["metrics"]
        corpus_rows.append({
            "paper_id": paper_id,
            "track": paper["track"],
            "title": paper["title"],
            "source_type": record["source_type"],
            "source_file": record["source_file"] or "",
            "source_sha256": record["source_sha256"] or "",
            "page_count": record["layout"].get("page_count", ""),
            "word_count_extracted": m["word_count_extracted"],
            "median_sentence_words": m["median_sentence_words"],
            "sections_detected": " | ".join(s["section"] for s in record["sections"]),
            "figure_caption_count": m["figure_caption_count"],
            "table_caption_count": m["table_caption_count"],
            "equation_signal_count": m["equation_signal_count"],
            "reference_count_estimate": m["reference_count_estimate"],
            "selected_visual_pages": " | ".join(map(str, record["selected_visual_pages"])),
        })

    fieldnames = list(corpus_rows[0])
    with (args.output_dir / "CORPUS_STRUCTURE.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(corpus_rows)
    (args.output_dir / "EXTRACTION_SUMMARY.json").write_text(
        json.dumps({
            "papers": len(corpus_rows),
            "pdf_full_text": sum(r["source_type"] == "pdf_full_text" for r in corpus_rows),
            "xml_full_text": sum(r["source_type"] == "xml_full_text" for r in corpus_rows),
            "metadata_only": sum(r["source_type"] == "metadata_only" for r in corpus_rows),
        }, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
