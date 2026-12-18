"""Antigravity PreInvocation hook for Karpathy + routing.toml + workspace project auto-discovery.

Fires before model invocation, hashes `(conversationId, lastUserInput)` so each distinct user prompt
is routed AT MOST ONCE (zero duplicate injections across multi-step tool turns or background wakeups),
and injects matched project paths, skills, MCP tools, and subagents from portable config files.

Configuration (optional environment variables):
  PLUGIN_ROOT         Root directory containing `routing.toml` and `skills/`
  AUTO_ROUTE_PROJECTS Path to a JSON project registry file (see `projects.example.json`)
  PLUGIN_DATA         Directory for deduplication state (`autoroute_seen.json`)
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

sys.dont_write_bytecode = True

PLUGIN_ROOT = Path(os.environ.get("PLUGIN_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(PLUGIN_ROOT / "hooks"))

from workflow_policy import Context, classify  # noqa: E402


def _load_project_registry() -> list[dict[str, str]]:
    env_path = os.environ.get("AUTO_ROUTE_PROJECTS")
    candidates = [
        Path(env_path) if env_path else None,
        PLUGIN_ROOT / "projects.json",
    ]
    for cand in candidates:
        if cand and cand.is_file():
            try:
                data = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return [item for item in data if isinstance(item, dict)]
            except Exception:
                return []
    return []


def _state_file() -> Path:
    data_dir = os.environ.get("PLUGIN_DATA")
    base = Path(data_dir) if data_dir else Path(tempfile.gettempdir()) / "antigravity-skills-hooks"
    base.mkdir(parents=True, exist_ok=True)
    return base / "autoroute_seen.json"


def _already_routed(conv_id: str, prompt_hash: str) -> bool:
    sf = _state_file()
    state: dict[str, str] = {}
    if sf.is_file():
        try:
            state = json.loads(sf.read_text(encoding="utf-8"))
        except Exception:
            state = {}
    if state.get(conv_id) == prompt_hash:
        return True
    state[conv_id] = prompt_hash
    if len(state) > 64:
        keys = list(state.keys())[-48:]
        state = {k: state[k] for k in keys}
    sf.write_text(json.dumps(state), encoding="utf-8")
    return False


def _resolve_skill_path(skill_name: str) -> str:
    for sub in ("skills/core", "skills/library", "skills"):
        cand = PLUGIN_ROOT / sub / skill_name / "SKILL.md"
        if cand.is_file():
            return str(cand)
    return skill_name


def _match_projects(text: str, cwd: str | None) -> list[tuple[str, str, str, str]]:
    hay = f"{text} {cwd or ''}"
    hits: list[tuple[str, str, str, str]] = []
    for entry in _load_project_registry():
        slug = str(entry.get("slug") or "")
        pat = str(entry.get("pattern") or "")
        path_str = str(entry.get("root") or "")
        test_cmd = str(entry.get("check_cmd") or "")
        kb_ws = str(entry.get("kb_root") or "")
        if not slug:
            continue
        if (pat and re.search(pat, hay, re.I)) or (cwd and path_str and path_str.lower() in cwd.lower()):
            hits.append((slug, path_str, test_cmd, kb_ws))
    return hits[:2]


def handle_payload(payload: dict) -> dict:
    user_input = (payload.get("lastUserInput") or "").strip()
    conv_id = str(payload.get("conversationId") or "default")
    cwd = payload.get("cwd") or (payload.get("workspacePaths") or [None])[0]

    if not user_input or len(user_input) < 4 or user_input.startswith("<SYSTEM_MESSAGE>"):
        return {}

    prompt_hash = hashlib.sha256(user_input.encode("utf-8", errors="ignore")).hexdigest()[:20]
    if _already_routed(conv_id, prompt_hash):
        return {}

    route = classify(user_input, Context(cwd=cwd), toml_path=PLUGIN_ROOT / "routing.toml")
    proj_hits = _match_projects(user_input, cwd)

    if route.mode == "direct" and not route.mcp_tools and not route.skills and not proj_hits:
        return {}

    lines = [
        f"<AUTO_ROUTE mode=\"{route.mode}\" intent=\"{route.intent}\" risk=\"{route.risk}\" workflow=\"{route.primary_workflow}\">"
    ]
    for slug, path_str, test_cmd, kb_ws in proj_hits:
        kb_note = f" | KB: {kb_ws}" if kb_ws else ""
        lines.append(f"Matched project `{slug}`: root={path_str} | check=`{test_cmd}`{kb_note}")
    if route.karpathy_checklist:
        lines.append(
            "Karpathy active: Understand live sources & state assumptions -> Simplest complete design -> Surgical diff -> Observable checks."
        )
    if route.skills:
        resolved = [f"{s} ({_resolve_skill_path(s)})" for s in route.skills]
        lines.append("Auto-selected skills (read_file SKILL.md when applicable): " + "; ".join(resolved))
    if route.mcp_tools:
        lines.append("Auto-selected MCP tools: " + ", ".join(route.mcp_tools))
    if route.agents:
        lines.append("Candidate subagents (delegate only when scope, parallelism, or blind verification warrants): " + ", ".join(route.agents))
    lines.append("Gates: " + ", ".join(route.gates) + " [advisory_only=true; never grants remote-write permission].")
    lines.append("</AUTO_ROUTE>")

    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": "\n".join(lines)
                }
            }
        ]
    }


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        out = handle_payload(payload)
        sys.stdout.write(json.dumps(out))
    except Exception:
        sys.stdout.write("{}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
