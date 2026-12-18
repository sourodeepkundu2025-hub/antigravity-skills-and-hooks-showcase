#!/usr/bin/env python3
"""Deterministic prompt router and local USD 100 emergency-budget preflight.

The tool does not call an AI model and does not store prompt text. Provider
Usage/Billing remains the financial source of truth.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from validate_result import validate as validate_result_payload


HARD_LIMIT_USD = 100.0
OPERATING_USD = 85.0
RESERVE_USD = 15.0
_NOW_INIT = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
BUDGET_WINDOW_START = (
    datetime.fromisoformat(os.environ["LOW_TOKEN_WINDOW_START"])
    if os.environ.get("LOW_TOKEN_WINDOW_START")
    else _NOW_INIT - timedelta(days=1)
)
BUDGET_WINDOW_END = (
    datetime.fromisoformat(os.environ["LOW_TOKEN_WINDOW_END"])
    if os.environ.get("LOW_TOKEN_WINDOW_END")
    else _NOW_INIT + timedelta(days=29)
)
BUDGET_WINDOW_ID = f"budget-100usd-{BUDGET_WINDOW_START.date().isoformat()}-to-{BUDGET_WINDOW_END.date().isoformat()}"
STATE_DIR = Path(__file__).resolve().parents[1] / "state"
DEFAULT_LEDGER = STATE_DIR / "budget_ledger.jsonl"
DEFAULT_RECONCILIATION = STATE_DIR / "billing_reconciliation.json"

CATEGORY_CAPS_USD = {
    "regulated-compliance": 25.0,
    "research-patent": 20.0,
    "engineering": 15.0,
    "portfolio": 5.0,
    "agent-system": 5.0,
    "tools": 15.0,
}
MODEL_CAPS_USD = {
    "gpt-6.1-sol": 85.0,
    "gpt-6-sol": 85.0,
    "gpt-6-astra": 85.0,
    "gpt-6-luna": 50.0,
    "gpt-5.6-luna": 50.0,
    "gpt-5.6-terra": 30.0,
    "gpt-5.6-sol": 5.0,
}
LANE_CAPS = {
    "direct": 4.0,
    "delta-sync": 0.0,
    "routine": 10.0,
    "standard": 35.0,
    "verified": 70.0,
    "frontier": 120.0,
}
TOOL_CAPS = {"direct": 1, "delta-sync": 4, "routine": 2, "standard": 4, "verified": 6, "frontier": 4}
FIXED_FEATURE_CREDITS = {"none": 0.0, "agent-mode": 30.0, "deep-research": 50.0}

CATEGORY_TERMS = {
    "regulated-compliance": {
        "compliance", "regulated", "audit-trail", "change-control", "policy-doc", "safety-spec", "traceability", "qms", "issue-tracker",
    },
    "research-patent": {
        "research", "paper", "literature", "dataset", "experiment", "patent", "prior art", "claim",
        "novelty", "invention", "idf-b", "disclosure", "manuscript",
    },
    "agent-system": {
        "agent", "agents", "skill", "skills", "orchestration", "orchestrator", "war-room", "subagent",
        "routing", "prompt router", "workflow automation",
    },
    "portfolio": {
        "product-showcase", "portfolio", "pitch", "product idea", "product brief", "executive description", "business idea",
    },
    "engineering": {
        "sample-app", "service-kit", "repository", "repo", "code", "bug", "implement", "build", "test", "api",
        "frontend", "backend", "refactor", "debug", "deploy", "architecture",
    },
}

DIRECT_TERMS = {"what is", "explain", "how do", "status", "where is", "rename", "translate", "fix typo"}
DELTA_TERMS = {"status", "delta", "daily check", "refresh", "what changed", "updates"}
ROUTINE_TERMS = {"locate", "find", "extract", "format", "list", "normalize", "summarize one", "check path"}
STANDARD_TERMS = {
    "implement", "architecture", "synthesis", "research", "refactor", "design", "document", "debug", "analyze",
    "deep dive", "create", "draft", "write", "generate", "prepare", "build",
}
VERIFIED_TERMS = {"security", "release", "regulated", "patient", "clinical", "patent", "claim", "controlled document", "auth", "production"}
PATENT_TERMS = {"patent", "prior art", "claim", "novelty", "invention", "idf-b", "disclosure"}
RESEARCH_TERMS = {"research", "paper", "literature", "dataset", "experiment", "manuscript", "deep dive"}
QUANTUM_TERMS = {
    "quantum", "qml", "qiskit", "pennylane", "qcnn", "qnn", "vqc", "qsvc", "qgan", "qubit",
    "quantum circuit", "quantum kernel", "aer", "quantum simulator", "qpu", "ibm quantum", "braket", "qubo",
}
REVIEW_TERMS = {
    "review", "reviewer", "critique", "critic", "audit", "evaluate", "assess", "referee", "peer review",
    "validate results", "paper readiness", "publication readiness",
}
PAPER_PRESENTATION_TERMS = {
    "paper", "manuscript", "journal", "presentation", "slides", "slide deck", "figure", "figures", "poster",
}
FRESH_WEB_TERMS = {
    "current literature", "latest literature", "latest research", "current research", "recent evidence",
    "latest evidence", "state of the art", "state-of-the-art", "web research", "deep research",
}
APP_PROJECT_TERMS = {"sample-app", "service-kit"}
PORTFOLIO_TERMS = {"product-showcase", "portfolio", "pitch", "product brief", "executive description"}

PROFILE_BY_CATEGORY = {
    "regulated-compliance": "regulated-compliance",
    "research-patent": "research-patent",
    "engineering": "code-engineering",
    "portfolio": "portfolio",
    "agent-system": "agent-system",
    "tools": "tools",
}

AGENTS_BY_LANE = {
    "direct": [],
    "delta-sync": [],
    "routine": ["low-token-context-curator"],
    "standard": ["low-token-domain-executor"],
    "verified": ["low-token-domain-executor", "low-token-quality-gate"],
    "frontier": ["low-token-frontier-judge"],
}

MODEL_BY_LANE = {
    "direct": "current-agent",
    "delta-sync": "none",
    "routine": "gpt-6-luna",
    "standard": "gpt-6.1-sol",
    "verified": "gpt-6.1-sol",
    "frontier": "gpt-6.1-sol",
}

EFFORT_BY_LANE = {
    "direct": "current",
    "delta-sync": "none",
    "routine": "max",
    "standard": "medium",
    "verified": "medium",
    "frontier": "max",
}


def now() -> datetime:
    return datetime.now().astimezone()


def month_now() -> str:
    return now().strftime("%Y-%m")


def budget_period(args: argparse.Namespace) -> str:
    return BUDGET_WINDOW_ID


def emergency_window_active(args: argparse.Namespace) -> bool:
    return BUDGET_WINDOW_START <= now() < BUDGET_WINDOW_END


def contains_any(text: str, terms: set[str]) -> bool:
    return any(term in text for term in terms)


def contains_direct_intent(text: str) -> bool:
    return any(re.search(rf"\b{re.escape(term)}\b", text) for term in DIRECT_TERMS)


def classify_prompt(prompt: str, force_frontier: bool = False, delta_result: str = "pending", mode: str = "auto") -> dict:
    text = " ".join(prompt.lower().split())
    is_quantum = contains_any(text, QUANTUM_TERMS)
    is_review = contains_any(text, REVIEW_TERMS)
    is_paper_presentation = contains_any(text, PAPER_PRESENTATION_TERMS)
    if contains_any(text, CATEGORY_TERMS["regulated-compliance"]):
        category, project = "regulated-compliance", "regulated-workspace"
    elif contains_any(text, PATENT_TERMS):
        category, project = "research-patent", "research-patent"
    elif is_quantum:
        category, project = "research-patent", "hqfl-qnet" if "hqfl-qnet" in text or "hqfl qnet" in text else "quantum-research"
    elif contains_any(text, APP_PROJECT_TERMS):
        category, project = "engineering", "sample-app-service"
    elif contains_any(text, PORTFOLIO_TERMS):
        category, project = "portfolio", "product-portfolio"
    elif contains_any(text, CATEGORY_TERMS["agent-system"]):
        category, project = "agent-system", "agent-system"
    elif contains_any(text, RESEARCH_TERMS):
        category, project = "research-patent", "research-patent"
    else:
        category, project = "engineering", "general"
    if is_quantum and is_review:
        task_type = "quantum-review"
    elif contains_any(text, PATENT_TERMS):
        task_type = "patent"
    elif is_quantum:
        task_type = "quantum-research"
    elif is_review and is_paper_presentation:
        task_type = "paper-presentation-review"
    elif contains_any(text, RESEARCH_TERMS):
        task_type = "research"
    elif contains_any(text, CATEGORY_TERMS["agent-system"]):
        task_type = "agent-system"
    elif contains_any(text, PORTFOLIO_TERMS):
        task_type = "product"
    else:
        task_type = "engineering"
    profile = PROFILE_BY_CATEGORY[category]

    word_count = len(text.split())
    is_delta = category == "regulated-compliance" and contains_any(text, DELTA_TERMS)
    if mode == "sol-surgical":
        force_frontier = True
    if force_frontier:
        lane = "frontier"
    elif is_delta and delta_result in {"pending", "no-change"}:
        lane = "delta-sync"
    elif is_delta and delta_result == "changed":
        lane = "verified"
    elif task_type in {"quantum-review", "paper-presentation-review"}:
        lane = "verified"
    elif contains_any(text, VERIFIED_TERMS) or category == "regulated-compliance":
        lane = "verified"
    elif word_count <= 12 and contains_direct_intent(text) and not contains_any(text, {"create", "build", "draft", "design", "write", "generate", "prepare", "implement"}):
        lane = "direct"
    elif contains_any(text, ROUTINE_TERMS):
        lane = "routine"
    elif contains_any(text, STANDARD_TERMS):
        lane = "standard"
    else:
        lane = "routine"

    risk = "routine"
    if lane in {"standard"}:
        risk = "consequential"
    if lane == "verified":
        risk = "regulated" if category == "regulated-compliance" else "consequential"
    if lane == "frontier":
        risk = "critical"

    source_required = lane != "direct" and profile in {"regulated-compliance", "research-patent", "code-engineering"}
    required_attestations = []
    if task_type in {"research", "patent", "quantum-review", "quantum-research", "paper-presentation-review"}:
        required_attestations.append("search-scope-defined")

    operating_mode = "sol-surgical" if lane == "frontier" else "economy-uplift"
    amplifiers = ["compiled task card", "bounded evidence packet", "deterministic tools before prose"]
    if lane in {"verified", "frontier"}:
        amplifiers.append("independent gap-only verification")
    if lane == "frontier":
        amplifiers.extend(["one unresolved decision only", "maximum 6K evidence context", "one Sol call"])
    else:
        amplifiers.append("one bounded repair pass before escalation")

    agents = list(AGENTS_BY_LANE[lane])
    output_depth = "standard"
    target_output_tokens = 2200 if lane in {"standard", "verified"} else 1200
    review_plan = {}
    if lane == "frontier":
        output_depth = "frontier-decision"
        target_output_tokens = 1800
        agents = ["low-token-frontier-judge"]
    elif task_type == "quantum-review":
        output_depth = "deep-review"
        target_output_tokens = 4500
        agents = ["low-token-quantum-results-reviewer"]
        if is_paper_presentation:
            agents.append("low-token-paper-presentation-critic")
        else:
            agents.append("low-token-quality-gate")
        review_plan = {
            "mode": "sequential-gap-only",
            "primary_role": agents[0],
            "primary_output_token_cap": 3600,
            "verification_role": agents[1],
            "verification_output_token_cap": 900,
            "expected_run_count": 2,
            "distinct_executor_ids_required": True,
            "bundle_verification_required": True,
        }
    elif task_type == "paper-presentation-review":
        output_depth = "deep-review"
        target_output_tokens = 4000
        agents = ["low-token-paper-presentation-critic", "low-token-quality-gate"]
        review_plan = {
            "mode": "sequential-gap-only",
            "primary_role": agents[0],
            "primary_output_token_cap": 3200,
            "verification_role": agents[1],
            "verification_output_token_cap": 800,
            "expected_run_count": 2,
            "distinct_executor_ids_required": True,
            "bundle_verification_required": True,
        }

    return {
        "category": category,
        "project": project,
        "task_type": task_type,
        "profile": profile,
        "risk": risk,
        "lane": lane,
        "model": MODEL_BY_LANE[lane],
        "reasoning_effort": EFFORT_BY_LANE[lane],
        "agents": agents,
        "requires_model_call": MODEL_BY_LANE[lane] != "none",
        "source_reference_required": source_required,
        "required_attestations": required_attestations,
        "variable_credit_cap": LANE_CAPS[lane],
        "max_tool_calls": TOOL_CAPS[lane],
        "delta_result": delta_result,
        "web_required_inferred": contains_any(text, FRESH_WEB_TERMS),
        "operating_mode": operating_mode,
        "quality_amplifiers": amplifiers,
        "output_depth": output_depth,
        "target_output_tokens": target_output_tokens,
        "review_plan": review_plan,
    }


def read_ledger(path: Path, month: str) -> tuple[float, dict[str, float], dict[str, float]]:
    total = 0.0
    by_category: dict[str, float] = {}
    by_model: dict[str, float] = {}
    if not path.exists():
        return total, by_category, by_model
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("month") != month:
                continue
            credits = max(0.0, float(row.get("credits", 0) or 0))
            total += credits
            category = str(row.get("category", ""))
            model = str(row.get("model", ""))
            by_category[category] = by_category.get(category, 0.0) + credits
            by_model[model] = by_model.get(model, 0.0) + credits
    return total, by_category, by_model


def read_reconciliation(path: Path, month: str) -> dict:
    try:
        row = json.loads(path.read_text(encoding="utf-8"))
        reconciled_at = datetime.fromisoformat(str(row["reconciled_at"]))
        if reconciled_at.tzinfo is None:
            reconciled_at = reconciled_at.astimezone()
        artifact_path = Path(str(row["source_artifact_path"]))
        artifact_hash = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
        row["source_artifact_valid"] = artifact_hash == str(row["source_artifact_sha256"]).lower()
        row["fresh"] = (
            now() - reconciled_at <= timedelta(hours=24)
            and row.get("month") == month
            and row["source_artifact_valid"]
        )
        row["credits_per_usd"] = float(row.get("credits_per_usd", 0) or 0)
        row["billing_used_credits"] = max(0.0, float(row.get("billing_used_credits", 0) or 0))
        return row
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        return {
            "fresh": False,
            "credits_per_usd": 0.0,
            "billing_used_credits": 0.0,
            "source_reference": "",
            "source_artifact_valid": False,
        }


def validate_reserve_approval(path_text: str, expected_reason: str) -> tuple[list[str], dict]:
    if not path_text.strip():
        return ["reserve use requires --reserve-approval with a user-approved evidence artifact"], {}
    try:
        body, file_hash = read_verified_json(path_text, "reserve approval")
        approved_at = datetime.fromisoformat(str(body["approved_at"]))
        if approved_at.tzinfo is None:
            approved_at = approved_at.astimezone()
    except (OSError, KeyError, TypeError, ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"reserve approval artifact is invalid: {exc}"], {}
    errors = []
    if body.get("schema") != "low-token-reserve-approval/v1":
        errors.append("reserve approval schema is unsupported")
    if body.get("budget_window_id") != BUDGET_WINDOW_ID:
        errors.append("reserve approval targets another budget window")
    if body.get("reason") != expected_reason or expected_reason == "none":
        errors.append("reserve approval reason does not match the requested typed reason")
    if body.get("user_approved") is not True:
        errors.append("reserve approval must record explicit user approval")
    if not (BUDGET_WINDOW_START <= approved_at < BUDGET_WINDOW_END):
        errors.append("reserve approval timestamp is outside the active budget window")
    return errors, {"path": str(Path(path_text).resolve()), "sha256": file_hash, **body}


def validate_delta_manifest(path_text: str, expected_result: str) -> tuple[list[str], dict]:
    if not path_text.strip():
        return ["regulated no-change/changed route requires --delta-manifest"], {}
    path = Path(path_text)
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"invalid delta manifest: {exc}"], {}
    errors = []
    required = {
        "connector_success", "coverage_complete", "pagination_complete", "checked_at", "scope",
        "delta_result", "raw_evidence_locator", "raw_evidence_path", "raw_evidence_sha256",
    }
    missing = sorted(required - set(manifest))
    if missing:
        errors.append("delta manifest missing: " + ", ".join(missing))
        return errors, manifest
    for field in ("connector_success", "coverage_complete", "pagination_complete"):
        if manifest.get(field) is not True:
            errors.append(f"delta manifest {field} must be true")
    if manifest.get("delta_result") != expected_result:
        errors.append("delta manifest result does not match --delta-result")
    if not str(manifest.get("scope", "")).strip():
        errors.append("delta manifest scope must be non-empty")
    if not str(manifest.get("raw_evidence_locator", "")).strip():
        errors.append("delta manifest requires a raw evidence locator")
    expected_hash = str(manifest.get("raw_evidence_sha256", ""))
    if not re.fullmatch(r"[A-Fa-f0-9]{64}", expected_hash):
        errors.append("delta manifest requires a 64-character SHA-256")
    else:
        raw_path = Path(str(manifest.get("raw_evidence_path", "")))
        if not raw_path.is_absolute():
            raw_path = path.parent / raw_path
        try:
            actual_hash = hashlib.sha256(raw_path.read_bytes()).hexdigest()
            if actual_hash.lower() != expected_hash.lower():
                errors.append("delta manifest raw evidence SHA-256 does not match the artifact")
        except OSError as exc:
            errors.append(f"delta manifest raw evidence artifact is unavailable: {exc}")
    try:
        checked_at = datetime.fromisoformat(str(manifest["checked_at"]))
        if checked_at.tzinfo is None:
            checked_at = checked_at.astimezone()
        if now() - checked_at > timedelta(hours=24):
            errors.append("delta manifest is older than 24 hours")
    except (TypeError, ValueError):
        errors.append("delta manifest checked_at must be an ISO-8601 timestamp")
    return errors, manifest


def inspect_evidence_packet(path_text: str) -> tuple[list[str], dict]:
    if not path_text.strip():
        return ["Sol-surgical route requires --evidence-packet"], {}
    path = Path(path_text)
    try:
        raw = path.read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"invalid evidence packet: {exc}"], {}
    conservative_tokens = math.ceil(len(text) / 3)
    metadata = {
        "path": str(path.resolve()),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "conservative_tokens": conservative_tokens,
    }
    errors = []
    if conservative_tokens > 6000:
        errors.append("Sol-surgical evidence packet exceeds 6K by measured conservative token estimate")
    return errors, metadata


def canonical_hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def write_route_manifest(path_text: str, route: dict, args: argparse.Namespace, month: str) -> tuple[list[str], dict]:
    if not path_text.strip():
        return ["model lane requires --route-manifest-out for auditable dispatch"], {}
    path = Path(path_text)
    if path.exists():
        return ["route manifest output already exists; use a new path"], {}
    manifest = {
        "schema": "low-token-route/v1",
        "route_id": secrets.token_hex(16),
        "prepared_at": now().isoformat(),
        "month": month,
        "prompt_sha256": hashlib.sha256(args.prompt.encode("utf-8")).hexdigest(),
        "category": route["category"],
        "project": route["project"],
        "task_type": route["task_type"],
        "lane": route["lane"],
        "expected_model": route["model"],
        "expected_reasoning_effort": route["reasoning_effort"],
        "override_reason": route.get("override_reason", ""),
        "failed_sol_check": route.get("failed_sol_check", {}),
        "source_reference": args.source_reference,
        "estimated_credits": max(0.0, args.estimated_credits) + FIXED_FEATURE_CREDITS[args.fixed_feature],
        "evidence_packet_sha256": route.get("evidence_packet", {}).get("sha256", ""),
        "review_roles": route.get("agents", []) if route.get("review_plan") else [],
        "review_plan": route.get("review_plan", {}),
    }
    manifest["manifest_sha256"] = canonical_hash(manifest)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(manifest, indent=2) + "\n")
    except OSError as exc:
        return [f"cannot create route manifest: {exc}"], {}
    return [], {"path": str(path.resolve()), **manifest}


def read_verified_json(path_text: str, label: str) -> tuple[dict, str]:
    path = Path(path_text)
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


SOL_FAMILY = {"gpt-6.1-sol", "gpt-6-sol", "gpt-6-astra"}


def apply_model_override(route: dict, model: str = "", reason: str = "") -> dict:
    if not model:
        return route
    if route["lane"] not in {"standard", "verified", "frontier"}:
        raise ValueError("alternate Sol/Astra selection requires a substantive model lane")
    if model not in {"gpt-6-sol", "gpt-6-astra"} or not reason.strip():
        raise ValueError("alternate selection requires an allowed model and documented reason")
    if model == "gpt-6-astra" and route["lane"] != "frontier":
        raise ValueError("Astra is allowed only as a rare frontier exception")
    route.update(model=model, override_reason=reason.strip())
    if model == "gpt-6-astra":
        route["reasoning_effort"] = "medium"
    return route


def cmd_classify(args: argparse.Namespace) -> int:
    result = apply_model_override(classify_prompt(args.prompt, args.frontier, args.delta_result, args.mode), args.model_override, args.override_reason)
    result["financial_enforcement"] = "Run reconcile, then route. Classification itself makes no model call."
    print(json.dumps(result, indent=2))
    return 0


def cmd_reconcile(args: argparse.Namespace) -> int:
    if args.credits_per_usd <= 0:
        raise SystemExit("credits-per-usd must be a confirmed positive value")
    source_artifact = Path(args.source_artifact)
    if not source_artifact.is_file():
        raise SystemExit("source-artifact must be an existing provider Billing/Usage export or captured evidence file")
    source_artifact_hash = hashlib.sha256(source_artifact.read_bytes()).hexdigest()
    path = Path(args.reconciliation)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "reconciled_at": now().isoformat(),
        "month": budget_period(args),
        "billing_used_credits": max(0.0, args.billing_used_credits),
        "credits_per_usd": args.credits_per_usd,
        "source_reference": args.source_reference,
        "source_artifact_path": str(source_artifact.resolve()),
        "source_artifact_sha256": source_artifact_hash,
        "assurance": "locally-attested provider evidence; not cryptographically authenticated by this router",
    }
    path.write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(row, indent=2))
    return 0


def cmd_route(args: argparse.Namespace) -> int:
    month = budget_period(args)
    route = apply_model_override(classify_prompt(args.prompt, args.frontier, args.delta_result, args.mode), args.model_override, args.override_reason)
    reconciliation = read_reconciliation(Path(args.reconciliation), month)
    local_used, by_category, by_model = read_ledger(Path(args.ledger), month)
    used = max(local_used, reconciliation["billing_used_credits"])
    conversion = reconciliation["credits_per_usd"]
    variable = max(0.0, args.estimated_credits)
    fixed = FIXED_FEATURE_CREDITS[args.fixed_feature]
    estimated = variable + fixed
    reasons: list[str] = []
    allowed = True
    attestations = set(args.attest)
    no_model_lane = route["lane"] == "delta-sync"
    delta_manifest = {}
    evidence_packet = {}
    if route["model"] == "gpt-6-astra":
        try:
            record, record_hash = read_verified_json(args.failed_sol_check, "failed Sol check")
            if not isinstance(record, dict) or record.get("model") not in {"gpt-6.1-sol", "gpt-6-sol"} or record.get("reasoning_effort") != "max" or record.get("status") != "failed" or not str(record.get("check", "")).strip() or not str(record.get("source_locator", "")).strip():
                raise ValueError("Astra requires a recorded failed Sol/max check with a source locator")
            route["failed_sol_check"] = {"path": str(Path(args.failed_sol_check).resolve()), "sha256": record_hash}
        except (OSError, ValueError, TypeError):
            allowed = False
            reasons.append("Astra requires --failed-sol-check: a failed Sol/max JSON check with model, reasoning_effort, status, check, source_locator")

    if not emergency_window_active(args) and not no_model_lane:
        allowed = False
        reasons.append("USD 100 emergency budget window is not active; obtain a new user budget before model use")

    if not reconciliation["fresh"] and not no_model_lane:
        allowed = False
        reasons.append("Billing/Usage reconciliation is missing, stale, or for another month")
    if conversion <= 0 and not no_model_lane:
        allowed = False
        reasons.append("confirmed credits-per-USD conversion is missing")
    if route["source_reference_required"] and not args.source_reference.strip():
        allowed = False
        reasons.append(f"{route['profile']} requires an exact source-of-truth reference")
    missing_attestations = sorted(set(route["required_attestations"]) - attestations)
    if missing_attestations:
        allowed = False
        reasons.append("missing attestations: " + ", ".join(missing_attestations))
    if route["profile"] == "regulated-compliance" and args.delta_result == "unverified":
        allowed = False
        reasons.append("regulated delta is unverified; do not claim no change or run synthesis")
    if route["lane"] == "frontier" and not args.escalation_evidence.strip():
        allowed = False
        reasons.append("frontier route requires failed-check or high-impact ambiguity evidence")
    if route["requires_model_call"] and route["model"] != "current-agent":
        if args.actual_model.strip() and args.actual_model.strip() != route["model"]:
            allowed = False
            reasons.append(f"actual runtime model {args.actual_model.strip()} does not match routed model {route['model']}")
    if variable > route["variable_credit_cap"]:
        allowed = False
        reasons.append(f"variable estimate exceeds {route['lane']} cap of {route['variable_credit_cap']} credits")
    if args.context_tokens >= 32000:
        reasons.append("context size is advisory only; checkpoint if useful, without a forced stop or new chat")
    if route["operating_mode"] == "sol-surgical" and args.context_tokens > 6000:
        allowed = False
        reasons.append("Sol-surgical evidence packet exceeds 6K; compress to one decision and its competing evidence")

    if route["operating_mode"] == "sol-surgical":
        packet_errors, evidence_packet = inspect_evidence_packet(args.evidence_packet)
        if packet_errors:
            allowed = False
            reasons.extend(packet_errors)

    if route["category"] == "regulated-compliance" and args.delta_result in {"no-change", "changed"}:
        manifest_errors, delta_manifest = validate_delta_manifest(args.delta_manifest, args.delta_result)
        if manifest_errors:
            allowed = False
            reasons.extend(manifest_errors)

    external_search = args.web_required or args.fixed_feature == "deep-research" or route["web_required_inferred"]
    allow_web = external_search and args.data_classification in {"public", "internal"}
    if args.data_classification == "secret":
        allowed = False
        reasons.append("secret input must be redacted or replaced with safe locators")
    if external_search and args.data_classification == "controlled":
        allowed = False
        reasons.append("controlled evidence cannot be sent to external web search")

    reserve_authorized = args.risk == "critical" and (
        (args.reserve_reason == "regulated-release" and route["category"] == "regulated-compliance")
        or args.reserve_reason == "month-end-decision"
    )
    reserve_approval = {}
    if reserve_authorized:
        reserve_errors, reserve_approval = validate_reserve_approval(args.reserve_approval, args.reserve_reason)
        if reserve_errors:
            allowed = False
            reserve_authorized = False
            reasons.extend(reserve_errors)
    hard = HARD_LIMIT_USD * conversion if conversion > 0 else 0.0
    operating = OPERATING_USD * conversion if conversion > 0 else 0.0
    if not no_model_lane and conversion > 0:
        if used + estimated > hard:
            allowed = False
            reasons.append("USD 100 rolling-window hard ceiling would be exceeded")
        elif used + estimated > operating and not reserve_authorized:
            allowed = False
            reasons.append("operating allowance exhausted; reserve requires an eligible typed reason")
        category_cap = CATEGORY_CAPS_USD[route["category"]] * conversion
        if by_category.get(route["category"], 0.0) + estimated > category_cap and not reserve_authorized:
            allowed = False
            reasons.append("category allocation would be exceeded")
        model = route["model"]
        if model in MODEL_CAPS_USD:
            model_cap = MODEL_CAPS_USD[model] * conversion
            allocation_used = sum(by_model.get(m, 0.0) for m in SOL_FAMILY) if model in SOL_FAMILY else by_model.get(model, 0.0) + by_model.get("gpt-5.6-luna", 0.0)
            if allocation_used + estimated > model_cap and not reserve_authorized:
                allowed = False
                reasons.append("model allocation would be exceeded")
            if used >= hard * 0.75 and model in SOL_FAMILY and not reserve_authorized:
                allowed = False
                reasons.append("Sol is frozen after 75 percent of the hard ceiling")

    route_manifest = {}
    if route["requires_model_call"] and route["model"] != "current-agent":
        manifest_errors, route_manifest = write_route_manifest(args.route_manifest_out, {**route, "evidence_packet": evidence_packet}, args, month) if allowed else ([], {})
        if manifest_errors:
            allowed = False
            reasons.extend(manifest_errors)

    route.update({
        "allowed": allowed,
        "month": month,
        "source_reference": args.source_reference,
        "data_classification": args.data_classification,
        "external_search_required": external_search,
        "allow_web_search": allow_web,
        "declared_dispatch_model": args.actual_model.strip(),
        "model_enforced": (not route["requires_model_call"]) or route["model"] == "current-agent",
        "model_enforcement_status": "not-needed" if (not route["requires_model_call"] or route["model"] == "current-agent") else "pending-record-run",
        "pilot_eligible": False,
        "route_manifest": route_manifest,
        "delta_manifest": delta_manifest,
        "evidence_packet": evidence_packet,
        "estimated_credits": estimated,
        "variable_estimated_credits": variable,
        "fixed_feature_credits": fixed,
        "used_credits": round(used, 3),
        "local_ledger_used_credits": round(local_used, 3),
        "billing_reconciled_used_credits": round(reconciliation["billing_used_credits"], 3),
        "billing_reconciliation_fresh": reconciliation["fresh"],
        "billing_reconciliation_reference": reconciliation.get("source_reference", ""),
        "billing_source_artifact_valid": reconciliation.get("source_artifact_valid", False),
        "credits_per_usd": conversion,
        "operating_limit_credits": operating,
        "hard_limit_credits": hard,
        "hard_limit_usd": HARD_LIMIT_USD,
        "operating_limit_usd": OPERATING_USD,
        "protected_reserve_usd": RESERVE_USD,
        "budget_window_start": BUDGET_WINDOW_START.isoformat(),
        "budget_window_end": BUDGET_WINDOW_END.isoformat(),
        "budget_window_active": emergency_window_active(args),
        "reserve_authorized": reserve_authorized,
        "reserve_approval": reserve_approval,
        "reasons": reasons,
        "next_route_on_material_delta": "rerun with --delta-result changed and a validated delta manifest" if route["lane"] == "delta-sync" else "none",
    })
    print(json.dumps(route, indent=2))
    return 0 if allowed else 2


def cmd_record_run(args: argparse.Namespace) -> int:
    errors = []
    try:
        route, route_file_hash = read_verified_json(args.route_manifest, "route manifest")
        run, run_file_hash = read_verified_json(args.run_receipt, "run receipt")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "errors": [str(exc)]}, indent=2))
        return 2
    embedded_route_hash = route.pop("manifest_sha256", "")
    if embedded_route_hash != canonical_hash(route):
        errors.append("route manifest embedded hash is invalid")
    route["manifest_sha256"] = embedded_route_hash
    if run.get("route_id") != route.get("route_id"):
        errors.append("run receipt route_id does not match route manifest")
    if run.get("route_manifest_sha256") != route_file_hash:
        errors.append("run receipt does not bind the exact route manifest file")
    if run.get("actual_model") != route.get("expected_model"):
        errors.append("run receipt actual_model does not match routed model")
    if route.get("expected_reasoning_effort") and run.get("reasoning_effort") != route["expected_reasoning_effort"]:
        errors.append("run receipt reasoning_effort does not match routed reasoning")
    review_roles = route.get("review_roles", [])
    reviewer_role = str(run.get("reviewer_role", "")).strip()
    if review_roles and reviewer_role not in review_roles:
        errors.append("deep-review run receipt requires reviewer_role from the route manifest")
    for field in ("run_id", "executor_id", "completed_at", "provider_receipt_reference", "raw_runtime_receipt_path", "raw_runtime_receipt_sha256"):
        if not str(run.get(field, "")).strip():
            errors.append(f"run receipt requires {field}")
    try:
        completed = datetime.fromisoformat(str(run.get("completed_at", "")))
        if completed.tzinfo is None:
            completed = completed.astimezone()
        if completed < datetime.fromisoformat(str(route["prepared_at"])) or now() - completed > timedelta(days=7):
            errors.append("run receipt completion timestamp is outside the prepared route window")
    except (KeyError, TypeError, ValueError):
        errors.append("run receipt completed_at is invalid")
    credits = -1.0
    try:
        credits = float(run.get("credits"))
        input_tokens = int(run.get("input_tokens"))
        output_tokens = int(run.get("output_tokens"))
        if credits < 0 or input_tokens < 0 or output_tokens < 0:
            raise ValueError
        review_plan = route.get("review_plan", {})
        if reviewer_role == review_plan.get("primary_role") and output_tokens > int(review_plan.get("primary_output_token_cap", 0)):
            errors.append("primary deep-review output exceeds its route token cap")
        if reviewer_role == review_plan.get("verification_role") and output_tokens > int(review_plan.get("verification_output_token_cap", 0)):
            errors.append("gap-only verification output exceeds its route token cap")
    except (TypeError, ValueError):
        errors.append("run receipt requires non-negative credits, input_tokens, and output_tokens")
    raw_path = Path(str(run.get("raw_runtime_receipt_path", "")))
    if raw_path and not raw_path.is_absolute():
        raw_path = Path(args.run_receipt).parent / raw_path
    raw_payload = {}
    try:
        raw_bytes = raw_path.read_bytes()
        raw_hash = hashlib.sha256(raw_bytes).hexdigest()
        if raw_hash != str(run.get("raw_runtime_receipt_sha256", "")).lower():
            errors.append("raw runtime receipt SHA-256 does not match the artifact")
        raw_payload = json.loads(raw_bytes.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"raw runtime receipt artifact is unavailable: {exc}")
    if not isinstance(raw_payload, dict) or not raw_payload:
        errors.append("raw runtime receipt must be a non-empty object")
    else:
        if raw_payload.get("schema") != "codex-runtime-receipt/v1":
            errors.append("raw runtime receipt schema is unsupported")
        if route.get("expected_reasoning_effort") and raw_payload.get("reasoning_effort") != route["expected_reasoning_effort"]:
            errors.append("raw runtime receipt reasoning_effort does not match routed reasoning")
        for field in ("run_id", "actual_model", "completed_at", "provider_receipt_reference"):
            if raw_payload.get(field) != run.get(field):
                errors.append(f"raw runtime receipt {field} does not match run receipt")
        for field in ("credits", "input_tokens", "output_tokens"):
            try:
                if float(raw_payload.get(field)) != float(run.get(field)):
                    errors.append(f"raw runtime receipt {field} does not match run receipt")
            except (TypeError, ValueError):
                errors.append(f"raw runtime receipt {field} is invalid")
    result_artifact_path = ""
    result_artifact_sha256 = ""
    reviewed_primary_artifact_sha256 = str(run.get("reviewed_primary_artifact_sha256", "")).strip().lower()
    if review_roles:
        result_artifact_path = str(run.get("result_artifact_path", "")).strip()
        result_artifact_sha256 = str(run.get("result_artifact_sha256", "")).strip().lower()
        if not result_artifact_path or not result_artifact_sha256:
            errors.append("deep-review run receipt requires result_artifact_path and result_artifact_sha256")
        else:
            result_path = Path(result_artifact_path)
            if not result_path.is_absolute():
                result_path = Path(args.run_receipt).parent / result_path
            try:
                actual_result_hash = hashlib.sha256(result_path.read_bytes()).hexdigest()
                if actual_result_hash != result_artifact_sha256:
                    errors.append("deep-review result artifact SHA-256 does not match the artifact")
                result_artifact_path = str(result_path.resolve())
            except OSError as exc:
                errors.append(f"deep-review result artifact is unavailable: {exc}")
        if reviewer_role == route.get("review_plan", {}).get("verification_role") and not reviewed_primary_artifact_sha256:
            errors.append("gap-only critic receipt must bind reviewed_primary_artifact_sha256")
    if errors:
        print(json.dumps({"status": "failed", "errors": errors}, indent=2))
        return 2

    provenance_path = Path(args.provenance_out)
    if provenance_path.exists():
        print(json.dumps({"status": "failed", "errors": ["provenance output already exists; use a new path"]}, indent=2))
        return 2
    provenance = {
        "schema": "low-token-run-provenance/v1",
        "pilot_eligible": True,
        "recorded_at": now().isoformat(),
        "task_id": args.task_id,
        "route_id": route["route_id"],
        "executor_id": run["executor_id"],
        "reviewer_role": reviewer_role,
        "category": route["category"],
        "project": route["project"],
        "task_type": route["task_type"],
        "lane": route["lane"],
        "actual_model": run["actual_model"],
        "reasoning_effort": run.get("reasoning_effort"),
        "credits": credits,
        "input_tokens": int(run["input_tokens"]),
        "output_tokens": int(run["output_tokens"]),
        "provider_receipt_reference": run["provider_receipt_reference"],
        "route_manifest_file_sha256": route_file_hash,
        "run_receipt_file_sha256": run_file_hash,
        "raw_runtime_receipt_sha256": run["raw_runtime_receipt_sha256"],
        "result_artifact_path": result_artifact_path,
        "result_artifact_sha256": result_artifact_sha256,
        "reviewed_primary_artifact_sha256": reviewed_primary_artifact_sha256,
    }
    provenance["provenance_sha256"] = canonical_hash(provenance)
    try:
        provenance_path.parent.mkdir(parents=True, exist_ok=True)
        with provenance_path.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(provenance, indent=2) + "\n")
        provenance_file_hash = hashlib.sha256(provenance_path.read_bytes()).hexdigest()
    except OSError as exc:
        print(json.dumps({"status": "failed", "errors": [f"cannot create provenance artifact: {exc}"]}, indent=2))
        return 2
    path = Path(args.ledger)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "timestamp": now().isoformat(),
        "month": route["month"],
        "task_id": args.task_id,
        "route_id": route["route_id"],
        "category": route["category"],
        "model": run["actual_model"],
        "reviewer_role": reviewer_role,
        "credits": credits,
        "route_manifest_file_sha256": route_file_hash,
        "run_receipt_file_sha256": run_file_hash,
        "raw_runtime_receipt_sha256": run["raw_runtime_receipt_sha256"],
        "result_artifact_sha256": result_artifact_sha256,
        "provider_receipt_reference": run["provider_receipt_reference"],
        "provenance_path": str(provenance_path.resolve()),
        "provenance_file_sha256": provenance_file_hash,
        "pilot_eligible": True,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, separators=(",", ":")) + "\n")
    print(json.dumps({"status": "recorded", **row}, indent=2))
    return 0


def cmd_verify_review_bundle(args: argparse.Namespace) -> int:
    errors = []
    try:
        route, route_file_hash = read_verified_json(args.route_manifest, "route manifest")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "errors": [str(exc)]}, indent=2))
        return 2
    embedded_hash = route.pop("manifest_sha256", "")
    if embedded_hash != canonical_hash(route):
        errors.append("route manifest embedded hash is invalid")
    required_roles = list(route.get("review_roles", []))
    expected_count = int(route.get("review_plan", {}).get("expected_run_count", 0) or 0)
    if not required_roles or expected_count < 2:
        errors.append("route manifest is not a multi-review deep-review route")
    try:
        task_card, task_card_hash = read_verified_json(args.task_card, "task card")
        final_result, final_result_hash = read_verified_json(args.final_result, "final result")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "errors": [str(exc)]}, indent=2))
        return 2
    if task_card.get("task_id") != str(route.get("prompt_sha256", ""))[:12]:
        errors.append("task card does not bind the route prompt")
    if task_card.get("route", {}).get("task_type") != route.get("task_type"):
        errors.append("task card task type does not match the route")
    result_errors = validate_result_payload(final_result, task_card)
    if result_errors:
        errors.extend([f"final deep-review result: {error}" for error in result_errors])
    runs = []
    for path_text in args.provenance:
        try:
            item, file_hash = read_verified_json(path_text, "review provenance")
            embedded = item.pop("provenance_sha256", "")
            if embedded != canonical_hash(item):
                errors.append(f"provenance hash is invalid: {path_text}")
            item["provenance_sha256"] = embedded
            item["file_sha256"] = file_hash
            runs.append(item)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            errors.append(f"review provenance is invalid: {exc}")
    if len(runs) != expected_count:
        errors.append(f"deep-review bundle requires exactly {expected_count} recorded runs")
    if any(item.get("route_id") != route.get("route_id") for item in runs):
        errors.append("all review runs must bind the same parent route")
    roles = [str(item.get("reviewer_role", "")) for item in runs]
    if sorted(roles) != sorted(required_roles):
        errors.append("review bundle does not contain exactly the required reviewer roles")
    executors = [str(item.get("executor_id", "")) for item in runs]
    if len(executors) != len(set(executors)):
        errors.append("review bundle requires distinct executor IDs")
    run_by_role = {str(item.get("reviewer_role", "")): item for item in runs}
    primary_role = str(route.get("review_plan", {}).get("primary_role", ""))
    verification_role = str(route.get("review_plan", {}).get("verification_role", ""))
    primary_run = run_by_role.get(primary_role, {})
    critic_run = run_by_role.get(verification_role, {})
    primary_result_hash = str(primary_run.get("result_artifact_sha256", ""))
    critic_result_hash = str(critic_run.get("result_artifact_sha256", ""))
    if not primary_result_hash or not critic_result_hash:
        errors.append("both deep-review runs must bind their result artifacts")
    if critic_run.get("reviewed_primary_artifact_sha256") != primary_result_hash:
        errors.append("critic provenance does not bind the exact primary review artifact")
    if final_result.get("primary_review_source_sha256") != primary_result_hash:
        errors.append("final result does not bind the primary review artifact")
    if final_result.get("critic_addendum_source_sha256") != critic_result_hash:
        errors.append("final result does not bind the critic addendum artifact")
    aggregate_credits = sum(float(item.get("credits", 0) or 0) for item in runs)
    aggregate_input_tokens = sum(int(item.get("input_tokens", 0) or 0) for item in runs)
    aggregate_output_tokens = sum(int(item.get("output_tokens", 0) or 0) for item in runs)
    if aggregate_credits > float(route.get("estimated_credits", 0) or 0):
        errors.append("aggregate review credits exceed the preflight estimate")
    if errors:
        print(json.dumps({"status": "failed", "errors": errors}, indent=2))
        return 2
    bundle_path = Path(args.bundle_out)
    if bundle_path.exists():
        print(json.dumps({"status": "failed", "errors": ["bundle output already exists; use a new path"]}, indent=2))
        return 2
    bundle = {
        "schema": "low-token-review-bundle/v1",
        "status": "recorded",
        "recorded_at": now().isoformat(),
        "route_id": route["route_id"],
        "route_manifest_file_sha256": route_file_hash,
        "task_card_file_sha256": task_card_hash,
        "final_result_file_sha256": final_result_hash,
        "primary_result_artifact_sha256": primary_result_hash,
        "critic_result_artifact_sha256": critic_result_hash,
        "review_roles": roles,
        "executor_ids": executors,
        "aggregate_credits": aggregate_credits,
        "aggregate_input_tokens": aggregate_input_tokens,
        "aggregate_output_tokens": aggregate_output_tokens,
        "provenance_file_sha256": [item["file_sha256"] for item in runs],
    }
    bundle["bundle_sha256"] = canonical_hash(bundle)
    bundle_path.parent.mkdir(parents=True, exist_ok=True)
    with bundle_path.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(bundle, indent=2) + "\n")
    print(json.dumps({"status": "recorded", "path": str(bundle_path.resolve()), **bundle}, indent=2))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    month = budget_period(args)
    local_used, by_category, by_model = read_ledger(Path(args.ledger), month)
    reconciliation = read_reconciliation(Path(args.reconciliation), month)
    used = max(local_used, reconciliation["billing_used_credits"])
    conversion = reconciliation["credits_per_usd"]
    result = {
        "month": month,
        "used_credits": round(used, 3),
        "local_ledger_used_credits": round(local_used, 3),
        "billing_reconciled_used_credits": round(reconciliation["billing_used_credits"], 3),
        "billing_reconciliation_fresh": reconciliation["fresh"],
        "billing_reconciliation_reference": reconciliation.get("source_reference", ""),
        "billing_source_artifact_valid": reconciliation.get("source_artifact_valid", False),
        "credits_per_usd": conversion,
        "used_usd": round(used / conversion, 2) if conversion > 0 else None,
        "hard_remaining_credits": round(max(0.0, HARD_LIMIT_USD * conversion - used), 3) if conversion > 0 else None,
        "hard_limit_usd": HARD_LIMIT_USD,
        "operating_limit_usd": OPERATING_USD,
        "protected_reserve_usd": RESERVE_USD,
        "budget_window_start": BUDGET_WINDOW_START.isoformat(),
        "budget_window_end": BUDGET_WINDOW_END.isoformat(),
        "by_category": {key: round(value, 3) for key, value in sorted(by_category.items())},
        "by_model": {key: round(value, 3) for key, value in sorted(by_model.items())},
        "financial_source_of_truth": "Provider workspace Usage/Billing",
    }
    print(json.dumps(result, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    parser.add_argument("--reconciliation", default=str(DEFAULT_RECONCILIATION))
    sub = parser.add_subparsers(dest="command", required=True)

    classify = sub.add_parser("classify")
    classify.add_argument("--prompt", required=True)
    classify.add_argument("--frontier", action="store_true")
    classify.add_argument("--model-override", choices=("gpt-6-sol", "gpt-6-astra"), default="")
    classify.add_argument("--override-reason", default="")
    classify.add_argument("--delta-result", choices=("pending", "no-change", "changed", "unverified"), default="pending")
    classify.add_argument("--mode", choices=("auto", "economy-uplift", "sol-surgical"), default="auto")
    classify.set_defaults(func=cmd_classify)

    reconcile = sub.add_parser("reconcile")
    reconcile.add_argument("--billing-used-credits", type=float, required=True)
    reconcile.add_argument("--credits-per-usd", type=float, required=True)
    reconcile.add_argument("--source-reference", required=True)
    reconcile.add_argument("--source-artifact", required=True)
    reconcile.set_defaults(func=cmd_reconcile)

    route = sub.add_parser("route")
    route.add_argument("--prompt", required=True)
    route.add_argument("--source-reference", default="")
    route.add_argument("--estimated-credits", type=float, required=True)
    route.add_argument("--risk", choices=("routine", "consequential", "regulated", "critical"), default="routine")
    route.add_argument("--context-tokens", type=int, default=0)
    route.add_argument("--actual-model", default="")
    route.add_argument("--route-manifest-out", default="")
    route.add_argument("--evidence-packet", default="")
    route.add_argument("--delta-manifest", default="")
    route.add_argument("--data-classification", choices=("public", "internal", "controlled", "secret"), default="internal")
    route.add_argument("--fixed-feature", choices=tuple(FIXED_FEATURE_CREDITS), default="none")
    route.add_argument("--web-required", action="store_true")
    route.add_argument("--frontier", action="store_true")
    route.add_argument("--model-override", choices=("gpt-6-sol", "gpt-6-astra"), default="")
    route.add_argument("--override-reason", default="")
    route.add_argument("--escalation-evidence", default="")
    route.add_argument("--failed-sol-check", default="")
    route.add_argument("--delta-result", choices=("pending", "no-change", "changed", "unverified"), default="pending")
    route.add_argument("--attest", action="append", choices=("connector-success", "coverage-complete", "evidence-persisted", "search-scope-defined", "lineage-recorded"), default=[])
    route.add_argument("--reserve-reason", choices=("none", "regulated-release", "month-end-decision"), default="none")
    route.add_argument("--reserve-approval", default="")
    route.add_argument("--mode", choices=("auto", "economy-uplift", "sol-surgical"), default="auto")
    route.set_defaults(func=cmd_route)

    record = sub.add_parser("record-run")
    record.add_argument("--task-id", required=True)
    record.add_argument("--route-manifest", required=True)
    record.add_argument("--run-receipt", required=True)
    record.add_argument("--provenance-out", required=True)
    record.set_defaults(func=cmd_record_run)

    bundle = sub.add_parser("verify-review-bundle")
    bundle.add_argument("--route-manifest", required=True)
    bundle.add_argument("--provenance", action="append", required=True)
    bundle.add_argument("--task-card", required=True)
    bundle.add_argument("--final-result", required=True)
    bundle.add_argument("--bundle-out", required=True)
    bundle.set_defaults(func=cmd_verify_review_bundle)

    status = sub.add_parser("status")
    status.set_defaults(func=cmd_status)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
