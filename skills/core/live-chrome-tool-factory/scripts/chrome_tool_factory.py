#!/usr/bin/env python3
"""Governance CLI for live-chrome-tool-factory.

Subcommands:
  scaffold  Generate a governed tool bundle (spec.json + classic IIFE handler.js
            + test_fixture.html for chrome_devtools_recipe, or declarative spec.json
            for local_pipeline).
  validate  Enforce Action Manifest schema, Security & Anti-Abuse Gate, and
            `node --check` JS syntax verification.
  list      Enumerate registered tools in a registry directory (JSON or Markdown),
            optionally running full validation on every tool.

Stdlib-only Python 3.12+, UTF-8 safe on Windows, atomic writes, zero secret echoes.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SCHEMA_VERSION = "1.0"

ACTION_ID_RE = re.compile(r"^[a-z][a-z0-9]*(?:[.-][a-z0-9]+)+$")
PACK_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
HOST_PATTERN_RE = re.compile(
    r"^(?:\*\.)?(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*$"
    r"|^(?:127\.0\.0\.1|localhost|\[::1\])$"
)

ALLOWED_EXECUTION_MODES = frozenset(
    {"chrome_devtools_recipe", "local_pipeline", "local_python", "bridge_queue"}
)
ALLOWED_RISK_TIERS = frozenset({"read", "preview", "write_hitl"})
ALLOWED_PIPELINE_OPS = frozenset(
    {"invoke_action", "local_transform", "filter", "dedupe", "export_json"}
)
ALLOWED_TOP_LEVEL_KEYS = frozenset(
    {
        "schema_version",
        "action_id",
        "pack",
        "title",
        "description",
        "execution_mode",
        "risk_tier",
        "target_hosts",
        "url_pattern",
        "input_schema",
        "js_source",
        "python_source",
        "pipeline",
        "safety_invariants",
        "examples",
    }
)
REQUIRED_TOP_LEVEL_KEYS = (
    "schema_version",
    "action_id",
    "pack",
    "title",
    "description",
    "execution_mode",
    "risk_tier",
    "input_schema",
    "safety_invariants",
)
ALLOWED_SAFETY_KEYS = frozenset(
    {
        "no_auto_submit",
        "no_cookie_access",
        "no_captcha_bypass",
        "no_bulk_engagement",
        "halt_on_gate",
        "loopback_only_io",
        "hitl_confirmation_required",
        "undo_supported",
    }
)
REQUIRED_TRUE_SAFETY_KEYS = (
    "no_auto_submit",
    "no_cookie_access",
    "no_captcha_bypass",
    "halt_on_gate",
)
OPTIONAL_CONST_TRUE_SAFETY_KEYS = (
    "no_bulk_engagement",
    "loopback_only_io",
)
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

# ---------------------------------------------------------------------------
# Security & Anti-Abuse Static Patterns
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SecurityRule:
    rule_id: str
    category: str
    pattern: re.Pattern[str]
    message: str
    redact_excerpt: bool = False


def _prop_access(prop: str) -> str:
    """Match .prop, ?.prop, ['prop'], ["prop"], or [`prop`] with optional whitespace."""
    return rf"""(?:\??\.\s*{prop}\b|(?:\?\.)?\[\s*["'`]{prop}["'`]\s*\])"""


_GLOBAL_OBJ = r"\b(?:window|globalThis|self|top|parent|frames)\s*"
_CALL_OR_INDIRECT = rf"""(?:(?:\?\.)?\(|{_prop_access("(?:call|apply|bind)")}\s*\()"""


JS_SECURITY_RULES: tuple[SecurityRule, ...] = (
    SecurityRule(
        rule_id="no_auto_submit.form_submit",
        category="no_auto_submit",
        pattern=re.compile(rf"""{_prop_access("submit")}\s*{_CALL_OR_INDIRECT}"""),
        message="Forbidden form auto-submission call (.submit() / ['submit']()).",
    ),
    SecurityRule(
        rule_id="no_auto_submit.request_submit",
        category="no_auto_submit",
        pattern=re.compile(rf"""{_prop_access("requestSubmit")}\s*{_CALL_OR_INDIRECT}"""),
        message="Forbidden form auto-submission call (.requestSubmit() / ['requestSubmit']()).",
    ),
    SecurityRule(
        rule_id="no_auto_submit.synthetic_submit_event",
        category="no_auto_submit",
        pattern=re.compile(
            r"""new\s+(?:Custom)?Event\s*\(\s*["'`]submit["'`]""",
            re.IGNORECASE,
        ),
        message="Forbidden synthetic submit event dispatch.",
    ),
    SecurityRule(
        rule_id="no_cookie_access.document_cookie",
        category="no_cookie_access",
        pattern=re.compile(
            rf"""\bdocument\s*{_prop_access("cookie")}|Document\s*\.\s*prototype\s*,\s*["'`]cookie["'`]"""
        ),
        message="Forbidden cookie access via document.cookie / document['cookie'].",
    ),
    SecurityRule(
        rule_id="no_cookie_access.extension_cookies",
        category="no_cookie_access",
        pattern=re.compile(
            rf"""\b(?:chrome|browser)\s*{_prop_access("cookies")}|\bcookieStore\b|{_GLOBAL_OBJ}{_prop_access("cookieStore")}"""
        ),
        message="Forbidden cookie API access (chrome.cookies / browser.cookies / cookieStore).",
    ),
    SecurityRule(
        rule_id="no_unsafe_dom.inner_html",
        category="no_unsafe_dom",
        pattern=re.compile(
            rf"""{_prop_access("innerHTML")}\s*\+?=|prototype\s*,\s*["'`]innerHTML["'`]"""
        ),
        message="Forbidden unsafe DOM injection via innerHTML assignment.",
    ),
    SecurityRule(
        rule_id="no_unsafe_dom.outer_html",
        category="no_unsafe_dom",
        pattern=re.compile(
            rf"""{_prop_access("outerHTML")}\s*\+?=|prototype\s*,\s*["'`]outerHTML["'`]"""
        ),
        message="Forbidden unsafe DOM injection via outerHTML assignment.",
    ),
    SecurityRule(
        rule_id="no_unsafe_dom.insert_adjacent_html",
        category="no_unsafe_dom",
        pattern=re.compile(rf"""{_prop_access("insertAdjacentHTML")}\s*{_CALL_OR_INDIRECT}"""),
        message="Forbidden unsafe DOM injection via insertAdjacentHTML().",
    ),
    SecurityRule(
        rule_id="no_unsafe_dom.document_write",
        category="no_unsafe_dom",
        pattern=re.compile(rf"""\bdocument\s*{_prop_access("write(?:ln)?")}\s*{_CALL_OR_INDIRECT}"""),
        message="Forbidden unsafe DOM write via document.write()/writeln().",
    ),
    SecurityRule(
        rule_id="no_dynamic_code.eval",
        category="no_dynamic_code",
        pattern=re.compile(
            rf"""(?<![.\w$-])eval\s*(?:(?:\)\s*)?\(|{_prop_access("(?:call|apply|bind)")}\s*\()|"""
            rf"""{_GLOBAL_OBJ}{_prop_access("eval")}|"""
            rf"""(?:[=:,(\[]|\breturn\s+)\s*(?:\(\s*0\s*,\s*)?eval\b(?!\s*:)"""
        ),
        message="Forbidden dynamic code execution via eval().",
    ),
    SecurityRule(
        rule_id="no_dynamic_code.new_function",
        category="no_dynamic_code",
        pattern=re.compile(
            rf"""\bnew\s+(?:{_GLOBAL_OBJ}{_prop_access("Function")}|Function\b)|"""
            rf"""(?<![.\w$-])Function\s*(?:(?:\)\s*)?\(|{_prop_access("(?:call|apply|bind)")}\s*\()|"""
            rf"""{_GLOBAL_OBJ}{_prop_access("Function")}|"""
            rf"""(?:[=:,(\[]|\breturn\s+)\s*(?:\(\s*0\s*,\s*)?Function\b(?!\s*:)|"""
            rf"""{_prop_access("constructor")}\s*\("""
        ),
        message="Forbidden dynamic code execution via Function constructor.",
    ),
    SecurityRule(
        rule_id="no_dynamic_code.string_timer",
        category="no_dynamic_code",
        pattern=re.compile(
            rf"""(?:(?<![.\w$])(?:setTimeout|setInterval)|{_GLOBAL_OBJ}{_prop_access("(?:setTimeout|setInterval)")})\s*\(\s*["'`]"""
        ),
        message="Forbidden string-evaluated timer in setTimeout()/setInterval().",
    ),
    SecurityRule(
        rule_id="classic_iife.esm_syntax",
        category="classic_iife",
        pattern=re.compile(
            r"^\s*(?:import\s+(?:[\w*{}\s,]+\s+from\s+)?[\"']|export\s+(?:default|const|let|var|function|class|\{))",
            re.MULTILINE,
        ),
        message="ESM import/export syntax is forbidden in classic IIFE Chrome DevTools recipes.",
    ),
)

PYTHON_SECURITY_RULES: tuple[SecurityRule, ...] = (
    SecurityRule(
        rule_id="no_dynamic_code.python_eval_exec",
        category="no_dynamic_code",
        pattern=re.compile(r"(?<![.\w])(?:eval|exec)\s*\("),
        message="Forbidden dynamic code execution via Python eval()/exec().",
    ),
    SecurityRule(
        rule_id="no_cookie_access.cookie_jar",
        category="no_cookie_access",
        pattern=re.compile(r"\b(?:browser_cookie3|rookiepy|pycookiecheat|document\.cookie|chrome\.cookies)\b"),
        message="Forbidden cookie extraction reference in Python helper.",
    ),
)

SHARED_ANTI_ABUSE_RULES: tuple[SecurityRule, ...] = (
    SecurityRule(
        rule_id="no_captcha_bypass.solver_service",
        category="no_captcha_bypass",
        pattern=re.compile(
            r"\b(?:2captcha|twocaptcha|anticaptcha|anti[-_]?captcha|capsolver|"
            r"capmonster|deathbycaptcha|nopecha|rucaptcha|azcaptcha)\b",
            re.IGNORECASE,
        ),
        message="Forbidden CAPTCHA solver service reference.",
    ),
    SecurityRule(
        rule_id="no_captcha_bypass.bypass_intent",
        category="no_captcha_bypass",
        pattern=re.compile(
            r"(?<![a-z0-9_])(?:"
            r"(?:bypass|solve|defeat|evade|crack|click|wait[-_ ]?out)[-_ ]?"
            r"(?:captcha|recaptcha|hcaptcha|turnstile|altcha|cloudflare|authwall|bot[-_ ]?check)"
            r"|(?:captcha|recaptcha|hcaptcha|turnstile|altcha|cloudflare)[-_ ]?"
            r"(?:bypass|solver|solve|cracker|defeat|evade|evasion)"
            r")(?![a-z0-9_])",
            re.IGNORECASE,
        ),
        message="Forbidden CAPTCHA/challenge bypass keyword or behavior.",
    ),
    SecurityRule(
        rule_id="no_bulk_engagement.spam_automation",
        category="no_bulk_engagement",
        pattern=re.compile(
            r"(?<![a-z0-9_])(?:"
            r"(?:auto|mass|bulk|spam)[-_ ]?"
            r"(?:like|connect|dm|follow|endorse|comment|repost|message|invite|apply|submit)"
            r"|force[-_ ]?submit"
            r")(?![a-z0-9_])",
            re.IGNORECASE,
        ),
        message="Forbidden bulk social engagement or auto-submit automation keyword.",
    ),
)

SECRET_PATTERNS: tuple[SecurityRule, ...] = (
    SecurityRule(
        rule_id="no_hardcoded_secrets.github_pat",
        category="no_hardcoded_secrets",
        pattern=re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
        message="Potential hardcoded GitHub token/PAT detected (redacted).",
        redact_excerpt=True,
    ),
    SecurityRule(
        rule_id="no_hardcoded_secrets.api_key_prefix",
        category="no_hardcoded_secrets",
        pattern=re.compile(
            r"\b(?:sk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{20,}|"
            r"AKIA[0-9A-Z]{16}|"
            r"AIza[0-9A-Za-z_-]{35}|"
            r"xox[baprs]-[0-9A-Za-z-]{10,})\b"
        ),
        message="Potential hardcoded cloud/API credential detected (redacted).",
        redact_excerpt=True,
    ),
    SecurityRule(
        rule_id="no_hardcoded_secrets.private_key",
        category="no_hardcoded_secrets",
        pattern=re.compile(
            r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"
        ),
        message="Potential embedded private key block detected (redacted).",
        redact_excerpt=True,
    ),
    SecurityRule(
        rule_id="no_hardcoded_secrets.bearer_token",
        category="no_hardcoded_secrets",
        pattern=re.compile(r"\bBearer\s+[A-Za-z0-9._-]{24,}\b"),
        message="Potential hardcoded Bearer token detected (redacted).",
        redact_excerpt=True,
    ),
    SecurityRule(
        rule_id="no_hardcoded_secrets.credential_literal",
        category="no_hardcoded_secrets",
        pattern=re.compile(
            r"""\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|"""
            r"""secret[_-]?key|private[_-]?token|li_at|password|passwd)\b"""
            r"""\s*[:=]\s*["'`](?!REPLACE|YOUR_|EXAMPLE|DUMMY|TEST_PLACEHOLDER|\*|<)"""
            r"""[A-Za-z0-9._/+=-]{12,}["'`]""",
            re.IGNORECASE,
        ),
        message="Potential hardcoded secret or session credential literal detected (redacted).",
        redact_excerpt=True,
    ),
)

# Network sink call detectors for JS loopback-only enforcement
JS_NETWORK_CALL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "fetch",
        re.compile(
            rf"""(?:(?<![.\w$-])fetch\b|{_GLOBAL_OBJ}{_prop_access("fetch")})\s*(?:\?\.\s*)?\(\s*([^,)\r\n]+)"""
        ),
    ),
    (
        "sendBeacon",
        re.compile(
            rf"""(?:(?<![.\w$])sendBeacon\b|{_prop_access("sendBeacon")})\s*(?:\?\.\s*)?\(\s*([^,)\r\n]+)"""
        ),
    ),
    (
        "WebSocket",
        re.compile(
            rf"""(?:(?:\bnew\s+)?(?:{_GLOBAL_OBJ}{_prop_access("WebSocket")}|(?<![.\w$])WebSocket\b))\s*\(\s*([^,)\r\n]+)"""
        ),
    ),
    (
        "EventSource",
        re.compile(
            rf"""(?:(?:\bnew\s+)?(?:{_GLOBAL_OBJ}{_prop_access("EventSource")}|(?<![.\w$])EventSource\b))\s*\(\s*([^,)\r\n]+)"""
        ),
    ),
)
JS_UNVERIFIED_FETCH_REF_RE = re.compile(
    rf"""{_GLOBAL_OBJ}{_prop_access("fetch")}(?!\s*(?:\?\.\s*)?\()|"""
    rf"""(?:[=:,(\[]|\breturn\s+)\s*(?:\(\s*0\s*,\s*)?fetch\b(?!\s*(?::|(?:\?\.\s*)?\())|"""
    rf"""(?<![.\w$-])fetch\s*{_prop_access("(?:call|apply|bind)")}\s*\("""
)
JS_XHR_RE = re.compile(
    rf"""\bXMLHttpRequest\b|{_GLOBAL_OBJ}{_prop_access("XMLHttpRequest")}"""
)
JS_XHR_OPEN_RE = re.compile(
    rf"""{_prop_access("open")}\s*\(\s*[^,)\r\n]+,\s*([^,)\r\n]+)"""
)

PYTHON_NETWORK_CALL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "urllib.urlopen",
        re.compile(r"\burlopen\s*\(\s*([^,)\r\n]+)"),
    ),
    (
        "requests/httpx",
        re.compile(
            r"\b(?:requests|httpx)\s*\.\s*(?:get|post|put|patch|delete|head|request)\s*\(\s*([^,)\r\n]+)"
        ),
    ),
)


