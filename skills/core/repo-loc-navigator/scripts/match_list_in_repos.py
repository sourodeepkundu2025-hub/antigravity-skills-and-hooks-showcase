#!/usr/bin/env python3
"""Match package/string lists against repositories with file and line evidence."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable


TOKEN_RE = re.compile(r"\b(?:[a-zA-Z_][\w]*\.)+[a-zA-Z_][\w]*\b")

DEFAULT_SKIP_DIRS = {
    ".git",
    ".gradle",
    ".idea",
    ".settings",
    "build",
    "out",
    "node_modules",
    "__pycache__",
}

DEFAULT_SKIP_EXTS = {
    ".apk",
    ".aar",
    ".class",
    ".dex",
    ".gif",
    ".ico",
    ".jar",
    ".jpg",
    ".jpeg",
    ".keystore",
    ".mp3",
    ".mp4",
    ".pdf",
    ".png",
    ".so",
    ".ttf",
    ".webp",
    ".whl",
    ".zip",
}


@dataclass
class Hit:
    repo: str
    token: str
    path: str
    line: int
    text: str


def parse_repo(value: str) -> tuple[str, Path]:
    if "=" not in value:
        path = Path(value)
        return path.name, path
    name, path = value.split("=", 1)
    return name.strip(), Path(path)


def extract_tokens(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    tokens: list[str] = []
    seen: set[str] = set()
    for match in TOKEN_RE.finditer(text):
        token = match.group(0).strip()
        if token not in seen:
            seen.add(token)
            tokens.append(token)
    return tokens


def should_skip(path: Path, root: Path) -> bool:
    try:
        rel_parts = path.relative_to(root).parts
    except ValueError:
        rel_parts = path.parts
    if any(part in DEFAULT_SKIP_DIRS for part in rel_parts):
        return True
    return path.suffix.lower() in DEFAULT_SKIP_EXTS


def iter_files(root: Path) -> Iterable[Path]:
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in DEFAULT_SKIP_DIRS]
        base = Path(dirpath)
        for filename in filenames:
            path = base / filename
            if not should_skip(path, root):
                yield path


def search_repo(repo_name: str, root: Path, tokens: list[str]) -> list[Hit]:
    hits: list[Hit] = []
    token_patterns = {
        token: re.compile(rf"(?<![A-Za-z0-9_.]){re.escape(token)}(?![A-Za-z0-9_.])")
        for token in tokens
    }
    for path in iter_files(root):
        try:
            with path.open("r", encoding="utf-8", errors="ignore") as handle:
                for line_no, line in enumerate(handle, 1):
                    present = [token for token, pattern in token_patterns.items() if pattern.search(line)]
                    if not present:
                        continue
                    rel = str(path.relative_to(root)).replace("\\", "/")
                    text = line.strip()
                    for token in sorted(present):
                        hits.append(Hit(repo_name, token, rel, line_no, text))
        except OSError:
            continue
    return hits


def summarize(tokens: list[str], repos: list[tuple[str, Path]], hits: list[Hit]) -> list[dict[str, object]]:
    by_token_repo: dict[tuple[str, str], list[Hit]] = {}
    for hit in hits:
        by_token_repo.setdefault((hit.token, hit.repo), []).append(hit)

    rows: list[dict[str, object]] = []
    repo_names = [name for name, _ in repos]
    for token in tokens:
        row: dict[str, object] = {"token": token}
        total = 0
        present_all = True
        evidence_parts: list[str] = []
        for repo_name in repo_names:
            repo_hits = by_token_repo.get((token, repo_name), [])
            total += len(repo_hits)
            row[f"{repo_name}_hit_count"] = len(repo_hits)
            if not repo_hits:
                present_all = False
            for hit in repo_hits[:5]:
                evidence_parts.append(f"{repo_name}:{hit.path}:{hit.line}")
        row["present_in_all_repos"] = present_all
        row["hit_count"] = total
        row["evidence"] = "; ".join(evidence_parts)
        rows.append(row)
    return rows


def write_markdown(rows: list[dict[str, object]], repo_names: list[str]) -> None:
    headers = ["token", *[f"{name}_hit_count" for name in repo_names], "present_in_all_repos", "hit_count", "evidence"]
    print("| " + " | ".join(headers) + " |")
    print("| " + " | ".join("---" for _ in headers) + " |")
    for row in rows:
        values = [str(row.get(header, "")).replace("|", "\\|") for header in headers]
        print("| " + " | ".join(values) + " |")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", required=True, type=Path, help="Text file containing package names or tokens.")
    parser.add_argument("--repo", action="append", required=True, help="Repository path, optionally Name=Path. Repeatable.")
    parser.add_argument("--format", choices=["markdown", "csv", "json"], default="markdown")
    parser.add_argument("--only-hits", action="store_true", help="Only print tokens with at least one hit.")
    parser.add_argument("--only-all", action="store_true", help="Only print tokens present in all repos.")
    args = parser.parse_args()

    list_path = args.list.resolve()
    repos = [(name, path.resolve()) for name, path in map(parse_repo, args.repo)]
    missing = [str(path) for _, path in repos if not path.exists()]
    if missing:
        print(f"Missing repo path(s): {', '.join(missing)}", file=sys.stderr)
        return 2

    tokens = extract_tokens(list_path)
    all_hits: list[Hit] = []
    for repo_name, root in repos:
        all_hits.extend(search_repo(repo_name, root, tokens))
    rows = summarize(tokens, repos, all_hits)
    if args.only_hits:
        rows = [row for row in rows if int(row["hit_count"]) > 0]
    if args.only_all:
        rows = [row for row in rows if row["present_in_all_repos"]]

    repo_names = [name for name, _ in repos]
    if args.format == "json":
        print(json.dumps({"token_count": len(tokens), "rows": rows, "hits": [asdict(hit) for hit in all_hits]}, indent=2))
    elif args.format == "csv":
        headers = ["token", *[f"{name}_hit_count" for name in repo_names], "present_in_all_repos", "hit_count", "evidence"]
        writer = csv.DictWriter(sys.stdout, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    else:
        print(f"Matched {len(tokens)} tokens across {len(repos)} repos.")
        write_markdown(rows, repo_names)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
