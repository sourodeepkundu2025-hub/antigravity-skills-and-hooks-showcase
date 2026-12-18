#!/usr/bin/env python3
"""Patent-only Gemini API image generation wrapper with fail-closed journal exclusion.

Wraps `gemini-api image` with curated USPTO/IPO/VIT IDF-B patent presets,
zero-baked-text guardrails, reference chaining (`-i`, `--previous-interaction-id`),
offline `--dry-run` preview, secret redaction, atomic provenance manifests,
and a hard fail-closed guardrail blocking research papers, Q1 journals,
Overleaf manuscripts, arXiv preprints, LaTeX, and `q1-research-foundry` targets.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MANIFEST_SCHEMA_VERSION = "patent-image-manifest/1.0"
ALLOWED_TARGET_CLASS = "patent"

ALLOWED_MODELS = (
    "gemini-nano-banana-2.1",
    "gemini-3-pro-image",
    "gemini-3.1-flash-lite-image",
)
DEPRECATED_MODEL_PREFIXES = ("gemini-2.5", "gemini-2.0", "gemini-1.5", "gemini-1.0")
ALLOWED_ASPECT_RATIOS = ("16:9", "4:3", "3:2", "1:1", "3:4", "2:3", "9:16")
ALLOWED_IMAGE_SIZES = ("512", "1K", "2K", "4K")

# Fail-closed path tokens: ANY occurrence in --out or --manifest blocks execution.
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

# Fail-closed prompt/purpose intent regexes targeting academic publications.
FORBIDDEN_JOURNAL_INTENT_PATTERNS = (
    re.compile(r"\bq1[-_ ]?research[-_ ]?foundry\b", re.IGNORECASE),
    re.compile(r"\boverleaf\b", re.IGNORECASE),
    re.compile(r"\barxiv\b|\bbiorxiv\b|\bmedrxiv\b", re.IGNORECASE),
    re.compile(r"\bsubmission[-_ ]?paper\b", re.IGNORECASE),
    re.compile(r"\bjournal[-_ ]?sota\b", re.IGNORECASE),
    re.compile(
        r"\b(?:q1|academic|scientific|peer[- ]reviewed|research|conference)\s+"
        r"(?:journal|paper|manuscript|article|preprint|submission)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:journal|manuscript|latex|ieee|nature|springer|elsevier|frontiers|npj)\s+"
        r"(?:figure|fig\.?|paper|manuscript|submission|graphical\s+abstract)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bfor\s+(?:a|an|the|my|our)\s+(?:journal|paper|manuscript|preprint|article)\b",
        re.IGNORECASE,
    ),
)

SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"(?i)(?:GEMINI_API_KEY|GEMINI_ACCESS_TOKEN|api[_-]?key|access[_-]?token)\s*[:=]\s*\S+"),
    re.compile(r"(?i)Bearer\s+[A-Za-z0-9._~+/=-]{12,}"),
)

PRESETS: dict[str, dict[str, Any]] = {
    "diy-hardware-photo": {
        "category": "structure",
        "default_aspect_ratio": "16:9",
        "default_image_size": "2K",
        "default_model": "gemini-nano-banana-2.1",
        "style_prefix": (
            "Photorealistic studio industrial engineering photograph of an assembled physical "
            "patent embodiment prototype on a clean matte light-gray laboratory tabletop, "
            "even diffused softbox lighting, crisp optical and mechanical detail, sharp focus "
            "front-to-back, neutral pure background suitable for formal patent disclosure."
        ),
        "style_suffix": (
            "STRICT CONSTRAINTS: ZERO embedded text, ZERO letters, ZERO numbers, ZERO labels, "
            "ZERO leader lines, ZERO brand logos, ZERO watermarks. Leave clean outer margins "
            "so deterministic vector patent reference numerals can be overlaid programmatically."
        ),
    },
    "exploded-cad-assembly": {
        "category": "structure",
        "default_aspect_ratio": "16:9",
        "default_image_size": "2K",
        "default_model": "gemini-nano-banana-2.1",
        "style_prefix": (
            "Clean isometric exploded mechanical CAD assembly visualization on a pure solid "
            "white (#FFFFFF) studio background, vertically separated axial hardware subassemblies "
            "showing precise mating geometry, fasteners, optical lenses, rails, diffusers, and "
            "electronic driver modules with restrained matte engineering materials and subtle edge definition."
        ),
        "style_suffix": (
            "STRICT CONSTRAINTS: Pure #FFFFFF background, ZERO embedded text, ZERO letters, "
            "ZERO numbers, ZERO callout arrows, ZERO gibberish labels, ZERO watermarks. "
            "Maintain generous whitespace around each separated subassembly for clean vector leader lines."
        ),
    },
    "field-workflow-scene": {
        "category": "structure",
        "default_aspect_ratio": "16:9",
        "default_image_size": "2K",
        "default_model": "gemini-nano-banana-2.1",
        "style_prefix": (
            "Realistic documentary engineering photograph illustrating an authentic point-of-care "
            "or operational field embodiment scene on a clean, well-lit workbench, showing a trained "
            "operator interacting naturally with the portable hardware apparatus in a real-world "
            "resource-constrained environment with clear ergonomic and optical setup visibility."
        ),
        "style_suffix": (
            "STRICT CONSTRAINTS: ZERO readable gibberish text on screens or posters, ZERO watermarks, "
            "ZERO promotional overlays, ZERO embedded callout labels, ZERO identifiable real patient data."
        ),
    },
    "mobile-ui-embodiment": {
        "category": "structure",
        "default_aspect_ratio": "16:9",
        "default_image_size": "2K",
        "default_model": "gemini-3-pro-image",
        "style_prefix": (
            "Clean modern flat industrial-design mobile device frame and UI layout shell on a "
            "pure white (#FFFFFF) background showing high-contrast multi-panel interface zones, "
            "status gauge arcs, image viewport frames, and clean card grids for a patent software "
            "embodiment disclosure."
        ),
        "style_suffix": (
            "STRICT CONSTRAINTS: Keep all text regions blank or minimal icon-only placeholders so "
            "exact labels, measured metrics, and clinical decision-support disclaimers are rendered "
            "deterministically via programmatic typography; ZERO misspelled words, ZERO watermarks."
        ),
    },
    "patent-line-drawing": {
        "category": "mechanism",
        "default_aspect_ratio": "4:3",
        "default_image_size": "2K",
        "default_model": "gemini-3-pro-image",
        "style_prefix": (
            "Formal USPTO 37 CFR 1.84 and Indian Patent Office Rule 15 technical patent line drawing: "
            "strictly pure black (#000000) ink lines on pure white (#FFFFFF) background, crisp uniform "
            "engineering line weights, orthographic cross-section with standard 45-degree mechanical "
            "hatching for sectioned solids, clean ray-path or mechanical motion arrows."
        ),
        "style_suffix": (
            "STRICT CONSTRAINTS: Pure black-and-white monochrome ONLY — ZERO color, ZERO grayscale shading, "
            "ZERO photorealistic textures, ZERO drop shadows, ZERO baked-in text or garbled numerals. "
            "Leave clean white perimeter margins for deterministic exterior reference numerals (100-700)."
        ),
    },
}


class JournalExclusionError(RuntimeError):
    """Raised when a path, target class, or prompt violates the patent-only boundary."""


class PatentImageGenError(RuntimeError):
    """Raised on invalid CLI arguments, unsupported models, or runtime failures."""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def redact_secrets(text: str) -> str:
    cleaned = text
    for pattern in SECRET_PATTERNS:
        cleaned = pattern.sub("[REDACTED_SECRET]", cleaned)
    return cleaned


def atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".patent-img-",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_name = handle.name
            handle.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp_name, path)
    finally:
        if tmp_name and os.path.exists(tmp_name):
            os.unlink(tmp_name)


def read_image_dimensions(path: Path) -> tuple[int, int] | None:
    try:
        from PIL import Image  # type: ignore

        with Image.open(path) as img:
            return int(img.size[0]), int(img.size[1])
    except Exception:
        pass
    try:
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
    except OSError:
        return None
    return None


def check_journal_exclusion(
    *,
    target_class: str | None,
    paths: list[Path],
    texts: list[str],
) -> None:
    """Fail closed if target class, any output/manifest path, or prompt targets a journal/paper."""
    normalized_class = (target_class or "").strip().lower()
    if normalized_class != ALLOWED_TARGET_CLASS:
        raise JournalExclusionError(
            f"BLOCKED [JOURNAL_EXCLUSION_POLICY]: --target-class must be strictly 'patent' "
            f"(got {target_class!r}). Generative Gemini imagery is prohibited for research papers, "
            f"Q1 journals, Overleaf manuscripts, and q1-research-foundry; use "
            f"q1-research-foundry/skills/programmatic-vector-figures for 1:1 print-width vector figures."
        )

    for raw_path in paths:
        candidates = {
            str(raw_path).replace("\\", "/").lower(),
            str(raw_path.expanduser().resolve()).replace("\\", "/").lower(),
        }
        for candidate in candidates:
            for token in FORBIDDEN_JOURNAL_PATH_TOKENS:
                if token in candidate:
                    raise JournalExclusionError(
                        f"BLOCKED [JOURNAL_EXCLUSION_POLICY]: Path '{raw_path}' matched forbidden "
                        f"publication token '{token}'. Generative Gemini images are strictly "
                        f"prohibited in research paper, journal, Overleaf, LaTeX, arXiv, and "
                        f"q1-research-foundry folders; use programmatic-vector-figures instead."
                    )

    for text in texts:
        if not text:
            continue
        for pattern in FORBIDDEN_JOURNAL_INTENT_PATTERNS:
            match = pattern.search(text)
            if match:
                raise JournalExclusionError(
                    f"BLOCKED [JOURNAL_EXCLUSION_POLICY]: Prompt/metadata matched prohibited "
                    f"academic publication intent ({match.group(0)!r}). Patent Gemini Image Studio "
                    f"is restricted to patent disclosures only; use programmatic-vector-figures "
                    f"from frozen JSON traces for all journal and manuscript figures."
                )


def validate_model(model: str) -> str:
    clean = model.strip()
    lower = clean.lower()
    if any(lower.startswith(prefix) for prefix in DEPRECATED_MODEL_PREFIXES):
        raise PatentImageGenError(
            f"Deprecated Gemini model '{clean}' is not permitted. "
            f"Choose one of: {', '.join(ALLOWED_MODELS)}."
        )
    if clean not in ALLOWED_MODELS:
        raise PatentImageGenError(
            f"Unsupported image model '{clean}'. Allowed models: {', '.join(ALLOWED_MODELS)}."
        )
    return clean


def compose_prompt(
    preset_name: str,
    user_prompt: str,
    numeral_ids: list[str] | None = None,
) -> str:
    if preset_name not in PRESETS:
        raise PatentImageGenError(
            f"Unknown preset '{preset_name}'. Available presets: {', '.join(PRESETS)}."
        )
    body = " ".join(user_prompt.split()).strip()
    if not body:
        raise PatentImageGenError("Prompt must be non-empty.")
    preset = PRESETS[preset_name]
    parts = [preset["style_prefix"], f"SUBJECT SPECIFICATION: {body}", preset["style_suffix"]]
    if numeral_ids:
        parts.append(
            "POST-PROCESSING CALLOUT RESERVATION: Reserve uncluttered perimeter space for "
            f"programmatic overlay of patent reference numerals ({', '.join(numeral_ids)}); "
            "do NOT render the numbers as AI pixels."
        )
    return " ".join(parts)


def load_numeral_ids(numerals_json: Path | None, requested_ids: list[str] | None) -> list[str]:
    if not numerals_json:
        return list(requested_ids or [])
    if not numerals_json.is_file():
        raise PatentImageGenError(f"Reference numerals file not found: {numerals_json}")
    payload = json.loads(numerals_json.read_text(encoding="utf-8-sig"))
    available: set[str] = set()
    if isinstance(payload, dict):
        if isinstance(payload.get("numerals"), dict):
            available.update(str(k) for k in payload["numerals"].keys())
        elif isinstance(payload.get("numerals"), list):
            for item in payload["numerals"]:
                if isinstance(item, dict) and item.get("numeral") is not None:
                    available.add(str(item["numeral"]))
        else:
            for key, val in payload.items():
                if re.fullmatch(r"\d{2,4}[a-zA-Z]?", str(key)):
                    available.add(str(key))
                elif isinstance(val, dict):
                    for subk in val.keys():
                        if re.fullmatch(r"\d{2,4}[a-zA-Z]?", str(subk)):
                            available.add(str(subk))
    if requested_ids:
        missing = [nid for nid in requested_ids if available and nid not in available]
        if missing:
            raise PatentImageGenError(
                f"Requested numeral IDs not found in {numerals_json}: {', '.join(missing)}"
            )
        return list(requested_ids)
    return sorted(available)


def build_gemini_command(
    *,
    gemini_bin: str,
    composed_prompt: str,
    model: str,
    aspect_ratio: str,
    image_size: str,
    out_path: Path,
    inputs: list[Path],
    previous_interaction_id: str | None,
    dry_run: bool,
    extra_body: str | None,
) -> list[str]:
    cmd = [
        gemini_bin,
        "image",
        composed_prompt,
        "-m",
        model,
        "--aspect-ratio",
        aspect_ratio,
        "--image-size",
        image_size,
        "--out",
        str(out_path),
        "-o",
        "json",
        "--no-interactive",
    ]
    for ref in inputs:
        cmd.extend(["-i", str(ref)])
    if previous_interaction_id:
        cmd.extend(["--previous-interaction-id", previous_interaction_id])
    if extra_body:
        cmd.extend(["--body", extra_body])
    if dry_run:
        cmd.append("--dry-run")
    return cmd


def update_manifest(
    manifest_path: Path,
    record: dict[str, Any],
) -> dict[str, Any]:
    existing: dict[str, Any]
    if manifest_path.is_file():
        existing = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        if not isinstance(existing, dict):
            raise PatentImageGenError(f"Malformed manifest JSON object: {manifest_path}")
    else:
        existing = {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "target_class": ALLOWED_TARGET_CLASS,
            "journal_use_prohibited": True,
            "records": [],
        }

    existing["schema_version"] = MANIFEST_SCHEMA_VERSION
    existing["target_class"] = ALLOWED_TARGET_CLASS
    existing["journal_use_prohibited"] = True
    existing["updated_at_utc"] = utc_now()
    records = existing.setdefault("records", [])
    if not isinstance(records, list):
        raise PatentImageGenError(f"Manifest 'records' must be a list: {manifest_path}")

    replaced = False
    for idx, item in enumerate(records):
        if isinstance(item, dict) and item.get("figure_id") == record["figure_id"]:
            records[idx] = record
            replaced = True
            break
    if not replaced:
        records.append(record)

    atomic_write_json(manifest_path, existing)
    return existing


def run_generation(args: argparse.Namespace) -> dict[str, Any]:
    out_path = Path(args.out).expanduser()
    manifest_path = (
        Path(args.manifest).expanduser()
        if args.manifest
        else out_path.parent / "patent_image_manifest.json"
    )

    guard_paths = [out_path, manifest_path]
    guard_texts = [args.prompt or "", args.purpose or "", args.caption or ""]
    check_journal_exclusion(
        target_class=args.target_class,
        paths=guard_paths,
        texts=guard_texts,
    )

    if args.preset not in PRESETS:
        raise PatentImageGenError(
            f"Unknown preset '{args.preset}'. Choose from: {', '.join(PRESETS)}."
        )
    preset_cfg = PRESETS[args.preset]
    model = validate_model(args.model or preset_cfg["default_model"])
    aspect_ratio = args.aspect_ratio or preset_cfg["default_aspect_ratio"]
    if aspect_ratio not in ALLOWED_ASPECT_RATIOS:
        raise PatentImageGenError(
            f"Unsupported aspect ratio '{aspect_ratio}'. Allowed: {', '.join(ALLOWED_ASPECT_RATIOS)}."
        )
    image_size = args.image_size or preset_cfg["default_image_size"]
    if image_size not in ALLOWED_IMAGE_SIZES:
        raise PatentImageGenError(
            f"Unsupported image size '{image_size}'. Allowed: {', '.join(ALLOWED_IMAGE_SIZES)}."
        )

    input_paths: list[Path] = []
    input_records: list[dict[str, Any]] = []
    for raw_in in args.input or []:
        if raw_in.startswith("files/"):
            input_paths.append(Path(raw_in))
            input_records.append({"ref": raw_in, "kind": "gemini_file_uri", "sha256": None})
        else:
            p = Path(raw_in).expanduser().resolve()
            if not p.is_file():
                raise PatentImageGenError(f"Reference input file does not exist: {raw_in}")
            input_paths.append(p)
            input_records.append({"ref": p.as_posix(), "kind": "local_file", "sha256": sha256_file(p)})

    if args.body:
        try:
            json.loads(args.body)
        except json.JSONDecodeError as exc:
            raise PatentImageGenError(f"--body must be valid JSON: {exc}") from exc

    numeral_ids = load_numeral_ids(
        Path(args.numerals_json).expanduser() if args.numerals_json else None,
        args.numeral,
    )
    composed_prompt = compose_prompt(args.preset, args.prompt, numeral_ids)

    resolved_bin = args.gemini_bin or shutil.which("gemini-api") or "gemini-api"
    cmd = build_gemini_command(
        gemini_bin=resolved_bin,
        composed_prompt=composed_prompt,
        model=model,
        aspect_ratio=aspect_ratio,
        image_size=image_size,
        out_path=out_path.resolve(),
        inputs=input_paths,
        previous_interaction_id=args.previous_interaction_id,
        dry_run=args.dry_run,
        extra_body=args.body,
    )
    redacted_cmd = [redact_secrets(part) for part in cmd]

    response_id = None
    output_sha256 = None
    width_px = None
    height_px = None
    cli_invoked = False
    cli_preview = None

    if args.dry_run:
        if shutil.which(resolved_bin):
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            cli_invoked = True
            cli_preview = redact_secrets((proc.stdout or proc.stderr).strip())[:1200]
            if proc.returncode != 0:
                raise PatentImageGenError(
                    f"gemini-api --dry-run failed (exit {proc.returncode}): {cli_preview}"
                )
        else:
            cli_preview = (
                "Offline dry-run preview (gemini-api binary not on PATH; command and "
                "guardrails validated locally without network call)."
            )
    else:
        if not shutil.which(resolved_bin) and not Path(resolved_bin).is_file():
            raise PatentImageGenError(
                "gemini-api CLI binary not found on PATH. Install gemini-api-cli or run with "
                "--dry-run to emit an offline command and provenance manifest."
            )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        cli_invoked = True
        stdout_clean = redact_secrets(proc.stdout.strip())
        stderr_clean = redact_secrets(proc.stderr.strip())
        if proc.returncode != 0:
            raise PatentImageGenError(
                f"gemini-api image exited {proc.returncode}: {stderr_clean or stdout_clean}"
            )
        try:
            meta = json.loads(proc.stdout)
            if isinstance(meta, dict):
                response_id = meta.get("response_id") or meta.get("id")
                returned_path = meta.get("path")
                if returned_path and Path(returned_path).is_file():
                    out_path = Path(returned_path)
        except json.JSONDecodeError:
            pass
        if not out_path.is_file():
            raise PatentImageGenError(
                f"gemini-api image completed but expected output file is missing: {out_path}"
            )
        output_sha256 = sha256_file(out_path)
        dims = read_image_dimensions(out_path)
        if dims:
            width_px, height_px = dims

    display_out = out_path.resolve().as_posix()
    if args.project_root:
        try:
            display_out = out_path.resolve().relative_to(Path(args.project_root).expanduser().resolve()).as_posix()
        except ValueError:
            pass

    figure_id = args.figure_id or out_path.stem
    record = {
        "figure_id": figure_id,
        "target_class": ALLOWED_TARGET_CLASS,
        "journal_use_prohibited": True,
        "guardrail_status": "passed_patent_only",
        "preset": args.preset,
        "taxonomy_category": preset_cfg["category"],
        "model": model,
        "aspect_ratio": aspect_ratio,
        "image_size": image_size,
        "user_prompt": redact_secrets(args.prompt),
        "composed_prompt": redact_secrets(composed_prompt),
        "prompt_sha256": hashlib.sha256(composed_prompt.encode("utf-8")).hexdigest(),
        "purpose": args.purpose or f"patent {args.preset} embodiment visual",
        "caption": args.caption or "",
        "numeral_ids": numeral_ids,
        "input_references": input_records,
        "previous_interaction_id": args.previous_interaction_id,
        "response_id": response_id,
        "output_path": display_out,
        "output_sha256": output_sha256,
        "width_px": width_px,
        "height_px": height_px,
        "dry_run": bool(args.dry_run),
        "cli_invoked": cli_invoked,
        "command_preview": redacted_cmd,
        "generated_at_utc": utc_now(),
    }

    if not args.no_manifest:
        update_manifest(manifest_path, record)

    return {
        "status": "dry_run_ok" if args.dry_run else "generated",
        "manifest_path": None if args.no_manifest else manifest_path.resolve().as_posix(),
        "cli_preview": cli_preview,
        "record": record,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Generate patent-only embodiment visuals via `gemini-api image` with curated "
            "presets, provenance manifests, and a fail-closed journal-exclusion guardrail."
        )
    )
    parser.add_argument(
        "--target-class",
        required=True,
        help="Target document class. MUST be strictly 'patent'; any journal/paper value is blocked.",
    )
    parser.add_argument(
        "--preset",
        required=True,
        choices=sorted(PRESETS.keys()),
        help="Curated patent visual preset.",
    )
    parser.add_argument("--prompt", required=True, help="Concrete patent subject description.")
    parser.add_argument("--out", required=True, help="Output PNG/JPEG path inside a patent folder.")
    parser.add_argument("--figure-id", help="Stable patent figure ID (default: output file stem).")
    parser.add_argument("--purpose", help="Technical disclosure purpose for provenance manifest.")
    parser.add_argument("--caption", help="Planned figure caption (recorded in provenance manifest).")
    parser.add_argument("-m", "--model", help="Gemini image model (default from preset).")
    parser.add_argument(
        "--aspect-ratio",
        help=f"Aspect ratio ({', '.join(ALLOWED_ASPECT_RATIOS)}).",
    )
    parser.add_argument(
        "--image-size",
        help=f"Output image size ({', '.join(ALLOWED_IMAGE_SIZES)}; recommended 2K or 4K).",
    )
    parser.add_argument(
        "-i",
        "--input",
        action="append",
        help="Reference image path or files/<id> URI for visual consistency chaining (repeatable).",
    )
    parser.add_argument(
        "--previous-interaction-id",
        help="Previous Gemini interaction ID for multi-turn refinement.",
    )
    parser.add_argument("--body", help="Optional raw JSON payload merged via gemini-api --body.")
    parser.add_argument("--numerals-json", help="Path to canonical reference_numerals.json.")
    parser.add_argument(
        "--numeral",
        action="append",
        help="Specific patent reference numeral IDs reserved for vector overlay (repeatable).",
    )
    parser.add_argument(
        "--manifest",
        help="Path to provenance JSON manifest (default: <out_dir>/patent_image_manifest.json).",
    )
    parser.add_argument("--project-root", help="Optional patent project root for relative output_path.")
    parser.add_argument("--gemini-bin", help="Explicit path to gemini-api executable.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate guardrails and emit redacted CLI command + provenance entry offline.",
    )
    parser.add_argument(
        "--no-manifest",
        action="store_true",
        help="Skip writing the provenance manifest file.",
    )
    parser.add_argument("--json", action="store_true", help="Print structured JSON summary.")
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = run_generation(args)
        if args.json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            rec = result["record"]
            print(
                f"[{result['status'].upper()}] {rec['figure_id']} "
                f"(preset={rec['preset']}, model={rec['model']}, size={rec['image_size']}, "
                f"ar={rec['aspect_ratio']}) -> {rec['output_path']}"
            )
            if result["manifest_path"]:
                print(f"  manifest: {result['manifest_path']}")
            if result["cli_preview"]:
                print(f"  preview:  {result['cli_preview']}")
        return 0
    except JournalExclusionError as exc:
        print(str(exc), file=sys.stderr)
        return 3
    except PatentImageGenError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"[ERROR] Unexpected failure: {redact_secrets(str(exc))}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