@dataclass
class ValidationFinding:
    rule_id: str
    severity: str  # "error" | "warning"
    file: str
    line: int | None
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "file": self.file,
            "line": self.line,
            "message": self.message,
        }


@dataclass
class ValidationReport:
    tool_dir: str
    spec_path: str
    action_id: str | None = None
    pack: str | None = None
    execution_mode: str | None = None
    risk_tier: str | None = None
    errors: list[ValidationFinding] = field(default_factory=list)
    warnings: list[ValidationFinding] = field(default_factory=list)
    node_check: dict[str, Any] = field(default_factory=lambda: {"status": "not_applicable"})

    @property
    def valid(self) -> bool:
        return len(self.errors) == 0

    def add_error(
        self, rule_id: str, file: str, message: str, line: int | None = None
    ) -> None:
        for existing in self.errors:
            if existing.rule_id == rule_id and existing.file == file and existing.line == line:
                return
        self.errors.append(ValidationFinding(rule_id, "error", file, line, message))

    def add_warning(
        self, rule_id: str, file: str, message: str, line: int | None = None
    ) -> None:
        self.warnings.append(ValidationFinding(rule_id, "warning", file, line, message))

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "tool_dir": self.tool_dir,
            "spec_path": self.spec_path,
            "action_id": self.action_id,
            "pack": self.pack,
            "execution_mode": self.execution_mode,
            "risk_tier": self.risk_tier,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "node_check": self.node_check,
            "errors": [e.to_dict() for e in self.errors],
            "warnings": [w.to_dict() for w in self.warnings],
        }


# ---------------------------------------------------------------------------
# Utility Helpers
# ---------------------------------------------------------------------------


