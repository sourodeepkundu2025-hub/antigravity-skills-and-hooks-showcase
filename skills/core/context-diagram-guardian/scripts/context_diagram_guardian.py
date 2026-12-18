#!/usr/bin/env python3
"""
Context Diagram Guardian

Generate source-grounded Markdown sidecars for one or more Markdown artifacts.

This script intentionally avoids inferring hidden reasoning. It extracts visible
headings, links, local paths, ticket IDs, document IDs, and Mermaid blocks from
source files, then builds conservative diagrams and ledgers.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Iterable


URL_RE = re.compile(r"https?://[^\s\)\]\"'<>`]+", re.IGNORECASE)
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^\)]+)\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
FENCE_RE = re.compile(r"```mermaid\s*\n(.*?)\n```", re.IGNORECASE | re.DOTALL)
ADO_RE = re.compile(r"\b(?:ADO[- ]?|AB#)?(\d{5,6})\b", re.IGNORECASE)
JIRA_RE = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b")
DOC_RE = re.compile(r"\b(?:03-\d{5}|D\d{9})\b")
PR_URL_RE = re.compile(r"https://github\.com/([^/\s]+)/([^/\s]+)/pull/(\d+)", re.IGNORECASE)
LOCAL_PATH_RE = re.compile(
    r"(?P<path>(?:[A-Za-z]:\\|\\\\)[^\n\r\"'<>|]+?)(?=$|\n|`|\)|\]|\s{2,})"
)
SECRET_PATTERNS = [
    re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
    re.compile(r"PAT\s*[:=]\s*[A-Za-z0-9_\-]{20,}", re.IGNORECASE),
    re.compile(r"JIRA_API_TOKEN\s*[:=]\s*\S+", re.IGNORECASE),
    re.compile(r"AZURE_DEVOPS_PAT\s*[:=]\s*\S+", re.IGNORECASE),
    re.compile(r"GITHUB_PERSONAL_ACCESS_TOKEN\s*[:=]\s*\S+", re.IGNORECASE),
]


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")


def slug(value: str, max_len: int = 48) -> str:
    clean = re.sub(r"[^A-Za-z0-9_]+", "_", value).strip("_")
    if not clean:
        clean = "node"
    if len(clean) > max_len:
        digest = hashlib.sha1(value.encode("utf-8", "ignore")).hexdigest()[:8]
        clean = clean[: max_len - 9] + "_" + digest
    if clean[0].isdigit():
        clean = "N_" + clean
    return clean


def short(value: str, max_len: int = 80) -> str:
    value = " ".join(str(value).split())
    if len(value) <= max_len:
        return value
    return value[: max_len - 1] + "…"


def mermaid_label(value: str) -> str:
    escaped = str(value).replace('"', "'")
    return f'"{escaped}"'


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def has_secret(text: str) -> bool:
    return any(pattern.search(text) for pattern in SECRET_PATTERNS)


def line_for_offset(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def extract_source(path: Path) -> dict:
    text = read_text(path)
    source_id = slug(path.stem)
    headings = []
    for match in HEADING_RE.finditer(text):
        headings.append(
            {
                "level": len(match.group(1)),
                "title": match.group(2).strip(),
                "line": line_for_offset(text, match.start()),
            }
        )

    mermaid_blocks = []
    for index, match in enumerate(FENCE_RE.finditer(text), start=1):
        mermaid_blocks.append(
            {
                "index": index,
                "line": line_for_offset(text, match.start()),
                "body": match.group(1).strip(),
            }
        )

    urls = sorted(set(URL_RE.findall(text)))
    md_links = [{"label": m.group(1), "target": m.group(2)} for m in MD_LINK_RE.finditer(text)]
    local_paths = sorted(set(m.group("path").strip() for m in LOCAL_PATH_RE.finditer(text)))
    ado_ids = sorted(set(m.group(1) for m in ADO_RE.finditer(text)))
    jira_keys = sorted(set(JIRA_RE.findall(text)))
    doc_ids = sorted(set(DOC_RE.findall(text)))
    pr_urls = sorted(set(m.group(0) for m in PR_URL_RE.finditer(text)))

    return {
        "source_id": source_id,
        "path": str(path),
        "name": path.name,
        "size_bytes": path.stat().st_size,
        "has_secret_pattern": has_secret(text),
        "headings": headings,
        "mermaid_blocks": mermaid_blocks,
        "urls": urls,
        "md_links": md_links,
        "local_paths": local_paths,
        "ado_ids": ado_ids,
        "jira_keys": jira_keys,
        "doc_ids": doc_ids,
        "pr_urls": pr_urls,
    }


def mermaid_kind(body: str) -> str:
    lines = [line.strip() for line in body.strip().splitlines() if line.strip() and not line.strip().startswith("%%")]
    first = lines[0] if lines else ""
    return first.split()[0] if first else "empty"


def audit_mermaid_block(block: dict) -> list[dict]:
    body = block["body"]
    findings = []
    kind = mermaid_kind(body)
    allowed = {
        "flowchart",
        "graph",
        "sequenceDiagram",
        "classDiagram",
        "stateDiagram-v2",
        "erDiagram",
        "mindmap",
        "journey",
        "gitGraph",
        "gantt",
        "pie",
        "quadrantChart",
    }
    if kind not in allowed:
        findings.append(
            {
                "severity": "warn",
                "message": f"Unrecognized Mermaid diagram kind: {kind}",
            }
        )
    if body.count("[") != body.count("]"):
        findings.append({"severity": "error", "message": "Square bracket count is unbalanced."})
    if body.count("(") != body.count(")"):
        findings.append({"severity": "warn", "message": "Parenthesis count is unbalanced."})
    if len(body.splitlines()) > 80:
        findings.append({"severity": "warn", "message": "Diagram is large; split for readability."})
    if "-->" not in body and "---" not in body and kind in {"flowchart", "graph"}:
        findings.append({"severity": "warn", "message": "Flowchart/graph has no visible edges."})
    if not findings:
        findings.append({"severity": "ok", "message": "Basic structural audit passed."})
    return findings


def build_edges(source: dict) -> list[dict]:
    edges = []
    src = source["source_id"]
    for h in source["headings"]:
        edges.append(
            {
                "from": src,
                "to": f"{src}_heading_{h['line']}",
                "from_label": source["name"],
                "to_label": h["title"],
                "relationship": "contains",
                "confidence": "explicit",
                "evidence": f"{source['name']} line {h['line']}",
            }
        )
    for url in source["urls"]:
        edges.append(
            {
                "from": src,
                "to": slug(url),
                "from_label": source["name"],
                "to_label": short(url, 72),
                "relationship": "mentions",
                "confidence": "explicit",
                "evidence": f"URL literal in {source['name']}",
            }
        )
    for path in source["local_paths"]:
        edges.append(
            {
                "from": src,
                "to": slug(path),
                "from_label": source["name"],
                "to_label": short(path, 72),
                "relationship": "mentions",
                "confidence": "explicit",
                "evidence": f"local path literal in {source['name']}",
            }
        )
    for ticket in source["ado_ids"]:
        edges.append(
            {
                "from": src,
                "to": f"ADO_{ticket}",
                "from_label": source["name"],
                "to_label": f"ADO {ticket}",
                "relationship": "mentions",
                "confidence": "explicit",
                "evidence": f"ADO-like ID literal in {source['name']}",
            }
        )
    for key in source["jira_keys"]:
        edges.append(
            {
                "from": src,
                "to": slug(key),
                "from_label": source["name"],
                "to_label": key,
                "relationship": "mentions",
                "confidence": "explicit",
                "evidence": f"Jira key literal in {source['name']}",
            }
        )
    for doc in source["doc_ids"]:
        edges.append(
            {
                "from": src,
                "to": slug(doc),
                "from_label": source["name"],
                "to_label": doc,
                "relationship": "mentions",
                "confidence": "explicit",
                "evidence": f"document ID literal in {source['name']}",
            }
        )
    return edges


def write(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def md_table(rows: Iterable[dict], columns: list[str]) -> str:
    out = []
    out.append("| " + " | ".join(columns) + " |")
    out.append("|" + "|".join("---" for _ in columns) + "|")
    for row in rows:
        cells = []
        for col in columns:
            value = row.get(col, "")
            if isinstance(value, list):
                value = ", ".join(str(v) for v in value)
            value = str(value).replace("\n", " ").replace("|", "\\|")
            cells.append(value)
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def generated_graph(edges: list[dict], project: str) -> str:
    lines = [
        "```mermaid",
        "%% generated by context-diagram-guardian",
        "flowchart TD",
        f"  Root[{mermaid_label(project)}]",
    ]
    source_nodes = {}
    for edge in edges:
        source_nodes[edge["from"]] = edge["from_label"]
    for node, label in sorted(source_nodes.items()):
        lines.append(f"  Root --> {node}[{mermaid_label(short(label, 50))}]")
    for edge in edges[:80]:
        if edge["relationship"] == "contains":
            style = "-->"
        else:
            style = "-.->"
        lines.append(
            f"  {edge['from']} {style} {edge['to']}[{mermaid_label(short(edge['to_label'], 50))}]"
        )
    if len(edges) > 80:
        lines.append(f"  More[{mermaid_label(str(len(edges) - 80) + ' more edges in ledger')}]")
        lines.append("  Root -.-> More")
    lines.append("```")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate source-grounded context diagrams for Markdown artifacts.")
    parser.add_argument("--inputs", nargs="+", required=True, help="Markdown files to analyze.")
    parser.add_argument("--out-dir", required=True, help="Output directory for sidecar files.")
    parser.add_argument("--project", default="Context Diagram Package", help="Project/title label.")
    parser.add_argument("--update-target", default=None, help="Reserved for explicit future target mutation; not used by default.")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    input_paths = [Path(p).expanduser().resolve() for p in args.inputs]
    missing = [str(p) for p in input_paths if not p.exists()]
    if missing:
        raise SystemExit("Missing input file(s): " + "; ".join(missing))

    sources = [extract_source(path) for path in input_paths]
    edges = []
    for source in sources:
        edges.extend(build_edges(source))

    generated_at = now_iso()

    source_rows = []
    for source in sources:
        source_rows.append(
            {
                "file": source["name"],
                "path": source["path"],
                "headings": len(source["headings"]),
                "urls": len(source["urls"]),
                "local_paths": len(source["local_paths"]),
                "ado_ids": len(source["ado_ids"]),
                "jira_keys": len(source["jira_keys"]),
                "doc_ids": len(source["doc_ids"]),
                "mermaid_blocks": len(source["mermaid_blocks"]),
                "secret_pattern": "<REDACTED>" if source["has_secret_pattern"] else "no",
            }
        )

    relation_rows = [
        {
            "from": e["from_label"],
            "relationship": e["relationship"],
            "to": e["to_label"],
            "confidence": e["confidence"],
            "evidence": e["evidence"],
        }
        for e in edges
    ]

    audit_rows = []
    for source in sources:
        if source["has_secret_pattern"]:
            audit_rows.append(
                {
                    "file": source["name"],
                    "line": "",
                    "severity": "error",
                    "finding": "Secret-like pattern found; inspect before sharing generated artifacts.",
                }
            )
        for block in source["mermaid_blocks"]:
            for finding in audit_mermaid_block(block):
                audit_rows.append(
                    {
                        "file": source["name"],
                        "line": block["line"],
                        "severity": finding["severity"],
                        "finding": finding["message"],
                    }
                )

    write(
        out_dir / "CONTEXT_SOURCE_LEDGER.md",
        "\n".join(
            [
                "# Context Source Ledger",
                "",
                f"Generated: {generated_at}",
                f"Project: {args.project}",
                "",
                md_table(
                    source_rows,
                    [
                        "file",
                        "path",
                        "headings",
                        "urls",
                        "local_paths",
                        "ado_ids",
                        "jira_keys",
                        "doc_ids",
                        "mermaid_blocks",
                        "secret_pattern",
                    ],
                ),
                "",
                "## Extracted identifiers by source",
                "",
                *[
                    "\n".join(
                        [
                            f"### {source['name']}",
                            "",
                            f"- ADO IDs: {', '.join(source['ado_ids']) if source['ado_ids'] else 'none'}",
                            f"- Jira keys: {', '.join(source['jira_keys']) if source['jira_keys'] else 'none'}",
                            f"- Document IDs: {', '.join(source['doc_ids']) if source['doc_ids'] else 'none'}",
                            f"- URLs: {len(source['urls'])}",
                            f"- Local paths: {len(source['local_paths'])}",
                            "",
                        ]
                    )
                    for source in sources
                ],
            ]
        ),
    )

    write(
        out_dir / "CONTEXT_RELATION_GRAPH.md",
        "\n".join(
            [
                "# Context Relation Graph",
                "",
                f"Generated: {generated_at}",
                f"Project: {args.project}",
                "",
                generated_graph(edges, args.project),
                "",
                "## Edge ledger",
                "",
                md_table(relation_rows, ["from", "relationship", "to", "confidence", "evidence"]),
            ]
        ),
    )

    write(
        out_dir / "CONTEXT_MERMAID_AUDIT.md",
        "\n".join(
            [
                "# Context Mermaid Audit",
                "",
                f"Generated: {generated_at}",
                f"Project: {args.project}",
                "",
                "This is a structural and grounding audit, not a full Mermaid renderer.",
                "",
                md_table(audit_rows or [{"file": "all", "line": "", "severity": "ok", "finding": "No Mermaid blocks or secret-pattern findings requiring attention."}], ["file", "line", "severity", "finding"]),
            ]
        ),
    )

    write(
        out_dir / "CONTEXT_AGENT_BRIEF.md",
        "\n".join(
            [
                "# Context Agent Brief",
                "",
                f"Generated: {generated_at}",
                f"Project: {args.project}",
                "",
                "## Authoritative files",
                "",
                "- Use `CONTEXT_SOURCE_LEDGER.md` for source inventory.",
                "- Use `CONTEXT_RELATION_GRAPH.md` for diagrams and edge evidence.",
                "- Use `CONTEXT_MERMAID_AUDIT.md` before trusting existing diagrams.",
                "",
                "## Agent rules",
                "",
                "- Treat explicit edges as usable source facts.",
                "- Re-check strong-inferred edges before code/ticket/document changes.",
                "- Do not treat gaps, blocked sources, or not-extracted sources as implementation facts.",
                "- Do not rely on this package for hidden reasoning; it only maps visible artifacts.",
            ]
        ),
    )

    manifest = {
        "generated_at": generated_at,
        "project": args.project,
        "inputs": [str(p) for p in input_paths],
        "outputs": [
            str(out_dir / "CONTEXT_DIAGRAM_INDEX.md"),
            str(out_dir / "CONTEXT_SOURCE_LEDGER.md"),
            str(out_dir / "CONTEXT_RELATION_GRAPH.md"),
            str(out_dir / "CONTEXT_MERMAID_AUDIT.md"),
            str(out_dir / "CONTEXT_AGENT_BRIEF.md"),
        ],
        "sources": source_rows,
        "edge_count": len(edges),
        "audit_findings": audit_rows,
    }
    write(out_dir / "context_diagram_manifest.json", json.dumps(manifest, indent=2))

    write(
        out_dir / "CONTEXT_DIAGRAM_INDEX.md",
        "\n".join(
            [
                "# Context Diagram Index",
                "",
                f"Generated: {generated_at}",
                f"Project: {args.project}",
                "",
                "## Outputs",
                "",
                "- `CONTEXT_SOURCE_LEDGER.md`",
                "- `CONTEXT_RELATION_GRAPH.md`",
                "- `CONTEXT_MERMAID_AUDIT.md`",
                "- `CONTEXT_AGENT_BRIEF.md`",
                "- `context_diagram_manifest.json`",
                "",
                "## Summary",
                "",
                f"- Input files: {len(sources)}",
                f"- Extracted explicit edges: {len(edges)}",
                f"- Audit findings: {len(audit_rows)}",
                f"- Secret-pattern findings: {sum(1 for s in sources if s['has_secret_pattern'])}",
                "",
                "## Correctness note",
                "",
                "The generated diagrams are source-grounded to visible Markdown text. They do not prove relationships outside the extracted evidence ledger.",
            ]
        ),
    )

    print(f"Wrote diagram package to {out_dir}")
    print(f"Inputs: {len(sources)}")
    print(f"Edges: {len(edges)}")
    print(f"Audit findings: {len(audit_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
