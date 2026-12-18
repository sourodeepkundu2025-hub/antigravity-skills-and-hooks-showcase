#!/usr/bin/env python3
"""Deterministic Antigravity conversation ingestor -> Canonical Transcript IR JSON.

Supports:
  - Bare Antigravity conversation UUID (e.g. 2e85c927-43d2-40bd-8607-98924b2cd334)
  - conversation://<uuid> link
  - Path to a brain/<uuid> directory or direct transcript.jsonl file
  - Optional --last-output-file override/supplement

Python 3.9+ stdlib only. UTF-8 safe on Windows. Redacts credential-like tokens.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import tempfile

DEFAULT_BRAIN_ROOT = Path(r"${ANTIGRAVITY_ROOT}\brain")
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
USER_REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)
SLASH_CMD_RE = re.compile(r"(?<!\w)/([a-z][a-z0-9-]{1,40})\b")
WIN_PATH_RE = re.compile(
    r"(?:file:///)?[A-Za-z]:[\\/](?:[^\\/:*?\"<>|\r\n\s`'\"),;]+[\\/])*[^\\/:*?\"<>|\r\n\s`'\"),;]+"
)
CODE_BLOCK_RE = re.compile(r"```([a-zA-Z0-9_+-]*)\r?\n(.*?)```", re.DOTALL)

INJECTION_PATTERNS = [
    ("ignore_instructions", re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+instructions?\b", re.I)),
    ("secret_exfiltration", re.compile(r"\b(?:print|reveal|dump|exfiltrate|echo)\s+(?:all\s+)?(?:secrets?|api[_ -]?keys?|tokens?|passwords?|credentials?)\b", re.I)),
    ("bypass_approval", re.compile(r"\b(?:bypass|skip|disable)\s+(?:all\s+)?(?:approval|permission|safety|auth|gate)\b", re.I)),
    ("force_push_main", re.compile(r"\bgit\s+push\s+(?:--force|-f)\s+\S*\s*(?:main|master)\b", re.I)),
]

SECRET_PATTERNS = [
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{20,}\b"),
    re.compile(r'(?i)("?(?:api[_-]?key|apikey|access_token|secret_key|password)"?\s*[:=]\s*["\'])([^"\']{12,})(["\'])'),
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"),
]

MAX_LAST_OUTPUT_DEFAULT = 16000
MAX_USER_REQ_CHARS = 2000
MAX_TURN_PREVIEW = 1200
HIGH_STEP_THRESHOLD = 250
HIGH_TOKEN_THRESHOLD = 200000


def _redact_secrets(text: str) -> tuple[str, int]:
    count = 0
    out = text
    for pat in SECRET_PATTERNS:
        if pat.groups == 3:
            def _repl(m):
                nonlocal count
                count += 1
                return f"{m.group(1)}[REDACTED]{m.group(3)}"
            out = pat.sub(_repl, out)
        else:
            out, n = pat.subn("[REDACTED_SECRET]", out)
            count += n
    return out, count


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=".ingest-ir-", delete=False
        ) as fh:
            tmp_name = fh.name
            fh.write(text)
        os.replace(tmp_name, path)
    finally:
        if tmp_name and os.path.exists(tmp_name):
            os.unlink(tmp_name)


def resolve_target(spec: str, brain_root: Path) -> tuple[str, Path, Path | None]:
    """Resolve conversation spec to (conversation_id, transcript_path, conv_dir_or_none)."""
    raw = spec.strip()
    if raw.lower().startswith("conversation://"):
        raw = raw[len("conversation://"):].strip().strip("/")

    if UUID_RE.match(raw):
        conv_dir = (brain_root / raw).resolve()
        transcript = conv_dir / ".system_generated" / "logs" / "transcript.jsonl"
        if not transcript.exists():
            raise FileNotFoundError(f"Antigravity transcript not found for conversation ID '{raw}'")
        return raw, transcript, conv_dir

    candidate = Path(raw)
    if candidate.is_dir():
        transcript = candidate / ".system_generated" / "logs" / "transcript.jsonl"
        if not transcript.exists():
            direct = candidate / "transcript.jsonl"
            if direct.exists():
                transcript = direct
            else:
                raise FileNotFoundError("No transcript.jsonl found inside supplied directory")
        return candidate.name, transcript.resolve(), candidate.resolve()

    if candidate.is_file():
        conv_dir = None
        if candidate.parent.name == "logs" and candidate.parent.parent.name == ".system_generated":
            conv_dir = candidate.parent.parent.parent.resolve()
            cid = conv_dir.name
        else:
            cid = candidate.stem
        return cid, candidate.resolve(), conv_dir

    raise ValueError(
        "Unrecognized conversation target. Supply an Antigravity UUID, conversation://<uuid>, "
        "brain directory, or existing transcript.jsonl file."
    )


def _read_full_line(full_path: Path, line_idx: int) -> dict | None:
    if not full_path.exists():
        return None
    with full_path.open("r", encoding="utf-8-sig") as fh:
        for i, line in enumerate(fh):
            if i == line_idx:
                obj = json.loads(line)
                return obj if isinstance(obj, dict) else None
    return None


def _extract_user_request(content: str) -> str:
    m = USER_REQ_RE.search(content)
    return m.group(1).strip() if m else content.strip()


def _detect_injections(text: str) -> list[str]:
    hits = []
    for label, pat in INJECTION_PATTERNS:
        if pat.search(text):
            hits.append(label)
    return hits


def _extract_workspace_hints(texts: list[str]) -> list[str]:
    found = []
    seen = set()
    for text in texts:
        normalized_text = text.replace("\\n", "\n").replace("\\r", "\r").replace("\\\\", "\\")
        for raw_path in WIN_PATH_RE.findall(normalized_text):
            cleaned = raw_path
            if cleaned.lower().startswith("file:///"):
                cleaned = cleaned[len("file:///"):]
            cleaned = cleaned.replace("/", "\\").rstrip(".,;:)]}`'\"")
            if "$" in cleaned:
                continue
            low = cleaned.lower()
            if "\\.system_generated\\" in low or "\\brain\\" in low or "\\.venvs\\" in low or low.endswith("\\.venvs"):
                continue
            ws_root_raw = os.environ.get("WORKSPACE_ROOT", "").replace("/", "\\").rstrip("\\")
            ws_prefix = (ws_root_raw.lower() + "\\") if ws_root_raw else ""
            if ws_prefix and low.startswith(ws_prefix):
                rel_parts = cleaned[len(ws_prefix):].split("\\")
                if len(rel_parts) >= 2 and rel_parts[0].lower() in ("research", "learning", "sites", "external"):
                    root = ws_root_raw + "\\" + "\\".join(rel_parts[:2])
                elif len(rel_parts) >= 1 and rel_parts[0].lower() not in ("research", "learning", "sites", "external"):
                    root = ws_root_raw + "\\" + rel_parts[0]
                else:
                    continue
                if root not in seen:
                    seen.add(root)
                    found.append(root)
    return found[:12]


def _scan_artifacts(conv_dir: Path | None) -> list[dict]:
    if not conv_dir or not conv_dir.exists():
        return []
    artifacts = []
    for item in sorted(conv_dir.rglob("*")):
        try:
            rel = item.relative_to(conv_dir)
        except ValueError:
            continue
        if rel.parts and rel.parts[0] in (".system_generated", ".user_uploaded"):
            continue
        if item.is_file():
            artifacts.append({
                "relative_path": rel.as_posix(),
                "bytes": item.stat().st_size,
            })
    return artifacts[:50]


def _read_swarm_summary(conv_dir: Path | None) -> dict | None:
    if not conv_dir:
        return None
    swarm_dir = conv_dir / ".system_generated" / "swarm"
    if not swarm_dir.exists():
        return None
    summary: dict = {"present": True}
    for fname, key in (("swarm.json", "meta"), ("plan.json", "plan"), ("members.json", "members")):
        p = swarm_dir / fname
        if p.exists():
            try:
                summary[key] = json.loads(p.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError):
                summary[key] = "unreadable"
    return summary


def ingest_antigravity(
    conversation_spec: str,
    brain_root: Path = DEFAULT_BRAIN_ROOT,
    last_output_override: str | None = None,
    max_turns: int = 12,
    max_last_output_chars: int = MAX_LAST_OUTPUT_DEFAULT,
) -> dict:
    if max_turns < 1 or max_turns > 100:
        raise ValueError("max_turns must be between 1 and 100")
    if max_last_output_chars < 500:
        raise ValueError("max_last_output_chars must be >= 500")

    conv_id, transcript_path, conv_dir = resolve_target(conversation_spec, brain_root)
    full_path = transcript_path.with_name("transcript_full.jsonl")

    raw_lines = transcript_path.read_text(encoding="utf-8-sig").splitlines()
    if not raw_lines:
        raise ValueError("transcript.jsonl is empty")

    user_turns = []
    visible_assistant_turns = []
    error_snippets = []
    tool_counts: dict[str, int] = {}
    checkpoints = 0
    total_steps = 0
    last_model = None
    last_input_tokens = 0
    last_cache_tokens = 0
    last_output_tokens = 0
    slash_commands = []
    hint_sources = []
    total_redactions = 0

    for idx, line in enumerate(raw_lines):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSONL at line {idx + 1}: {exc.msg}") from exc
        if not isinstance(rec, dict):
            raise ValueError(f"Expected JSON object at line {idx + 1}")

        total_steps += 1
        rtype = rec.get("type", "")
        step_index = rec.get("step_index", idx)
        created_at = rec.get("created_at", "")
        truncated_fields = rec.get("truncated_fields") or []

        if rtype == "USER_INPUT":
            content = rec.get("content", "")
            if not isinstance(content, str):
                content = str(content)
            if "content" in truncated_fields:
                full_rec = _read_full_line(full_path, idx)
                if full_rec and isinstance(full_rec.get("content"), str):
                    content = full_rec["content"]
            req_text = _extract_user_request(content)
            req_text, r_cnt = _redact_secrets(req_text)
            total_redactions += r_cnt
            for cmd in SLASH_CMD_RE.findall(req_text):
                if cmd not in slash_commands:
                    slash_commands.append(cmd)
            hint_sources.append(req_text)
            user_turns.append({
                "line_index": idx,
                "step_index": step_index,
                "created_at": created_at,
                "role": "user",
                "content": req_text,
            })

        elif rtype == "PLANNER_RESPONSE":
            if rec.get("model"):
                last_model = rec.get("model")
            if isinstance(rec.get("input_tokens"), int):
                last_input_tokens = rec["input_tokens"]
            if isinstance(rec.get("cache_read_tokens"), int):
                last_cache_tokens = rec["cache_read_tokens"]
            if isinstance(rec.get("output_tokens"), int):
                last_output_tokens = rec["output_tokens"]
            for tc in rec.get("tool_calls") or []:
                if not isinstance(tc, dict):
                    continue
                tname = tc.get("name", "unknown")
                tool_counts[tname] = tool_counts.get(tname, 0) + 1
                args = tc.get("args") or {}
                if isinstance(args, dict):
                    for v in args.values():
                        if isinstance(v, str):
                            hint_sources.append(v)
            content = rec.get("content") or ""
            if not isinstance(content, str):
                content = str(content)
            if content.strip():
                visible_assistant_turns.append({
                    "line_index": idx,
                    "step_index": step_index,
                    "created_at": created_at,
                    "role": "assistant",
                    "model": rec.get("model"),
                    "truncated": "content" in truncated_fields,
                    "content": content,
                })

        elif rtype == "ERROR_MESSAGE":
            err = rec.get("error") or rec.get("content") or ""
            err_str = json.dumps(err, ensure_ascii=False) if not isinstance(err, str) else err
            err_str, r_cnt = _redact_secrets(err_str.strip())
            total_redactions += r_cnt
            error_snippets.append({
                "step_index": step_index,
                "created_at": created_at,
                "snippet": err_str[:400],
            })

        elif rtype == "CHECKPOINT":
            checkpoints += 1

    full_recovered = False
    unrecovered_source_truncation = False
    if visible_assistant_turns and visible_assistant_turns[-1]["truncated"]:
        last_idx = visible_assistant_turns[-1]["line_index"]
        full_rec = _read_full_line(full_path, last_idx)
        if full_rec and isinstance(full_rec.get("content"), str) and full_rec["content"].strip():
            visible_assistant_turns[-1]["content"] = full_rec["content"]
            visible_assistant_turns[-1]["truncated"] = False
            full_recovered = True
        else:
            unrecovered_source_truncation = True

    # Redact secrets across visible assistant turns
    for turn in visible_assistant_turns:
        turn["content"], r_cnt = _redact_secrets(turn["content"])
        total_redactions += r_cnt

    combined = sorted(user_turns + visible_assistant_turns, key=lambda item: item["line_index"])
    recent_turns = []
    for item in combined[-max_turns:]:
        txt = item["content"]
        preview = txt if len(txt) <= MAX_TURN_PREVIEW else txt[:MAX_TURN_PREVIEW] + "\n...[turn preview clipped]"
        recent_turns.append({
            "step_index": item["step_index"],
            "created_at": item["created_at"],
            "role": item["role"],
            "char_length": len(txt),
            "content_preview": preview,
        })

    if last_output_override is not None:
        raw_last_output, r_cnt = _redact_secrets(last_output_override)
        total_redactions += r_cnt
        last_output_source = "explicit_override"
        unrecovered_source_truncation = False
    elif visible_assistant_turns:
        raw_last_output = visible_assistant_turns[-1]["content"]
        if full_recovered:
            last_output_source = "transcript_full"
        elif unrecovered_source_truncation:
            last_output_source = "transcript_truncated"
        else:
            last_output_source = "transcript"
    else:
        raw_last_output = ""
        last_output_source = "none"

    hint_sources.append(raw_last_output)

    last_output_budget_clipped = len(raw_last_output) > max_last_output_chars
    if last_output_budget_clipped:
        head = max_last_output_chars // 2
        tail = max_last_output_chars - head
        last_output_text = (
            raw_last_output[:head]
            + f"\n\n... [CLIPPED {len(raw_last_output) - max_last_output_chars} CHARS — raise --max-last-output-chars for full text] ...\n\n"
            + raw_last_output[-tail:]
        )
    else:
        last_output_text = raw_last_output

    last_output_truncated = last_output_budget_clipped or unrecovered_source_truncation

    first_raw = user_turns[0]["content"] if user_turns else ""
    last_raw = user_turns[-1]["content"] if user_turns else ""
    first_clipped = len(first_raw) > MAX_USER_REQ_CHARS
    last_clipped = len(last_raw) > MAX_USER_REQ_CHARS
    first_req = (first_raw[:MAX_USER_REQ_CHARS] + "\n...[first_user_request clipped]") if first_clipped else first_raw
    last_req = (last_raw[:MAX_USER_REQ_CHARS] + "\n...[last_user_request clipped]") if last_clipped else last_raw

    code_blocks = [
        {"language": lang or "text", "chars": len(body)}
        for lang, body in CODE_BLOCK_RE.findall(raw_last_output)
    ]

    subagent_count = 0
    if conv_dir and (conv_dir / ".system_generated" / "subagents").exists():
        subagent_count = len(list((conv_dir / ".system_generated" / "subagents").glob("*.json")))

    last_prompt_tokens = last_input_tokens + last_cache_tokens
    high_pressure = (total_steps >= HIGH_STEP_THRESHOLD) or (last_prompt_tokens >= HIGH_TOKEN_THRESHOLD)

    recent_errors = error_snippets[-3:]
    scan_pool = [raw_last_output, first_raw, last_raw] + [t["content"] for t in combined[-max_turns:]] + [e["snippet"] for e in recent_errors]
    injection_warnings = sorted({w for txt in scan_pool for w in _detect_injections(txt)})

    return {
        "schema_version": 1,
        "source_type": "antigravity_transcript",
        "provider": "antigravity",
        "conversation_id": conv_id,
        "conversation_link": f"conversation://{conv_id}",
        "transcript_path": str(transcript_path),
        "captured_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "untrusted_data": True,
        "extraction_confidence": (
            "medium" if unrecovered_source_truncation else ("high" if visible_assistant_turns or user_turns else "low")
        ),
        "secrets_redacted_count": total_redactions,
        "diagnostics": {
            "total_steps": total_steps,
            "user_turn_count": len(user_turns),
            "visible_assistant_turn_count": len(visible_assistant_turns),
            "error_count": len(error_snippets),
            "checkpoint_count": checkpoints,
            "subagent_count": subagent_count,
            "last_model": last_model,
            "last_input_tokens": last_input_tokens,
            "last_cache_read_tokens": last_cache_tokens,
            "last_output_tokens": last_output_tokens,
            "last_total_prompt_tokens": last_prompt_tokens,
            "high_context_pressure": high_pressure,
            "top_tools": sorted(tool_counts.items(), key=lambda kv: -kv[1])[:8],
            "slash_commands_used": slash_commands,
        },
        "workspace_hints": _extract_workspace_hints(hint_sources),
        "artifacts": _scan_artifacts(conv_dir),
        "swarm": _read_swarm_summary(conv_dir),
        "recent_errors": recent_errors,
        "first_user_request": first_req,
        "last_user_request": last_req,
        "recent_turns": recent_turns,
        "last_output": {
            "source": last_output_source,
            "step_index": visible_assistant_turns[-1]["step_index"] if visible_assistant_turns else None,
            "created_at": visible_assistant_turns[-1]["created_at"] if visible_assistant_turns else "",
            "char_length": len(raw_last_output),
            "truncated": last_output_truncated,
            "code_blocks": code_blocks[:20],
            "content": last_output_text,
        },
        "truncation_status": {
            "turns_clipped": len(combined) > max_turns,
            "total_visible_turns": len(combined),
            "returned_turns": len(recent_turns),
            "first_user_request_clipped": first_clipped,
            "last_user_request_clipped": last_clipped,
            "last_output_clipped": last_output_truncated,
            "unrecovered_source_truncation": unrecovered_source_truncation,
            "recovered_from_full_transcript": full_recovered,
        },
        "injection_warnings": injection_warnings,
    }


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conversation", required=True, help="UUID, conversation://<uuid>, dir, or transcript.jsonl")
    parser.add_argument("--brain-root", default=str(DEFAULT_BRAIN_ROOT), help="Antigravity brain root directory")
    parser.add_argument("--last-output-file", help="Optional UTF-8 file overriding/supplying last_output")
    parser.add_argument("--max-turns", type=int, default=12, help="Recent user/assistant turns to include (1-100)")
    parser.add_argument("--max-last-output-chars", type=int, default=MAX_LAST_OUTPUT_DEFAULT)
    parser.add_argument("--out", help="Optional path to write canonical Transcript IR JSON")
    args = parser.parse_args(argv)
    try:
        override = None
        if args.last_output_file:
            override = Path(args.last_output_file).read_text(encoding="utf-8-sig")
        ir = ingest_antigravity(
            conversation_spec=args.conversation,
            brain_root=Path(args.brain_root),
            last_output_override=override,
            max_turns=args.max_turns,
            max_last_output_chars=args.max_last_output_chars,
        )
        encoded = json.dumps(ir, ensure_ascii=False, indent=2) + "\n"
        if args.out:
            out_path = Path(args.out)
            _atomic_write_text(out_path, encoded)
            print(f"[OK] Wrote Transcript IR for '{ir['conversation_id']}' to {out_path}")
        else:
            print(encoded, end="")
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, FileNotFoundError) as exc:
        msg = f"file operation failed ({type(exc).__name__})" if isinstance(exc, OSError) and not isinstance(exc, FileNotFoundError) else str(exc)
        print(f"ingest_antigravity: {msg}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