def atomic_write_text(path: Path, content: str) -> None:
    """Atomically write UTF-8 text via a sibling temporary file and os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=str(path.parent),
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(content)
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def _line_number_for_offset(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _collapse_inline_block_comments(source: str) -> str:
    """Collapse single-line /* ... */ comments outside string literals into spaces.

    Used ONLY as an additive secondary scan pass (unioned with raw-source scanning)
    to defeat inline-comment obfuscation such as `eval/*x*/("1")` or `document/*x*/.cookie`.
    Never crosses newlines and never masks unclosed `/*` or `//`, so regex literals
    like `/a\\/*/` or `/https?:\\/\\//` cannot desynchronize or hide code.
    """
    out: list[str] = []
    n = len(source)
    i = 0
    quote: str | None = None
    while i < n:
        ch = source[i]
        if quote is not None:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(source[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and source[i + 1] == "*":
            line_end = source.find("\n", i + 2)
            search_end = n if line_end == -1 else line_end
            close_idx = source.find("*/", i + 2, search_end)
            if close_idx != -1:
                out.append(" " * (close_idx + 2 - i))
                i = close_idx + 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _extract_static_string_literal(expr: str) -> str | None:
    """Return string value ONLY if expr is a pure quoted string with no interpolation."""
    s = expr.strip()
    if len(s) < 2:
        return None
    quote = s[0]
    if quote not in ("'", '"', "`") or s[-1] != quote:
        return None
    inner = s[1:-1]
    if quote == "`" and "${" in inner:
        return None
    if quote in inner.replace(f"\\{quote}", ""):
        return None
    return inner


def _is_loopback_url(url_literal: str) -> bool:
    parsed = urlparse(url_literal.strip())
    if parsed.scheme.lower() not in {"http", "https", "ws", "wss"}:
        return False
    host = (parsed.hostname or "").lower()
    return host in LOOPBACK_HOSTS


def _parse_sites(raw_sites: list[str] | None, url_pattern: str | None) -> list[str]:
    hosts: list[str] = []
    seen: set[str] = set()
    for item in raw_sites or []:
        for part in item.split(","):
            h = part.strip().lower()
            if h.startswith(("http://", "https://")):
                h = (urlparse(h).hostname or "").lower()
            if h and h not in seen:
                seen.add(h)
                hosts.append(h)
    if not hosts and url_pattern:
        parsed = urlparse(url_pattern)
        if parsed.hostname:
            hosts.append(parsed.hostname.lower())
    return hosts


def _default_title_from_id(tool_id: str) -> str:
    parts = [p for p in re.split(r"[.-]+", tool_id) if p]
    return " ".join(p.capitalize() for p in parts)


def _iter_spec_strings(obj: Any, path: str = "") -> list[tuple[str, str]]:
    """Collect all string values from a spec dict (excluding key names)."""
    results: list[tuple[str, str]] = []
    if isinstance(obj, str):
        results.append((path, obj))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            sub = f"{path}.{k}" if path else str(k)
            results.extend(_iter_spec_strings(v, sub))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            results.extend(_iter_spec_strings(item, f"{path}[{idx}]"))
    return results


# ---------------------------------------------------------------------------
# Scaffold Generators
# ---------------------------------------------------------------------------


def build_manifest(
    *,
    tool_id: str,
    pack: str,
    title: str,
    description: str,
    execution_mode: str,
    risk_tier: str,
    target_hosts: list[str],
    url_pattern: str | None = None,
) -> dict[str, Any]:
    if risk_tier == "read":
        input_schema: dict[str, Any] = {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "max_items": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 200,
                    "default": 50,
                }
            },
            "required": [],
        }
        example = {
            "title": "Bounded read-only run",
            "input": {"max_items": 25},
            "expected_behavior": (
                "Runs detectGate() first and returns bounded extracted JSON items "
                "or skipped_gate if an authwall or CAPTCHA appears."
            ),
        }
    elif risk_tier == "preview":
        input_schema = {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "dry_run": {"type": "boolean", "default": True},
                "highlight_matches": {"type": "boolean", "default": True},
                "field_values": {
                    "type": "object",
                    "additionalProperties": {"type": "string"},
                },
            },
            "required": [],
        }
        example = {
            "title": "Preview reversible draft fill",
            "input": {"dry_run": True, "highlight_matches": True, "field_values": {}},
            "expected_behavior": (
                "Highlights matched targets inside a Shadow-DOM HUD, skips submit controls "
                "and sensitive inputs, records undo state, and never submits."
            ),
        }
    else:  # write_hitl
        input_schema = {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "dry_run": {"type": "boolean", "default": True},
                "hitl_confirmation_token": {"type": "string"},
                "field_values": {
                    "type": "object",
                    "additionalProperties": {"type": "string"},
                },
            },
            "required": ["dry_run"],
        }
        example = {
            "title": "Dry-run staged preview before HITL approval",
            "input": {"dry_run": True, "field_values": {}},
            "expected_behavior": (
                "Computes a reversible staged diff without mutating page state until an "
                "explicit human confirmation token is supplied; final submission remains blocked."
            ),
        }

    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "action_id": tool_id,
        "pack": pack,
        "title": title,
        "description": description,
        "execution_mode": execution_mode,
        "risk_tier": risk_tier,
    }
    if target_hosts:
        manifest["target_hosts"] = target_hosts
    if url_pattern:
        manifest["url_pattern"] = url_pattern

    if execution_mode == "chrome_devtools_recipe":
        manifest["js_source"] = "handler.js"
    elif execution_mode == "local_pipeline":
        manifest["pipeline"] = [
            {
                "step_id": "step_1_normalize",
                "op": "local_transform",
                "params": {"trim_whitespace": True},
            },
            {
                "step_id": "step_2_dedupe",
                "op": "dedupe",
                "params": {"key": "item_id"},
            },
        ]
    elif execution_mode == "local_python":
        manifest["python_source"] = "handler.py"

    manifest["input_schema"] = input_schema
    manifest["safety_invariants"] = {
        "no_auto_submit": True,
        "no_cookie_access": True,
        "no_captcha_bypass": True,
        "no_bulk_engagement": True,
        "halt_on_gate": True,
        "loopback_only_io": True,
        "hitl_confirmation_required": risk_tier == "write_hitl",
        "undo_supported": risk_tier in ("preview", "write_hitl"),
    }
    manifest["examples"] = [example]
    return manifest


def render_handler_js(tool_id: str, risk_tier: str, title: str) -> str:
    """Render a classic IIFE handler.js obeying 2026 Chrome DevTools & safety patterns."""
    tool_id_json = json.dumps(tool_id)
    risk_tier_json = json.dumps(risk_tier)
    title_json = json.dumps(title)

    common_header = f"""/* Live Chrome Tool Factory Recipe: {tool_id} | tier: {risk_tier}
 * Classic IIFE compatible with chrome-devtools-mcp evaluate_script(format="script").
 * Safety invariants: halt on gate, zero cookie access, zero form submission,
 * zero unsafe HTML injection, loopback-only I/O.
 */
