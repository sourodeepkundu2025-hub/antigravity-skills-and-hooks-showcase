#!/usr/bin/env python3
"""Deterministic patent figure auditor for patent-gemini-image-studio.

Enforces:
1. Resolution >= 1000x600 px and sane aspect ratio <= 4.0.
2. Zero exact SHA-256 duplicates and perceptual dHash near-duplicate governance.
3. `figure_registry.json` schema compliance (`patent-team-orchestrator` contract).
4. Zero journal-target leakage across figure paths, registries, manifests, and
   optional sibling journal/manuscript directories.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import hashlib
import json
import os
import re
import struct
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_MIN_WIDTH = 1000
DEFAULT_MIN_HEIGHT = 600
DEFAULT_MAX_ASPECT_RATIO = 4.0
DEFAULT_DHASH_THRESHOLD = 6

ALLOWED_CATEGORIES = {"structure", "mechanism", "result", "audit"}
TAXONOMY_MINIMUMS = {
    "structure": 2,
    "mechanism": 1,
    "result": 2,
    "audit": 1,
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}

FORBIDDEN_JOURNAL_PATH_TOKENS = (
    "q1-research-foundry",
    "q1_research_foundry",
    "research-foundry",
    "research_foundry",
    "submission_paper",
    "submission-paper",
    "journal_sota",
    "journal-sota",
    "overleaf",
    "manuscript",
    "journal",
    "arxiv",
    "biorxiv",
    "medrxiv",
    "latex",
    "tikz_src",
    "preprint",
    "paper",
)

PROSE_LEAKAGE_PATTERNS = (
    (r"\bAI[- ]generated\b", "AI-generated label"),
    (r"\bCodex\b", "agent/tool name"),
    (r"[A-Za-z]:\\Users\\", "local Windows path"),
    (r"file://", "file URI"),
    (r"\.ipynb\b", "notebook filename"),
    (r"\.csv\b", "CSV filename"),
)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".patent-audit-",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_name = handle.name
            handle.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp_name, path)
    finally:
        if tmp_name and os.path.exists(tmp_name):
            os.unlink(tmp_name)


def read_image_dimensions(path: Path) -> tuple[int, int]:
    try:
        from PIL import Image  # type: ignore

        with Image.open(path) as img:
            return int(img.size[0]), int(img.size[1])
    except ImportError:
        pass
    data = path.read_bytes()
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        w, h = struct.unpack(">II", data[16:24])
        return int(w), int(h)
    if len(data) >= 4 and data[:2] == b"\xff\xd8":
        idx = 2
        while idx + 9 < len(data):
            if data[idx] != 0xFF:
                idx += 1
                continue
            marker = data[idx + 1]
            idx += 2
            if marker in (0xD8, 0xD9):
                continue
            if idx + 2 > len(data):
                break
            seg_len = struct.unpack(">H", data[idx : idx + 2])[0]
            if marker in (0xC0, 0xC1, 0xC2) and idx + 7 < len(data):
                h, w = struct.unpack(">HH", data[idx + 3 : idx + 7])
                return int(w), int(h)
            idx += seg_len
    raise ValueError(f"Unsupported or unreadable image format: {path}")


def compute_dhash(path: Path) -> int | None:
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return None
    with Image.open(path) as img:
        pixels = list(img.convert("L").resize((9, 8)).tobytes())
    value = 0
    for row in range(8):
        offset = row * 9
        for col in range(8):
            value = (value << 1) | int(pixels[offset + col] > pixels[offset + col + 1])
    return value


def hamming_distance(left: int, right: int) -> int:
    diff = left ^ right
    if hasattr(diff, "bit_count"):
        return diff.bit_count()
    return bin(diff).count("1")


def find_forbidden_journal_tokens(path_value: str | Path) -> list[str]:
    candidates = {str(path_value).replace("\\", "/").lower()}
    try:
        candidates.add(str(Path(path_value).expanduser().resolve()).replace("\\", "/").lower())
    except OSError:
        pass
    hits = sorted(
        {token for candidate in candidates for token in FORBIDDEN_JOURNAL_PATH_TOKENS if token in candidate}
    )
    return hits


def is_missing(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def list_records(payload: Any, keys: tuple[str, ...]) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in keys:
            val = payload.get(key)
            if isinstance(val, list):
                return [item for item in val if isinstance(item, dict)]
    return []


def resolve_asset_path(raw_rel: str, project_root: Path | None, registry_path: Path | None) -> Path:
    candidate = Path(raw_rel)
    if candidate.is_absolute():
        return candidate.resolve()
    bases: list[Path] = []
    if project_root is not None:
        bases.append(project_root.resolve())
    if registry_path is not None:
        bases.append(registry_path.parent.resolve())
        bases.append(registry_path.parent.parent.resolve())
    for base in bases:
        probe = (base / raw_rel.replace("\\", "/")).resolve()
        if probe.is_file():
            return probe
    default_base = bases[0] if bases else Path.cwd()
    return (default_base / raw_rel.replace("\\", "/")).resolve()


def audit_patent_figures(
    *,
    registry_path: Path | None = None,
    figures_dir: Path | None = None,
    project_root: Path | None = None,
    manifest_path: Path | None = None,
    scan_journal_dirs: list[Path] | None = None,
    min_width: int = DEFAULT_MIN_WIDTH,
    min_height: int = DEFAULT_MIN_HEIGHT,
    max_aspect_ratio: float = DEFAULT_MAX_ASPECT_RATIO,
    require_taxonomy_minimums: bool = False,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    audited_figures: list[dict[str, Any]] = []
    patent_asset_hashes: dict[str, str] = {}
    perceptual_entries: list[tuple[str, int, set[str], str]] = []

    if registry_path is None and figures_dir is None and manifest_path is None:
        errors.append("At least one of --registry, --figures-dir, or --manifest must be provided")

    # 1. Check top-level patent paths for journal-target leakage.
    for label, p in (
        ("registry_path", registry_path),
        ("figures_dir", figures_dir),
        ("manifest_path", manifest_path),
    ):
        if p is not None:
            hits = find_forbidden_journal_tokens(p)
            if hits:
                errors.append(
                    f"journal-target leakage in {label} '{p}': forbidden token(s) {', '.join(hits)}"
                )

    # 2. Audit figure_registry.json schema, resolution, dedup, and prose hygiene.
    seen_registry_paths: set[Path] = set()
    category_counts: dict[str, int] = {}
    if registry_path is not None:
        if not registry_path.is_file():
            errors.append(f"figure registry not found: {registry_path}")
        else:
            try:
                reg_payload = json.loads(registry_path.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"invalid figure_registry.json: {exc}")
                reg_payload = {}
            records = list_records(reg_payload, ("figures", "records"))
            if not records:
                errors.append("figure_registry.json contains zero figure records")

            seen_ids: set[str] = set()
            seen_captions: set[str] = set()

            for idx, fig in enumerate(records, start=1):
                fig_id = str(fig.get("id") or f"record-{idx}")
                if fig_id in seen_ids:
                    errors.append(f"duplicate figure ID: {fig_id}")
                seen_ids.add(fig_id)

                for required_field in ("id", "category", "purpose", "asset_path", "caption", "claim_ids", "qa_status"):
                    if is_missing(fig.get(required_field)):
                        errors.append(f"figure {fig_id} missing required field '{required_field}'")

                category = str(fig.get("category") or "")
                if category and category not in ALLOWED_CATEGORIES:
                    errors.append(
                        f"figure {fig_id} has invalid category '{category}' "
                        f"(allowed: {', '.join(sorted(ALLOWED_CATEGORIES))})"
                    )
                elif category:
                    category_counts[category] = category_counts.get(category, 0) + 1

                if fig.get("qa_status") != "passed":
                    errors.append(f"figure {fig_id} qa_status must be 'passed' (got {fig.get('qa_status')!r})")

                caption = str(fig.get("caption") or "").strip()
                if caption:
                    if caption in seen_captions:
                        errors.append(f"duplicate figure caption on {fig_id}: {caption[:80]}")
                    seen_captions.add(caption)

                for field_name in ("caption", "purpose"):
                    field_text = str(fig.get(field_name) or "")
                    for rx, desc in PROSE_LEAKAGE_PATTERNS:
                        if re.search(rx, field_text, flags=re.IGNORECASE):
                            errors.append(f"figure {fig_id} {field_name} contains leaked {desc}")

                if category == "result" and is_missing(fig.get("result_ids")):
                    errors.append(f"result figure {fig_id} must declare non-empty result_ids")

                related_ids = set(str(x) for x in (fig.get("related_figure_ids") or []))
                rationale = str(fig.get("distinct_rationale") or fig.get("distinct_view_rationale") or "").strip()
                if related_ids and len(rationale) < 30:
                    errors.append(
                        f"related figure {fig_id} requires distinct_rationale >= 30 chars"
                    )

                asset_rel = fig.get("asset_path")
                if not asset_rel:
                    continue
                asset_hits = find_forbidden_journal_tokens(str(asset_rel))
                if asset_hits:
                    errors.append(
                        f"figure {fig_id} asset_path '{asset_rel}' leaks forbidden journal token(s): "
                        f"{', '.join(asset_hits)}"
                    )

                asset_file = resolve_asset_path(str(asset_rel), project_root, registry_path)
                if not asset_file.is_file():
                    errors.append(f"figure {fig_id} asset missing on disk: {asset_rel}")
                    continue
                seen_registry_paths.add(asset_file)

                file_hits = find_forbidden_journal_tokens(asset_file)
                if file_hits:
                    errors.append(
                        f"figure {fig_id} resolved path '{asset_file}' leaks forbidden journal token(s): "
                        f"{', '.join(file_hits)}"
                    )

                digest = sha256_file(asset_file)
                if fig.get("sha256") and str(fig["sha256"]).lower() != digest.lower():
                    errors.append(
                        f"figure {fig_id} sha256 mismatch: registry={fig['sha256']} actual={digest}"
                    )
                if digest in patent_asset_hashes:
                    errors.append(
                        f"exact duplicate SHA-256 figures: {patent_asset_hashes[digest]} and {fig_id}"
                    )
                else:
                    patent_asset_hashes[digest] = fig_id

                try:
                    w, h = read_image_dimensions(asset_file)
                except Exception as exc:
                    errors.append(f"figure {fig_id} unreadable image: {exc}")
                    continue

                if fig.get("width_px") is not None and int(fig["width_px"]) != w:
                    errors.append(f"figure {fig_id} width_px mismatch: registry={fig['width_px']} actual={w}")
                if fig.get("height_px") is not None and int(fig["height_px"]) != h:
                    errors.append(f"figure {fig_id} height_px mismatch: registry={fig['height_px']} actual={h}")

                if w < min_width or h < min_height:
                    errors.append(
                        f"figure {fig_id} resolution {w}x{h} below minimum {min_width}x{min_height}"
                    )
                ar = max(w / max(h, 1), h / max(w, 1))
                if ar > max_aspect_ratio:
                    errors.append(
                        f"figure {fig_id} aspect ratio {ar:.2f} exceeds maximum {max_aspect_ratio:.2f}"
                    )

                dhash = compute_dhash(asset_file)
                if dhash is not None:
                    perceptual_entries.append((fig_id, dhash, related_ids, rationale))

                audited_figures.append(
                    {
                        "id": fig_id,
                        "source": "registry",
                        "category": category,
                        "asset_path": str(asset_rel),
                        "width_px": w,
                        "height_px": h,
                        "aspect_ratio": round(ar, 3),
                        "sha256": digest,
                    }
                )

            if require_taxonomy_minimums:
                for cat, minimum in TAXONOMY_MINIMUMS.items():
                    if category_counts.get(cat, 0) < minimum:
                        errors.append(
                            f"taxonomy category '{cat}' count {category_counts.get(cat, 0)} below minimum {minimum}"
                        )

    # 3. Audit standalone/unregistered images inside figures_dir.
    if figures_dir is not None:
        if not figures_dir.is_dir():
            errors.append(f"figures directory not found: {figures_dir}")
        else:
            for img_path in sorted(figures_dir.rglob("*")):
                if not img_path.is_file() or img_path.suffix.lower() not in IMAGE_EXTENSIONS:
                    continue
                resolved = img_path.resolve()
                if resolved in seen_registry_paths:
                    continue
                fig_id = img_path.relative_to(figures_dir).as_posix()
                hits = find_forbidden_journal_tokens(resolved)
                if hits:
                    errors.append(
                        f"image '{fig_id}' path leaks forbidden journal token(s): {', '.join(hits)}"
                    )
                digest = sha256_file(resolved)
                if digest in patent_asset_hashes:
                    errors.append(
                        f"exact duplicate SHA-256 images: {patent_asset_hashes[digest]} and {fig_id}"
                    )
                else:
                    patent_asset_hashes[digest] = fig_id
                try:
                    w, h = read_image_dimensions(resolved)
                except Exception as exc:
                    errors.append(f"image '{fig_id}' unreadable: {exc}")
                    continue
                if w < min_width or h < min_height:
                    errors.append(
                        f"image '{fig_id}' resolution {w}x{h} below minimum {min_width}x{min_height}"
                    )
                ar = max(w / max(h, 1), h / max(w, 1))
                if ar > max_aspect_ratio:
                    errors.append(
                        f"image '{fig_id}' aspect ratio {ar:.2f} exceeds maximum {max_aspect_ratio:.2f}"
                    )
                dhash = compute_dhash(resolved)
                if dhash is not None:
                    perceptual_entries.append((fig_id, dhash, set(), ""))
                audited_figures.append(
                    {
                        "id": fig_id,
                        "source": "directory",
                        "category": None,
                        "asset_path": fig_id,
                        "width_px": w,
                        "height_px": h,
                        "aspect_ratio": round(ar, 3),
                        "sha256": digest,
                    }
                )

    # 4. Perceptual near-duplicate check (dHash Hamming <= 6 without distinct_rationale).
    for idx, (left_id, left_hash, left_rel, left_rat) in enumerate(perceptual_entries):
        for right_id, right_hash, right_rel, right_rat in perceptual_entries[idx + 1 :]:
            dist = hamming_distance(left_hash, right_hash)
            if dist > DEFAULT_DHASH_THRESHOLD:
                continue
            declared = (right_id in left_rel) or (left_id in right_rel)
            rationale_ok = max(len(left_rat), len(right_rat)) >= 30
            if not (declared and rationale_ok):
                errors.append(
                    f"near-duplicate figures {left_id} and {right_id} (dHash distance {dist}) "
                    "lack declared related_figure_ids and >=30-char distinct_rationale"
                )

    # 5. Audit Gemini provenance manifest for patent-only compliance and hash integrity.
    manifest_hashes: dict[str, str] = {}
    if manifest_path is not None:
        if not manifest_path.is_file():
            errors.append(f"provenance manifest not found: {manifest_path}")
        else:
            try:
                man = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"invalid provenance manifest JSON: {exc}")
                man = {}
            if man.get("target_class") != "patent":
                errors.append(
                    f"manifest target_class must be 'patent' (got {man.get('target_class')!r})"
                )
            if man.get("journal_use_prohibited") is not True:
                errors.append("manifest must explicitly set journal_use_prohibited: true")
            for entry in list_records(man, ("records", "figures")):
                fid = str(entry.get("figure_id") or "unknown")
                if entry.get("target_class") != "patent":
                    errors.append(f"manifest entry {fid} target_class is not 'patent'")
                if entry.get("journal_use_prohibited") is not True:
                    errors.append(f"manifest entry {fid} missing journal_use_prohibited=true")
                out_p = str(entry.get("output_path") or "")
                hits = find_forbidden_journal_tokens(out_p)
                if hits:
                    errors.append(
                        f"manifest entry {fid} output_path '{out_p}' leaks journal token(s): {', '.join(hits)}"
                    )
                sha = entry.get("output_sha256")
                if isinstance(sha, str) and len(sha) == 64:
                    manifest_hashes[sha.lower()] = fid

    # 6. Cross-directory journal leakage scan: ensure ZERO generative patent images entered journal dirs.
    watched_hashes = {**{h.lower(): fid for h, fid in patent_asset_hashes.items()}, **manifest_hashes}
    for jdir in scan_journal_dirs or []:
        if not jdir.exists():
            warnings.append(f"scan-journal-dir does not exist (skipped): {jdir}")
            continue
        for candidate in sorted(jdir.rglob("*")):
            if not candidate.is_file() or candidate.suffix.lower() not in IMAGE_EXTENSIONS:
                continue
            c_hash = sha256_file(candidate).lower()
            if c_hash in watched_hashes:
                errors.append(
                    f"CRITICAL JOURNAL LEAKAGE: Patent generative asset '{watched_hashes[c_hash]}' "
                    f"(SHA-256 {c_hash[:12]}...) found inside journal directory at '{candidate}'"
                )

    status = "passed" if not errors else "failed"
    return {
        "status": status,
        "audited_at_utc": utc_now(),
        "thresholds": {
            "min_width_px": min_width,
            "min_height_px": min_height,
            "max_aspect_ratio": max_aspect_ratio,
            "dhash_threshold": DEFAULT_DHASH_THRESHOLD,
        },
        "summary": {
            "figures_audited": len(audited_figures),
            "unique_sha256_count": len(patent_asset_hashes),
            "category_counts": category_counts,
            "error_count": len(errors),
            "warning_count": len(warnings),
        },
        "errors": sorted(set(errors)),
        "warnings": sorted(set(warnings)),
        "figures": audited_figures,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Audit patent figures for >=1000x600 resolution, zero SHA-256 duplicates, "
            "figure_registry.json compliance, and zero journal-target leakage."
        )
    )
    parser.add_argument("--registry", type=Path, help="Path to figure_registry.json.")
    parser.add_argument("--figures-dir", type=Path, help="Directory of patent figures to audit.")
    parser.add_argument("--project-root", type=Path, help="Patent project root for relative asset paths.")
    parser.add_argument("--manifest", type=Path, help="Path to patent_image_manifest.json / repro manifest.")
    parser.add_argument(
        "--scan-journal-dir",
        type=Path,
        action="append",
        help="Optional sibling journal/paper directory to verify zero generative patent image leakage.",
    )
    parser.add_argument("--min-width", type=int, default=DEFAULT_MIN_WIDTH)
    parser.add_argument("--min-height", type=int, default=DEFAULT_MIN_HEIGHT)
    parser.add_argument("--max-aspect-ratio", type=float, default=DEFAULT_MAX_ASPECT_RATIO)
    parser.add_argument(
        "--require-taxonomy-minimums",
        action="store_true",
        help="Require structure>=2, mechanism>=1, result>=2, audit>=1.",
    )
    parser.add_argument("--out", type=Path, help="Write JSON audit report atomically to this path.")
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    report = audit_patent_figures(
        registry_path=args.registry,
        figures_dir=args.figures_dir,
        project_root=args.project_root,
        manifest_path=args.manifest,
        scan_journal_dirs=args.scan_journal_dir,
        min_width=args.min_width,
        min_height=args.min_height,
        max_aspect_ratio=args.max_aspect_ratio,
        require_taxonomy_minimums=args.require_taxonomy_minimums,
    )
    if args.out:
        atomic_write_json(args.out, report)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