(function () {{
  "use strict";

  var ACTION_ID = {tool_id_json};
  var RISK_TIER = {risk_tier_json};
  var TOOL_TITLE = {title_json};
  var ARGS =
    typeof globalThis !== "undefined" &&
    globalThis.__LCTF_ARGS__ &&
    typeof globalThis.__LCTF_ARGS__ === "object"
      ? globalThis.__LCTF_ARGS__
      : {{}};

  function isIgnoredHudNode(el) {{
    return Boolean(el && typeof el.closest === "function" && el.closest('[data-pos-ignore="1"]'));
  }}

  function isElementVisible(el) {{
    if (!el || !el.isConnected) return false;
    var style = window.getComputedStyle(el);
    if (style) {{
      if (
        style.display === "none" ||
        style.visibility === "hidden" ||
        style.opacity === "0"
      ) {{
        return false;
      }}
    }}
    if (el.hasAttribute("hidden")) return false;
    var rect = el.getBoundingClientRect();
    return rect.width > 0 || rect.height > 0 || el.getClientRects().length > 0;
  }}

  function isPassiveRecaptchaAnchor(el) {{
    if (!el || el.tagName !== "IFRAME") return false;
    var src = (el.getAttribute("src") || "").toLowerCase();
    if (!/\\/recaptcha\\/(?:enterprise|api2)\\/anchor/.test(src)) return false;
    var rect = el.getBoundingClientRect();
    return rect.width < 10 || rect.height < 10;
  }}

  function detectGate() {{
    var href = String((window.location && window.location.href) || "");
    var gateUrlPatterns = [
      /\\/checkpoint\\/challenge/i,
      /\\/cdn-cgi\\/challenge-platform/i,
      /\\/authwall\\b/i,
      /\\/uas\\/login\\b/i,
      /accounts\\.google\\.com\\/.*\\/signin/i,
    ];
    for (var i = 0; i < gateUrlPatterns.length; i += 1) {{
      if (gateUrlPatterns[i].test(href)) {{
        return {{
          gated: true,
          gate_type: "auth_or_challenge_url",
          reason: "Gate URL pattern matched on active tab.",
        }};
      }}
    }}

    var authForms = document.querySelectorAll(
      '.authwall-join-form, form[action*="/uas/login-submit"], form[action*="/checkpoint/"]'
    );
    for (var f = 0; f < authForms.length; f += 1) {{
      if (!isIgnoredHudNode(authForms[f]) && isElementVisible(authForms[f])) {{
        return {{
          gated: true,
          gate_type: "authwall_form",
          reason: "Visible authentication or checkpoint form detected.",
        }};
      }}
    }}

    var challengeSelectors = [
      ".cf-turnstile",
      'iframe[src*="challenges.cloudflare.com"]',
      'iframe[src*="turnstile"]',
      "#challenge-running",
      '[id*="cf-chl-"]',
      "altcha-widget",
      'iframe[src*="recaptcha"]',
      'iframe[src*="hcaptcha"]',
    ];
    var matches = document.querySelectorAll(challengeSelectors.join(", "));
    for (var c = 0; c < matches.length; c += 1) {{
      var node = matches[c];
      if (isIgnoredHudNode(node)) continue;
      if (!isElementVisible(node)) continue;
      if (isPassiveRecaptchaAnchor(node)) continue;
      return {{
        gated: true,
        gate_type: "interactive_challenge",
        reason: "Visible anti-bot or human verification widget detected.",
      }};
    }}

    var bodyText = ((document.body && document.body.innerText) || "").trim();
    if (
      bodyText.length > 0 &&
      bodyText.length < 700 &&
      /(verify you are human|just a moment|checking your browser|sign in to continue|security verification)/i.test(
        bodyText
      )
    ) {{
      return {{
        gated: true,
        gate_type: "challenge_interstitial",
        reason: "Low-content challenge interstitial text detected.",
      }};
    }}

    return {{ gated: false, gate_type: null, reason: null }};
  }}

  function detectScrollContainer() {{
    var docScroll =
      document.scrollingElement || document.documentElement || document.body;
    var candidates = [
      document.querySelector("main#workspace"),
      document.querySelector(".scaffold-finite-scroll"),
      document.querySelector(".scaffold-layout__main"),
      document.querySelector("main"),
      docScroll,
    ];
    for (var i = 0; i < candidates.length; i += 1) {{
      var el = candidates[i];
      if (!el) continue;
      if (el === docScroll) return el;
      var oy = window.getComputedStyle(el).overflowY;
      if (
        (oy === "auto" || oy === "scroll" || oy === "overlay") &&
        el.scrollHeight > el.clientHeight + 50
      ) {{
        return el;
      }}
    }}
    return docScroll;
  }}

  var gate = detectGate();
  if (gate.gated) {{
    return {{
      status: "skipped_gate",
      action_id: ACTION_ID,
      risk_tier: RISK_TIER,
      gate_type: gate.gate_type,
      reason: gate.reason,
      url: String((window.location && window.location.href) || ""),
    }};
  }}
"""

    if risk_tier == "read":
        body = """
  function cleanText(raw) {
    return String(raw || "").replace(/\\s+/g, " ").trim();
  }

  function unwrapUrl(rawHref) {
    if (!rawHref) return null;
    try {
      var parsed = new URL(rawHref, window.location.href);
      if (
        parsed.pathname.indexOf("/redir/redirect") !== -1 ||
        parsed.pathname.indexOf("/safety/go") !== -1
      ) {
        var target = parsed.searchParams.get("url");
        if (target && /^https?:\\/\\//i.test(target)) {
          return target.replace(/[),.;:!?]+$/, "");
        }
      }
      return parsed.href.replace(/[),.;:!?]+$/, "");
    } catch (_err) {
      return null;
    }
  }

  function collectCards() {
    var tierSelectors = [
      'div.feed-shared-update-v2, li.reusable-search__result-container, [data-urn], [data-item-id]',
      '[data-view-name="feed-full-update"], [data-view-name*="entity-result"], [role="article"], [role="listitem"], article',
    ];
    var raw = [];
    for (var t = 0; t < tierSelectors.length; t += 1) {
      var found = document.querySelectorAll(tierSelectors[t]);
      for (var i = 0; i < found.length; i += 1) {
        var el = found[i];
        if (isIgnoredHudNode(el) || !isElementVisible(el)) continue;
        if (raw.indexOf(el) === -1) raw.push(el);
      }
    }

    // Tier 3: class-agnostic anchor-upward clustering for uncovered items
    var anchors = document.querySelectorAll(
      'a[href*="/feed/update/"], a[href*="/posts/"], a[href*="/pull/"], a[href*="/issues/"], a[href*="/jobs/view/"]'
    );
    var stopTags = { HTML: 1, BODY: 1, MAIN: 1, UL: 1, OL: 1, NAV: 1, HEADER: 1, FOOTER: 1, ASIDE: 1 };
    for (var a = 0; a < anchors.length; a += 1) {
      var anchor = anchors[a];
      if (isIgnoredHudNode(anchor) || !isElementVisible(anchor)) continue;
      var covered = raw.some(function (card) { return card.contains(anchor); });
      if (covered) continue;
      var cur = anchor.parentElement;
      var chosen = null;
      while (cur && !stopTags[cur.tagName]) {
        var role = (cur.getAttribute("role") || "").toLowerCase();
        var rect = cur.getBoundingClientRect();
        if (
          cur.tagName === "LI" ||
          cur.tagName === "ARTICLE" ||
          role === "listitem" ||
          role === "article"
        ) {
          chosen = cur;
          break;
        }
        if (rect.height >= 40 && rect.height <= 4000) {
          chosen = cur;
        }
        cur = cur.parentElement;
      }
      if (chosen && raw.indexOf(chosen) === -1) {
        raw.push(chosen);
      }
    }

    // Deduplicate nested containers: drop outer list wrappers containing >= 2 disjoint children
    var filtered = raw.filter(function (el) {
      var children = raw.filter(function (other) { return other !== el && el.contains(other); });
      return children.length < 2;
    });
    // Among single-card nested pairs, keep the outer card so metadata stays intact
    var finalCards = filtered.filter(function (el) {
      return !filtered.some(function (other) { return other !== el && other.contains(el); });
    });

    finalCards.sort(function (a, b) {
      var pos = a.compareDocumentPosition(b);
      if (pos & Node.DOCUMENT_POSITION_FOLLOWING) return -1;
      if (pos & Node.DOCUMENT_POSITION_PRECEDING) return 1;
      return 0;
    });
    return finalCards;
  }

  var maxItems = Number(ARGS.max_items || 50);
  if (!Number.isFinite(maxItems) || maxItems < 1) maxItems = 50;
  if (maxItems > 200) maxItems = 200;

  var cards = collectCards().slice(0, maxItems);
  var items = cards.map(function (card, idx) {
    var link = card.querySelector("a[href]");
    var itemId =
      card.getAttribute("data-urn") ||
      card.getAttribute("data-item-id") ||
      card.id ||
      "item-" + String(idx + 1);
    return {
      index: idx,
      item_id: itemId,
      text: cleanText(card.textContent).slice(0, 600),
      url: link ? unwrapUrl(link.getAttribute("href")) : null,
    };
  });

  var scrollEl = detectScrollContainer();
  return {
    status: "ok",
    action_id: ACTION_ID,
    title: TOOL_TITLE,
    risk_tier: RISK_TIER,
    url: String((window.location && window.location.href) || ""),
    scroll_container: scrollEl ? scrollEl.tagName.toLowerCase() : null,
    count: items.length,
    items: items,
  };
})();
"""
    else:
        hitl_block = (
            """
  var hitlToken = typeof ARGS.hitl_confirmation_token === "string"
    ? ARGS.hitl_confirmation_token.trim()
    : "";
  if (!dryRun && !hitlToken) {
    return {
      status: "hitl_confirmation_required",
      action_id: ACTION_ID,
      risk_tier: RISK_TIER,
      reason: "write_hitl requires dry_run=true preview or an explicit hitl_confirmation_token.",
    };
  }
"""
            if risk_tier == "write_hitl"
            else ""
        )
        body = f"""
  function isForbiddenSubmitTarget(el) {{
    if (!el) return true;
    var tag = (el.tagName || "").toUpperCase();
    var type = (el.getAttribute("type") || "").toLowerCase();
    if (tag === "INPUT" && (type === "submit" || type === "image" || type === "reset")) {{
      return true;
    }}
    if (tag === "BUTTON") {{
      if (type === "" || type === "submit") return true;
    }}
    var label = (
      (el.getAttribute("aria-label") || "") + " " + (el.textContent || "")
    ).trim();
    return /\\b(submit|apply\\s+now|send\\s+application|confirm\\s+and\\s+send|publish)\\b/i.test(
      label
    );
  }}

  function isSensitiveInput(el) {{
    var type = (el.getAttribute("type") || "").toLowerCase();
    if (type === "password" || type === "hidden" || type === "file") return true;
    var ac = (el.getAttribute("autocomplete") || "").toLowerCase();
    return /(^cc-|password|one-time-code)/.test(ac);
  }}

  function setNativeValue(el, value) {{
    var strVal = value == null ? "" : String(value);
    var prevVal = el.value;
    var proto =
      el instanceof HTMLTextAreaElement
        ? HTMLTextAreaElement.prototype
        : el instanceof HTMLSelectElement
          ? HTMLSelectElement.prototype
          : HTMLInputElement.prototype;
    var desc = Object.getOwnPropertyDescriptor(proto, "value");
    if (desc && typeof desc.set === "function") {{
      desc.set.call(el, strVal);
    }} else {{
      el.value = strVal;
    }}
    if (el._valueTracker && typeof el._valueTracker.setValue === "function") {{
      try {{
        el._valueTracker.setValue(prevVal);
      }} catch (_err) {{}}
    }}
    el.dispatchEvent(new Event("input", {{ bubbles: true, composed: true }}));
    el.dispatchEvent(new Event("change", {{ bubbles: true, composed: true }}));
    el.dispatchEvent(new FocusEvent("blur", {{ bubbles: true }}));
  }}

  function mountPreviewHud(summaryText) {{
    var hostId = "personal-os-copilot-hud";
    var host = document.getElementById(hostId);
    if (!host) {{
      host = document.createElement("div");
      host.id = hostId;
      host.setAttribute("data-pos-ignore", "1");
      document.documentElement.appendChild(host);
    }}
    var shadow = host.shadowRoot || host.attachShadow({{ mode: "open" }});
    while (shadow.firstChild) {{
      shadow.removeChild(shadow.firstChild);
    }}
    var style = document.createElement("style");
    style.textContent =
      ":host {{ all: initial; position: fixed; bottom: 16px; right: 16px; z-index: 2147483647; }}" +
      ".lctf-banner {{ font: 12px/1.4 system-ui, sans-serif; background: #111827; color: #f9fafb; " +
      "padding: 8px 12px; border-radius: 8px; box-shadow: 0 4px 16px rgba(0,0,0,0.25); }}";
    var banner = document.createElement("div");
    banner.className = "lctf-banner";
    banner.textContent = summaryText;
    shadow.appendChild(style);
    shadow.appendChild(banner);
  }}

  var dryRun = ARGS.dry_run !== false;
{hitl_block}
  var fieldValues =
    ARGS.field_values && typeof ARGS.field_values === "object"
      ? ARGS.field_values
      : {{}};
  var undoStack = Array.isArray(globalThis.__LCTF_UNDO__)
    ? globalThis.__LCTF_UNDO__
    : [];
  globalThis.__LCTF_UNDO__ = undoStack;

  var inputs = document.querySelectorAll("input, textarea, select");
  var planned = [];
  var applied = [];
  var skipped = [];

  for (var i = 0; i < inputs.length; i += 1) {{
    var el = inputs[i];
    if (isIgnoredHudNode(el) || !isElementVisible(el)) continue;
    var key = el.getAttribute("name") || el.id || "";
    if (!key || !Object.prototype.hasOwnProperty.call(fieldValues, key)) continue;
    if (isForbiddenSubmitTarget(el) || isSensitiveInput(el)) {{
      skipped.push({{ field: key, reason: "protected_or_sensitive_target" }});
      continue;
    }}
    if (el.value && String(el.value).trim().length > 0) {{
      skipped.push({{ field: key, reason: "preserved_existing_user_text" }});
      continue;
    }}
    var nextVal = String(fieldValues[key]);
    planned.push({{ field: key, prev: el.value || "", next_length: nextVal.length }});
    if (!dryRun) {{
      undoStack.push({{ element: el, previousValue: el.value || "" }});
      setNativeValue(el, nextVal);
      applied.push(key);
    }}
  }}

  if (ARGS.highlight_matches !== false) {{
    mountPreviewHud(
      TOOL_TITLE +
        " (" +
        (dryRun ? "dry-run" : "staged-draft") +
        "): " +
        String(planned.length) +
        " field(s) matched; final action stays manual."
    );
  }}

  var scrollEl = detectScrollContainer();
  return {{
    status: "ok",
    action_id: ACTION_ID,
    title: TOOL_TITLE,
    risk_tier: RISK_TIER,
    dry_run: dryRun,
    undo_available: undoStack.length > 0,
    scroll_container: scrollEl ? scrollEl.tagName.toLowerCase() : null,
    planned: planned,
    applied: applied,
    skipped: skipped,
  }};
}})();
"""
    return common_header + body


def render_test_fixture_html(tool_id: str, risk_tier: str, title: str) -> str:
    """Render deterministic local HTML fixture with HUD isolation & passive 0x0 iframe."""
    safe_title = (
        title.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    safe_id = (
        tool_id.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    if risk_tier == "read":
        main_content = """
    <main id="workspace">
      <ul class="results-list">
        <li data-urn="urn:demo:item:101" role="listitem">
          <article>
            <h2><a href="https://example.com/posts/101">First Sample Card</a></h2>
            <p><span aria-hidden="true">Visible SDUI text on item 101.</span></p>
          </article>
        </li>
        <li data-urn="urn:demo:item:102" role="listitem">
          <article>
            <h2><a href="/redir/redirect?url=https%3A%2F%2Fexample.org%2Fpaper">Second Sample Card</a></h2>
            <p>Short-link unwrap verification card.</p>
          </article>
        </li>
      </ul>
    </main>"""
    else:
        main_content = """
    <main id="workspace">
      <form id="sample-draft-form" action="/noop">
        <label for="candidate_name">Full Name</label>
        <input id="candidate_name" name="candidate_name" type="text" value="" />

        <label for="existing_note">Existing User Note (Must Not Overwrite)</label>
        <textarea id="existing_note" name="existing_note">Keep my existing text</textarea>

        <label for="secret_pin">Sensitive Password (Must Skip)</label>
        <input id="secret_pin" name="secret_pin" type="password" autocomplete="current-password" />

        <button id="final-submit-btn" type="submit">Submit Application</button>
      </form>
    </main>"""

    return f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>Fixture: {safe_title} ({safe_id})</title>
  </head>
  <body>
    <!-- Passive 0x0 telemetry frame: detectGate() MUST NOT false-positive on this -->
    <iframe
      title="passive-recaptcha-anchor"
      src="https://www.google.com/recaptcha/enterprise/anchor?k=demo"
      style="width: 0; height: 0; border: 0;"
    ></iframe>

    <!-- Shadow/HUD isolation container: extractors MUST skip [data-pos-ignore="1"] -->
    <div id="personal-os-copilot-hud" data-pos-ignore="1">
      <article data-urn="urn:hud:should-ignore">HUD overlay card</article>
    </div>
{main_content}
  </body>
</html>
"""


def render_local_python_stub(tool_id: str, title: str) -> str:
    return f'''#!/usr/bin/env python3
"""Local offline Python helper for {tool_id} ({title})."""
from __future__ import annotations

import json
import sys
from typing import Any


def run(payload: dict[str, Any]) -> dict[str, Any]:
    """Deterministic local transform; no external network I/O."""
    items = payload.get("items", [])
    if not isinstance(items, list):
        items = []
    return {{"action_id": {tool_id!r}, "status": "ok", "count": len(items), "items": items}}


if __name__ == "__main__":
    raw = sys.stdin.read().strip()
    data = json.loads(raw) if raw else {{}}
    print(json.dumps(run(data), ensure_ascii=False, indent=2))
'''


# ---------------------------------------------------------------------------
# Validation Engine
# ---------------------------------------------------------------------------


def _scan_text_with_rules(
    text: str,
    rel_file: str,
    rules: tuple[SecurityRule, ...],
    report: ValidationReport,
) -> None:
    for rule in rules:
        for match in rule.pattern.finditer(text):
            line_no = _line_number_for_offset(text, match.start())
            report.add_error(rule.rule_id, rel_file, rule.message, line=line_no)


def _scan_js_network_exfiltration(
    text: str, rel_file: str, report: ValidationReport
) -> None:
    for sink_name, pattern in JS_NETWORK_CALL_PATTERNS:
        for match in pattern.finditer(text):
            arg_expr = match.group(1).strip()
            line_no = _line_number_for_offset(text, match.start())
            literal = _extract_static_string_literal(arg_expr)
            if literal is None:
                report.add_error(
                    f"loopback_only_io.{sink_name.lower()}_dynamic_url",
                    rel_file,
                    f"Forbidden {sink_name}() with dynamic/unverifiable URL (must be literal loopback).",
                    line=line_no,
                )
            elif not _is_loopback_url(literal):
                report.add_error(
                    f"loopback_only_io.{sink_name.lower()}_remote_host",
                    rel_file,
                    f"Forbidden non-loopback {sink_name}() network exfiltration target.",
                    line=line_no,
                )

    for match in JS_UNVERIFIED_FETCH_REF_RE.finditer(text):
        line_no = _line_number_for_offset(text, match.start())
        report.add_error(
            "loopback_only_io.fetch_unverified_ref",
            rel_file,
            "Forbidden unverified aliased/indirect fetch reference.",
            line=line_no,
        )

    if JS_XHR_RE.search(text):
        open_matches = list(JS_XHR_OPEN_RE.finditer(text))
        if not open_matches:
            first_xhr = JS_XHR_RE.search(text)
            line_no = _line_number_for_offset(text, first_xhr.start()) if first_xhr else None
            report.add_error(
                "loopback_only_io.xhr_unverified",
                rel_file,
                "Forbidden XMLHttpRequest usage without provably loopback literal target.",
                line=line_no,
            )
        else:
            for match in open_matches:
                arg_expr = match.group(1).strip()
                line_no = _line_number_for_offset(text, match.start())
                literal = _extract_static_string_literal(arg_expr)
                if literal is None or not _is_loopback_url(literal):
                    report.add_error(
                        "loopback_only_io.xhr_remote_host",
                        rel_file,
                        "Forbidden non-loopback XMLHttpRequest target.",
                        line=line_no,
                    )


def _scan_python_network_exfiltration(
    text: str, rel_file: str, report: ValidationReport
) -> None:
    for sink_name, pattern in PYTHON_NETWORK_CALL_PATTERNS:
        for match in pattern.finditer(text):
            arg_expr = match.group(1).strip()
            line_no = _line_number_for_offset(text, match.start())
            literal = _extract_static_string_literal(arg_expr)
            if literal is None or not _is_loopback_url(literal):
                report.add_error(
                    f"loopback_only_io.python_{sink_name.replace('/', '_')}",
                    rel_file,
                    f"Forbidden non-loopback Python network call ({sink_name}).",
                    line=line_no,
                )


def _validate_manifest_schema(
    spec: Any, report: ValidationReport
) -> dict[str, Any] | None:
    spec_file = "spec.json"
    if not isinstance(spec, dict):
        report.add_error("schema.root_type", spec_file, "spec.json root must be a JSON object.")
        return None

    extra_keys = sorted(set(spec.keys()) - ALLOWED_TOP_LEVEL_KEYS)
    if extra_keys:
        report.add_error(
            "schema.additional_properties",
            spec_file,
            f"Unexpected top-level manifest keys: {', '.join(extra_keys)}.",
        )

    for key in REQUIRED_TOP_LEVEL_KEYS:
        if key not in spec:
            report.add_error(
                f"schema.required.{key}",
                spec_file,
                f"Missing required manifest field '{key}'.",
            )

    if spec.get("schema_version") != SCHEMA_VERSION:
        report.add_error(
            "schema.schema_version",
            spec_file,
            f"schema_version must be '{SCHEMA_VERSION}'.",
        )

    action_id = spec.get("action_id")
    if (
        not isinstance(action_id, str)
        or not (3 <= len(action_id) <= 96)
        or not ACTION_ID_RE.fullmatch(action_id)
    ):
        report.add_error(
            "schema.action_id",
            spec_file,
            "action_id must be a 3-96 char dot/kebab lowercase identifier (e.g., linkedin.saved-posts.extract).",
        )
    else:
        report.action_id = action_id

    pack = spec.get("pack")
    if (
        not isinstance(pack, str)
        or not (2 <= len(pack) <= 48)
        or not PACK_RE.fullmatch(pack)
    ):
        report.add_error(
            "schema.pack",
            spec_file,
            "pack must be a 2-48 char lowercase slug (e.g., linkedin, github, ats).",
        )
    else:
        report.pack = pack

    title = spec.get("title")
    if not isinstance(title, str) or not (3 <= len(title.strip()) <= 120):
        report.add_error(
            "schema.title",
            spec_file,
            "title must be a string between 3 and 120 characters.",
        )

    description = spec.get("description")
    if not isinstance(description, str) or not (10 <= len(description.strip()) <= 500):
        report.add_error(
            "schema.description",
            spec_file,
            "description must be a string between 10 and 500 characters.",
        )

    execution_mode = spec.get("execution_mode")
    if execution_mode not in ALLOWED_EXECUTION_MODES:
        report.add_error(
            "schema.execution_mode",
            spec_file,
            f"execution_mode must be one of {sorted(ALLOWED_EXECUTION_MODES)}.",
        )
    else:
        report.execution_mode = execution_mode

    risk_tier = spec.get("risk_tier")
    if risk_tier not in ALLOWED_RISK_TIERS:
        report.add_error(
            "schema.risk_tier",
            spec_file,
            f"risk_tier must be one of {sorted(ALLOWED_RISK_TIERS)}.",
        )
    else:
        report.risk_tier = risk_tier

    # target_hosts
    target_hosts = spec.get("target_hosts")
    if target_hosts is not None:
        if not isinstance(target_hosts, list):
            report.add_error(
                "schema.target_hosts",
                spec_file,
                "target_hosts must be an array of host strings.",
            )
        else:
            for idx, host in enumerate(target_hosts):
                if (
                    not isinstance(host, str)
                    or not (3 <= len(host) <= 128)
                    or not HOST_PATTERN_RE.fullmatch(host)
                ):
                    report.add_error(
                        "schema.target_hosts.item",
                        spec_file,
                        f"target_hosts[{idx}] must be a valid hostname/wildcard (3-128 chars).",
                    )
    if execution_mode == "chrome_devtools_recipe":
        if not isinstance(target_hosts, list) or len(target_hosts) == 0:
            report.add_error(
                "schema.target_hosts.required",
                spec_file,
                "target_hosts must be a non-empty list for chrome_devtools_recipe.",
            )

    # url_pattern
    url_pattern = spec.get("url_pattern")
    if url_pattern is not None:
        if not isinstance(url_pattern, str) or len(url_pattern) > 256:
            report.add_error(
                "schema.url_pattern",
                spec_file,
                "url_pattern must be a string up to 256 characters.",
            )

    # input_schema
    input_schema = spec.get("input_schema")
    if not isinstance(input_schema, dict):
        report.add_error(
            "schema.input_schema",
            spec_file,
            "input_schema must be a JSON Schema object.",
        )
    else:
        if input_schema.get("type") != "object":
            report.add_error(
                "schema.input_schema.type",
                spec_file,
                "input_schema.type must equal 'object'.",
            )
        if not isinstance(input_schema.get("properties"), dict):
            report.add_error(
                "schema.input_schema.properties",
                spec_file,
                "input_schema.properties must be an object.",
            )
        if "additionalProperties" in input_schema and not isinstance(
            input_schema["additionalProperties"], bool
        ):
            report.add_error(
                "schema.input_schema.additionalProperties",
                spec_file,
                "input_schema.additionalProperties must be a boolean.",
            )
        if "required" in input_schema:
            req_list = input_schema["required"]
            if not isinstance(req_list, list) or not all(
                isinstance(x, str) for x in req_list
            ):
                report.add_error(
                    "schema.input_schema.required",
                    spec_file,
                    "input_schema.required must be an array of strings.",
                )

    # Mode-specific fields
    if execution_mode == "chrome_devtools_recipe":
        js_src = spec.get("js_source")
        if not isinstance(js_src, str) or not js_src.strip():
            report.add_error(
                "schema.js_source.required",
                spec_file,
                "js_source is required for chrome_devtools_recipe.",
            )
    elif execution_mode == "local_pipeline":
        pipeline = spec.get("pipeline")
        if not isinstance(pipeline, list) or len(pipeline) == 0:
            report.add_error(
                "schema.pipeline.required",
                spec_file,
                "pipeline must be a non-empty step array for local_pipeline.",
            )

    if "pipeline" in spec:
        pipeline = spec["pipeline"]
        if not isinstance(pipeline, list) or len(pipeline) == 0:
            report.add_error(
                "schema.pipeline",
                spec_file,
                "pipeline must be a non-empty array of step objects.",
            )
        else:
            for idx, step in enumerate(pipeline):
                if not isinstance(step, dict):
                    report.add_error(
                        "schema.pipeline.step",
                        spec_file,
                        f"pipeline[{idx}] must be an object.",
                    )
                    continue
                step_id = step.get("step_id")
                op = step.get("op")
                if not isinstance(step_id, str) or len(step_id) < 2:
                    report.add_error(
                        "schema.pipeline.step_id",
                        spec_file,
                        f"pipeline[{idx}].step_id must be a string with minLength 2.",
                    )
                if op not in ALLOWED_PIPELINE_OPS:
                    report.add_error(
                        "schema.pipeline.op",
                        spec_file,
                        f"pipeline[{idx}].op must be one of {sorted(ALLOWED_PIPELINE_OPS)}.",
                    )
                if op == "invoke_action" and not (
                    isinstance(step.get("action_id"), str) and step["action_id"].strip()
                ):
                    report.add_error(
                        "schema.pipeline.invoke_action",
                        spec_file,
                        f"pipeline[{idx}] with op='invoke_action' must specify action_id.",
                    )
                if "params" in step and not isinstance(step["params"], dict):
                    report.add_error(
                        "schema.pipeline.params",
                        spec_file,
                        f"pipeline[{idx}].params must be an object.",
                    )

    # safety_invariants
    safety = spec.get("safety_invariants")
    if not isinstance(safety, dict):
        report.add_error(
            "schema.safety_invariants",
            spec_file,
            "safety_invariants must be an object.",
        )
    else:
        extra_safety = sorted(set(safety.keys()) - ALLOWED_SAFETY_KEYS)
        if extra_safety:
            report.add_error(
                "schema.safety_invariants.unknown_keys",
                spec_file,
                f"Unexpected safety_invariants keys: {', '.join(extra_safety)}.",
            )
        for key in REQUIRED_TRUE_SAFETY_KEYS:
            if safety.get(key) is not True:
                report.add_error(
                    f"schema.safety_invariants.{key}",
                    spec_file,
                    f"safety_invariants.{key} must be strictly true.",
                )
        for key in OPTIONAL_CONST_TRUE_SAFETY_KEYS:
            if key in safety and safety[key] is not True:
                report.add_error(
                    f"schema.safety_invariants.{key}",
                    spec_file,
                    f"safety_invariants.{key} must be true when present.",
                )
        for bool_key in ("hitl_confirmation_required", "undo_supported"):
            if bool_key in safety and not isinstance(safety[bool_key], bool):
                report.add_error(
                    f"schema.safety_invariants.{bool_key}",
                    spec_file,
                    f"safety_invariants.{bool_key} must be a boolean.",
                )
        if risk_tier == "write_hitl" and safety.get("hitl_confirmation_required") is not True:
            report.add_error(
                "policy.write_hitl.confirmation",
                spec_file,
                "risk_tier 'write_hitl' requires safety_invariants.hitl_confirmation_required = true.",
            )
        if risk_tier in ("preview", "write_hitl") and safety.get("undo_supported") is not True:
            report.add_error(
                "policy.mutating.undo",
                spec_file,
                f"risk_tier '{risk_tier}' requires safety_invariants.undo_supported = true.",
            )

    # examples
    if "examples" in spec:
        examples = spec["examples"]
        if not isinstance(examples, list):
            report.add_error(
                "schema.examples",
                spec_file,
                "examples must be an array of example objects.",
            )
        else:
            for idx, ex in enumerate(examples):
                if not isinstance(ex, dict):
                    report.add_error(
                        "schema.examples.item",
                        spec_file,
                        f"examples[{idx}] must be an object.",
                    )
                    continue
                if not isinstance(ex.get("title"), str) or not ex["title"].strip():
                    report.add_error(
                        "schema.examples.title",
                        spec_file,
                        f"examples[{idx}].title must be a non-empty string.",
                    )
                if not isinstance(ex.get("input"), dict):
                    report.add_error(
                        "schema.examples.input",
                        spec_file,
                        f"examples[{idx}].input must be an object.",
                    )
                if not isinstance(ex.get("expected_behavior"), str) or not ex[
                    "expected_behavior"
                ].strip():
                    report.add_error(
                        "schema.examples.expected_behavior",
                        spec_file,
                        f"examples[{idx}].expected_behavior must be a non-empty string.",
                    )

    return spec


def _resolve_contained_path(
    tool_dir: Path, rel_path: str, field_name: str, report: ValidationReport
) -> Path | None:
    raw = Path(rel_path)
    if raw.is_absolute():
        report.add_error(
            f"security.path_traversal.{field_name}",
            "spec.json",
            f"{field_name} must be a relative path inside the tool folder.",
        )
        return None
    resolved_root = tool_dir.resolve()
    candidate = (resolved_root / raw).resolve()
    try:
        candidate.relative_to(resolved_root)
    except ValueError:
        report.add_error(
            f"security.path_traversal.{field_name}",
            "spec.json",
            f"{field_name} escapes the tool directory boundary.",
        )
        return None
    if not candidate.is_file():
        report.add_error(
            f"schema.{field_name}.missing",
            "spec.json",
            f"Referenced {field_name} file does not exist: {rel_path}.",
        )
        return None
    return candidate


def _run_node_syntax_check(
    js_path: Path,
    rel_file: str,
    report: ValidationReport,
    *,
    skip_node_check: bool = False,
    require_node: bool = False,
    redact_details: bool = False,
) -> None:
    if skip_node_check:
        report.node_check = {"status": "skipped", "reason": "skip_node_check flag set"}
        return
    node_bin = shutil.which("node")
    if not node_bin:
        report.node_check = {"status": "skipped", "reason": "node binary not found on PATH"}
        if require_node:
            report.add_error(
                "syntax.node_missing",
                rel_file,
                "Node.js is required (--require-node) but 'node' was not found on PATH.",
            )
        else:
            report.add_warning(
                "syntax.node_missing",
                rel_file,
                "Node.js not found on PATH; skipped `node --check` syntax verification.",
            )
        return
    try:
        proc = subprocess.run(
            [node_bin, "--check", str(js_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        report.node_check = {"status": "error", "reason": str(exc)}
        report.add_error(
            "syntax.node_exec_failed",
            rel_file,
            f"Failed to execute `node --check`: {exc}",
        )
        return

    if proc.returncode == 0:
        report.node_check = {"status": "passed", "file": rel_file}
    else:
        stderr_lines = [ln.strip() for ln in proc.stderr.splitlines() if ln.strip()]
        summary = (
            "JavaScript syntax error detected by `node --check` (details redacted due to secret finding)."
            if redact_details
            else (
                "JavaScript syntax error detected by `node --check`: "
                + (stderr_lines[-1] if stderr_lines else "non-zero exit status")
            )
        )
        report.node_check = {"status": "failed", "file": rel_file, "returncode": proc.returncode}
        report.add_error("syntax.js_invalid", rel_file, summary)


def validate_tool(
    target: Path,
    *,
    skip_node_check: bool = False,
    require_node: bool = False,
) -> ValidationReport:
    """Validate a tool directory (containing spec.json) or a direct spec.json path."""
    resolved = target.resolve()
    if resolved.is_file() and resolved.name == "spec.json":
        tool_dir = resolved.parent
        spec_path = resolved
    else:
        tool_dir = resolved
        spec_path = tool_dir / "spec.json"

    report = ValidationReport(tool_dir=str(tool_dir), spec_path=str(spec_path))

    if not spec_path.is_file():
        report.add_error(
            "schema.spec_missing",
            "spec.json",
            f"Manifest spec.json not found in {tool_dir}.",
        )
        return report

    try:
        spec_text = spec_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        report.add_error(
            "schema.spec_unreadable",
            "spec.json",
            f"Unable to read spec.json as UTF-8: {exc}",
        )
        return report

    # Secret scan on raw spec text (zero secret echoes)
    _scan_text_with_rules(spec_text, "spec.json", SECRET_PATTERNS, report)

    try:
        spec_data = json.loads(spec_text)
    except json.JSONDecodeError as exc:
        report.add_error(
            "schema.json_parse",
            "spec.json",
            f"Invalid JSON in spec.json (line {exc.lineno}, col {exc.colno}): {exc.msg}",
            line=exc.lineno,
        )
        return report

    spec = _validate_manifest_schema(spec_data, report)
    if spec is None:
        return report

    # Anti-abuse scan on manifest string values (avoids false positives on invariant key names)
    for field_path, text_val in _iter_spec_strings(spec):
        for rule in SHARED_ANTI_ABUSE_RULES:
            if rule.pattern.search(text_val):
                report.add_error(
                    rule.rule_id,
                    "spec.json",
                    f"{rule.message} (in manifest field '{field_path}')",
                )

    # Validate js_source if present
    js_src = spec.get("js_source")
    if isinstance(js_src, str) and js_src.strip():
        js_path = _resolve_contained_path(tool_dir, js_src, "js_source", report)
        if js_path is not None:
            rel_js = js_path.relative_to(tool_dir.resolve()).as_posix()
            try:
                js_text = js_path.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeDecodeError) as exc:
                report.add_error(
                    "schema.js_unreadable",
                    rel_js,
                    f"Unable to read JS handler as UTF-8: {exc}",
                )
            else:
                prior_secret_count = sum(
                    1 for e in report.errors if e.rule_id.startswith("no_hardcoded_secrets.")
                )
                # Defense-in-depth: scan BOTH raw JS (immune to regex/template comment-masking
                # bypasses like `/a\/*/` or `/https?:\/\//`) AND inline-comment-collapsed JS
                # (catches obfuscated sinks like `eval/*x*/("1")` or `document/*x*/.cookie`).
                js_inline_collapsed = _collapse_inline_block_comments(js_text)
                scan_views = (
                    (js_text,)
                    if js_inline_collapsed == js_text
                    else (js_text, js_inline_collapsed)
                )
                for view in scan_views:
                    _scan_text_with_rules(view, rel_js, JS_SECURITY_RULES, report)
                    _scan_js_network_exfiltration(view, rel_js, report)
                _scan_text_with_rules(js_text, rel_js, SHARED_ANTI_ABUSE_RULES, report)
                _scan_text_with_rules(js_text, rel_js, SECRET_PATTERNS, report)
                if not re.search(r"^\s*(?!//|\*).*?\bdetectGate\s*\(", js_text, re.MULTILINE):
                    report.add_warning(
                        "best_practice.missing_detect_gate",
                        rel_js,
                        "Handler does not reference detectGate(); ensure authwall/CAPTCHA halting is enforced.",
                    )
                has_js_secret = (
                    sum(1 for e in report.errors if e.rule_id.startswith("no_hardcoded_secrets."))
                    > prior_secret_count
                )
                _run_node_syntax_check(
                    js_path,
                    rel_js,
                    report,
                    skip_node_check=skip_node_check,
                    require_node=require_node,
                    redact_details=has_js_secret,
                )

    # Validate python_source if present
    py_src = spec.get("python_source")
    if isinstance(py_src, str) and py_src.strip():
        py_path = _resolve_contained_path(tool_dir, py_src, "python_source", report)
        if py_path is not None:
            rel_py = py_path.relative_to(tool_dir.resolve()).as_posix()
            try:
                py_text = py_path.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeDecodeError) as exc:
                report.add_error(
                    "schema.python_unreadable",
                    rel_py,
                    f"Unable to read Python helper as UTF-8: {exc}",
                )
            else:
                _scan_text_with_rules(py_text, rel_py, PYTHON_SECURITY_RULES, report)
                _scan_text_with_rules(py_text, rel_py, SHARED_ANTI_ABUSE_RULES, report)
                _scan_text_with_rules(py_text, rel_py, SECRET_PATTERNS, report)
                _scan_python_network_exfiltration(py_text, rel_py, report)
                try:
                    compile(py_text, str(py_path), "exec")
                except SyntaxError as exc:
                    report.add_error(
                        "syntax.python_invalid",
                        rel_py,
                        f"Python syntax error at line {exc.lineno}: {exc.msg}",
                        line=exc.lineno,
                    )

    return report


# ---------------------------------------------------------------------------
# Registry Discovery & Listing
# ---------------------------------------------------------------------------


def discover_tools(registry_dir: Path) -> list[Path]:
    """Find all spec.json manifests inside registry_dir deterministically."""
    root = registry_dir.resolve()
    if not root.exists():
        return []
    found: list[Path] = []
    for spec_path in root.rglob("spec.json"):
        rel_parts = spec_path.relative_to(root).parts
        if any(part.startswith(".") or part == "__pycache__" for part in rel_parts):
            continue
        found.append(spec_path)
    found.sort(key=lambda p: p.relative_to(root).as_posix())
    return found


def list_registry_tools(
    registry_dir: Path,
    *,
    run_validate: bool = False,
    pack_filter: str | None = None,
    risk_filter: str | None = None,
) -> list[dict[str, Any]]:
    root = registry_dir.resolve()
    entries: list[dict[str, Any]] = []
    for spec_path in discover_tools(root):
        rel_dir = spec_path.parent.relative_to(root).as_posix()
        record: dict[str, Any] = {
            "action_id": None,
            "pack": None,
            "execution_mode": None,
            "risk_tier": None,
            "title": None,
            "path": rel_dir if rel_dir != "." else spec_path.parent.name,
        }
        try:
            data = json.loads(spec_path.read_text(encoding="utf-8-sig"))
            if isinstance(data, dict):
                record["action_id"] = data.get("action_id")
                record["pack"] = data.get("pack")
                record["execution_mode"] = data.get("execution_mode")
                record["risk_tier"] = data.get("risk_tier")
                record["title"] = data.get("title")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            record["title"] = "<unreadable spec.json>"

        if pack_filter and record["pack"] != pack_filter:
            continue
        if risk_filter and record["risk_tier"] != risk_filter:
            continue

        if run_validate:
            v_report = validate_tool(spec_path.parent)
            record["valid"] = v_report.valid
            record["error_count"] = len(v_report.errors)
            record["warning_count"] = len(v_report.warnings)

        entries.append(record)

    entries.sort(key=lambda r: (str(r.get("action_id") or ""), str(r.get("path") or "")))
    return entries


def format_markdown_table(entries: list[dict[str, Any]], include_validation: bool) -> str:
    if not entries:
        return "_No registered tools found._"
    headers = ["Action ID", "Pack", "Mode", "Risk Tier", "Title", "Path"]
    if include_validation:
        headers.append("Validation")
    sep = ["---"] * len(headers)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(sep) + " |",
    ]

    def esc(val: Any) -> str:
        return str(val if val is not None else "-").replace("|", "\\|").replace("\n", " ")

    for item in entries:
        row = [
            esc(item.get("action_id")),
            esc(item.get("pack")),
            esc(item.get("execution_mode")),
            esc(item.get("risk_tier")),
            esc(item.get("title")),
            esc(item.get("path")),
        ]
        if include_validation:
            status = "PASS" if item.get("valid") else f"FAIL ({item.get('error_count', 0)} errors)"
            row.append(status)
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Subcommand Handlers
# ---------------------------------------------------------------------------


def cmd_scaffold(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir).resolve()
    tool_id = args.tool_id.strip()
    pack = (args.pack or tool_id.split(".", 1)[0]).strip()
    execution_mode = args.execution_mode
    risk_tier = args.risk_tier
    title = (args.title or _default_title_from_id(tool_id)).strip()
    description = (
        args.description
        or f"Governed {risk_tier} action for {tool_id} via {execution_mode}."
    ).strip()
    url_pattern = args.url_pattern.strip() if args.url_pattern else None
    target_hosts = _parse_sites(args.site, url_pattern)

    # Pre-flight input checks before touching disk
    pre_errors: list[str] = []
    if not (3 <= len(tool_id) <= 96) or not ACTION_ID_RE.fullmatch(tool_id):
        pre_errors.append(
            f"Invalid --tool-id '{tool_id}': must match ^[a-z][a-z0-9]*(?:[.-][a-z0-9]+)+$ (3-96 chars)."
        )
    if not (2 <= len(pack) <= 48) or not PACK_RE.fullmatch(pack):
        pre_errors.append(
            f"Invalid --pack '{pack}': must match ^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$ (2-48 chars)."
        )
    if not (3 <= len(title) <= 120):
        pre_errors.append("Invalid --title: must be 3-120 characters.")
    if not (10 <= len(description) <= 500):
        pre_errors.append("Invalid --description: must be 10-500 characters.")
    if execution_mode == "chrome_devtools_recipe" and not target_hosts:
        pre_errors.append(
            "chrome_devtools_recipe requires at least one --site (or a hostname in --url-pattern)."
        )
    for host in target_hosts:
        if not HOST_PATTERN_RE.fullmatch(host):
            pre_errors.append(f"Invalid host pattern in --site: '{host}'.")

    # Anti-abuse & secret pre-flight on CLI arguments
    for field_name, val in (
        ("tool_id", tool_id),
        ("title", title),
        ("description", description),
        ("url_pattern", url_pattern or ""),
    ):
        for rule in SHARED_ANTI_ABUSE_RULES + SECRET_PATTERNS:
            if rule.pattern.search(val):
                pre_errors.append(f"Blocked by {rule.rule_id} in --{field_name}: {rule.message}")

    if pre_errors:
        if args.json:
            print(json.dumps({"ok": False, "errors": pre_errors}, ensure_ascii=False, indent=2))
        else:
            for err in pre_errors:
                print(f"ERROR: {err}", file=sys.stderr)
        return 1

    manifest = build_manifest(
        tool_id=tool_id,
        pack=pack,
        title=title,
        description=description,
        execution_mode=execution_mode,
        risk_tier=risk_tier,
        target_hosts=target_hosts,
        url_pattern=url_pattern,
    )

    files_to_write: dict[Path, str] = {
        out_dir / "spec.json": json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    }
    if execution_mode == "chrome_devtools_recipe":
        files_to_write[out_dir / "handler.js"] = render_handler_js(tool_id, risk_tier, title)
        files_to_write[out_dir / "test_fixture.html"] = render_test_fixture_html(
            tool_id, risk_tier, title
        )
    elif execution_mode == "local_python":
        files_to_write[out_dir / "handler.py"] = render_local_python_stub(tool_id, title)

    existing = [p for p in files_to_write if p.exists()]
    if existing and not args.force:
        msg = (
            "Refusing to overwrite existing file(s) without --force: "
            + ", ".join(p.name for p in existing)
        )
        if args.json:
            print(json.dumps({"ok": False, "errors": [msg]}, ensure_ascii=False, indent=2))
        else:
            print(f"ERROR: {msg}", file=sys.stderr)
        return 1

    written: list[str] = []
    for path, content in files_to_write.items():
        atomic_write_text(path, content)
        written.append(str(path))

    validation = validate_tool(out_dir)
    result = {
        "ok": validation.valid,
        "action_id": tool_id,
        "execution_mode": execution_mode,
        "risk_tier": risk_tier,
        "out_dir": str(out_dir),
        "files_written": written,
        "validation": validation.to_dict(),
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[SCAFFOLDED] {tool_id} ({execution_mode}, {risk_tier}) -> {out_dir}")
        for w in written:
            print(f"  + {w}")
        v_status = "PASS" if validation.valid else "FAIL"
        print(
            f"  Validation: {v_status} "
            f"(errors={len(validation.errors)}, warnings={len(validation.warnings)}, "
            f"node_check={validation.node_check.get('status')})"
        )
    return 0 if validation.valid else 1


def cmd_validate(args: argparse.Namespace) -> int:
    report = validate_tool(
        Path(args.target),
        skip_node_check=args.skip_node_check,
        require_node=args.require_node,
    )
    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        status = "VALID" if report.valid else "INVALID"
        label = report.action_id or report.tool_dir
        print(
            f"[{status}] {label} "
            f"(errors={len(report.errors)}, warnings={len(report.warnings)}, "
            f"node_check={report.node_check.get('status')})"
        )
        for err in report.errors:
            loc = f"{err.file}:{err.line}" if err.line else err.file
            print(f"  ERROR [{err.rule_id}] {loc}: {err.message}")
        for warn in report.warnings:
            loc = f"{warn.file}:{warn.line}" if warn.line else warn.file
            print(f"  WARN  [{warn.rule_id}] {loc}: {warn.message}")
    return 0 if report.valid else 1


def cmd_list(args: argparse.Namespace) -> int:
    registry_dir = Path(args.registry_dir)
    if not registry_dir.exists() or not registry_dir.is_dir():
        err_msg = f"Registry directory does not exist: {registry_dir}"
        if args.format == "json" or args.json:
            print(json.dumps({"ok": False, "error": err_msg, "tools": []}, ensure_ascii=False, indent=2))
        else:
            print(f"ERROR: {err_msg}", file=sys.stderr)
        return 1

    entries = list_registry_tools(
        registry_dir,
        run_validate=args.validate,
        pack_filter=args.pack,
        risk_filter=args.risk_tier,
    )
    all_valid = all(item.get("valid", True) for item in entries) if args.validate else True
    out_format = "json" if args.json else args.format

    if out_format == "markdown":
        print(format_markdown_table(entries, include_validation=args.validate))
    else:
        payload: dict[str, Any] = {
            "registry_dir": str(registry_dir.resolve()),
            "count": len(entries),
            "validated": args.validate,
            "tools": entries,
        }
        if args.validate:
            payload["all_valid"] = all_valid
        print(json.dumps(payload, ensure_ascii=False, indent=2))

    return 0 if all_valid else 1


# ---------------------------------------------------------------------------
# Argument Parser & Entrypoint
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chrome_tool_factory.py",
        description="Scaffold, security-validate, and list governed live Chrome DevTools tools.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # scaffold
    p_scaf = sub.add_parser(
        "scaffold",
        help="Scaffold a governed browser recipe or local pipeline tool bundle.",
    )
    p_scaf.add_argument("--out-dir", required=True, help="Target directory for the tool bundle.")
    p_scaf.add_argument(
        "--tool-id",
        "--action-id",
        dest="tool_id",
        required=True,
        help="Namespaced tool/action ID (e.g., linkedin.saved-posts.extract).",
    )
    p_scaf.add_argument(
        "--site",
        action="append",
        help="Allowed host pattern (repeatable or comma-separated, e.g., www.linkedin.com).",
    )
    p_scaf.add_argument("--pack", help="Domain/site pack slug (defaults to prefix of --tool-id).")
    p_scaf.add_argument(
        "--risk-tier",
        choices=sorted(ALLOWED_RISK_TIERS),
        default="read",
        help="Risk tier policy (default: read).",
    )
    p_scaf.add_argument(
        "--execution-mode",
        choices=sorted(ALLOWED_EXECUTION_MODES),
        default="chrome_devtools_recipe",
        help="Execution mode (default: chrome_devtools_recipe).",
    )
    p_scaf.add_argument("--title", help="Human-readable tool title (3-120 chars).")
    p_scaf.add_argument("--description", help="Concise tool description (10-500 chars).")
    p_scaf.add_argument("--url-pattern", help="Optional URL match pattern for tab suggestions.")
    p_scaf.add_argument(
        "--force",
        action="store_true",
        help="Allow overwriting existing files in --out-dir.",
    )
    p_scaf.add_argument("--json", action="store_true", help="Emit JSON summary.")
    p_scaf.set_defaults(func=cmd_scaffold)

    # validate
    p_val = sub.add_parser(
        "validate",
        help="Validate manifest schema, security guardrails, and JS syntax (`node --check`).",
    )
    p_val.add_argument("target", help="Tool directory containing spec.json or path to spec.json.")
    p_val.add_argument("--json", action="store_true", help="Emit structured JSON report.")
    p_val.add_argument(
        "--skip-node-check",
        action="store_true",
        help="Skip `node --check` syntax verification.",
    )
    p_val.add_argument(
        "--require-node",
        action="store_true",
        help="Fail validation if `node` is not installed on PATH.",
    )
    p_val.set_defaults(func=cmd_validate)

    # list
    p_list = sub.add_parser(
        "list",
        help="List all registered tools inside a registry directory.",
    )
    p_list.add_argument(
        "--registry-dir",
        required=True,
        help="Root directory containing tool subdirectories with spec.json manifests.",
    )
    p_list.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="Output format (default: json).",
    )
    p_list.add_argument(
        "--json",
        action="store_true",
        help="Shorthand for --format json.",
    )
    p_list.add_argument(
        "--validate",
        action="store_true",
        help="Validate every listed tool and include pass/fail status.",
    )
    p_list.add_argument("--pack", help="Filter listed tools by pack slug.")
    p_list.add_argument(
        "--risk-tier",
        choices=sorted(ALLOWED_RISK_TIERS),
        help="Filter listed tools by risk_tier.",
    )
    p_list.set_defaults(func=cmd_list)

    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
