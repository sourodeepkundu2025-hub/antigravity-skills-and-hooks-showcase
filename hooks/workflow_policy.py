"""Declarative TOML-driven intent, risk, Karpathy, skill, agent, and MCP advisory router.

100% Python 3.12+ standard library. Advisory only: never executes tools or grants
remote-write authority.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
import tomllib

POLICY_VERSION = "2026-12.karpathy-autoroute-oss"
RISK_RANK = {"routine": 0, "consequential": 1, "regulated": 2, "critical": 3}

_CANDIDATE_TOMLS = (
    Path(__file__).resolve().parent / "routing.toml",
    Path(__file__).resolve().parent.parent / "routing.toml",
    Path(__file__).resolve().parent.parent / "policies" / "routing.toml",
)


@dataclass(frozen=True)
class Context:
    project: str | None = None
    intent: str | None = None
    risk: str = "routine"
    scope: str = "bounded"
    source_known: bool = False
    missing_decision: bool = False
    requested_target: str | None = None
    authorization: dict[str, str] | None = None
    cwd: str | None = None


@dataclass
class Route:
    prompt: str
    mode: str
    primary_workflow: str
    skills: list[str]
    agents: list[str]
    gates: list[str]
    reason: str
    confidence: str
    project: str = "general"
    intent: str = "inspect"
    risk: str = "routine"
    source_strategy: str = "task-relevant-source-first"
    policy_version: str = POLICY_VERSION
    advisory_only: bool = True
    plugins: list[str] = field(default_factory=list)
    mcp_tools: list[str] = field(default_factory=list)
    karpathy_checklist: list[str] = field(default_factory=list)
    matched_route_ids: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _has(pattern: str, text: str) -> bool:
    return re.search(pattern, text, re.I) is not None


def load_routing_toml(explicit: Path | None = None) -> dict:
    paths = (explicit,) + _CANDIDATE_TOMLS if explicit else _CANDIDATE_TOMLS
    for p in paths:
        if p and p.is_file():
            return tomllib.loads(p.read_text(encoding="utf-8"))
    return {"meta": {"policy_version": POLICY_VERSION}, "karpathy": {}, "routes": []}


def project_for(prompt: str, supplied: str | None = None, cwd: str | None = None) -> str:
    if supplied:
        return supplied.strip().lower()
    hay = f"{prompt} {cwd or ''}"
    for slug, pat in (
        ("harness", r"\b(rhf|repo-harness|harness)\b"),
        ("search-ml", r"\b(bm25|hnsw|rerank|citation|conformal|search[- ]ml)\b"),
        ("quantum-research", r"\b(quantum|qiskit|pennylane|pauli|circuit[- ]route)\b"),
        ("agent-system", r"\b(routing\.toml|preinvocation|skill[- ]showcase|agent[- ]team)\b"),
    ):
        if _has(pat, hay):
            return slug
    return "general"


def intent_for(prompt: str, supplied: str | None = None) -> str:
    allowed = {"answer", "status", "inspect", "diagnose", "plan", "research", "review", "implement", "optimize", "continue"}
    if supplied:
        if supplied not in allowed:
            raise ValueError(f"Unsupported intent: {supplied}")
        return supplied
    text = prompt.strip()
    if _has(r"^(?:go|next|continue|resume|retry|carry on|proceed|ok|yes)\s*[.!]?$", text):
        return "continue"
    if _has(r"\b(autoresearch|ablation|optimize|tune hyperparameter|improve recall|improve latency|benchmark loop)\b", text):
        return "optimize"
    mutation = r"(?:fix|implement|push|publish|deploy|merge|close|delete|update|create|upload|write|save|remove|refactor|migrate|upgrade|wire|enable|sync|build|add)"
    explanatory = _has(r"^(?:please\s+)?(?:what\b|why\b|where\b|explain\b|define\b|list\b|show\b|how\b|tell me\b|can you explain\b)", text)
    planning = _has(r"^(?:please\s+)?(?:plan|design|specify|grill)\b", text)
    mixed = _has(r"(?:[.!?;]\s*|\b(?:then|and also|also)\s+)(?:then\s+)?(?:please\s+)?" + mutation + r"\b", text)
    if not mixed:
        if explanatory or planning:
            mixed = _has(r"\band\s+(?:please\s+)?" + mutation + r"\s+(?:this|these|it|the fix|the changes|our branch|the branch)\b", text)
        else:
            mixed = _has(r"\band\s+(?:please\s+)?" + mutation + r"\b", text)
    if mixed:
        return "implement"
    if explanatory:
        return "answer"
    if planning:
        return "plan"
    if _has(r"^(?:is\b|are\b|does\b|do we have\b|check\b.*\bstatus\b|check if\b|status\b)", text):
        return "status"
    if _has(r"\b(diagnose|diagnosis|investigate|find the cause|root cause|debug)\b", text) and not _has(r"\b(fix|implement|patch)\b", text):
        return "diagnose"
    if _has(r"\b(review|audit|verify|validate|grade)\b", text) and not _has(r"\b(fix|implement|change|update|push|publish|deploy|build|add)\b", text):
        return "review"
    if _has(r"\b(plan|design|specification|specify|requirements|roadmap|execution plan|task graph|grill|lock scope)\b", text) and not _has(r"\b(implement|fix|push|publish|deploy)\b", text):
        return "plan"
    if _has(r"\b(research|survey|literature|study|prior[- ]art)\b", text) and not _has(r"\b(fix|implement|change|update|build)\b", text):
        return "research"
    if _has(r"\b(" + mutation + r"|make|patch)\b", text):
        return "implement"
    return "inspect"


def remote_action(prompt: str, intent: str) -> str | None:
    if intent != "implement":
        return None
    text = re.sub(r"\b(?:do not|don't|never|without)\s+(?:\w+\s+){0,3}(?:push|merge|publish|deploy|close|create)\b", "", prompt, flags=re.I)
    for action, pattern in (
        ("push", r"\bgit\s+push\b|\bpush\s+(?:to|branch|origin|remote)\b"),
        ("publish", r"\bpublish\s+(?:package|release|plugin|site)\b"),
        ("merge", r"\bmerge\b.*\b(PR|pull request|GitHub|remote|main|master)\b"),
        ("create_remote", r"\b(?:gh\s+repo\s+create|create\s+(?:a\s+)?(?:private\s+|public\s+)?(?:GitHub\s+)?repo(?:sitory)?|open\s+(?:a\s+)?(?:PR|pull request|issue))\b"),
        ("deploy", r"\bdeploy\s+(?:to\s+)?(?:production|staging|cloud|cloudflare|netlify|vercel)\b"),
    ):
        if _has(pattern, text):
            return action
    return None


def _authority_lead(context: Context, action: str) -> bool:
    auth = context.authorization or {}
    return bool(
        context.requested_target
        and auth.get("source") == "direct-user"
        and auth.get("action") == action
        and auth.get("target") == context.requested_target
    )


def classify(prompt: str, context: Context | None = None, toml_path: Path | None = None) -> Route:
    context = context or Context()
    if context.risk not in RISK_RANK:
        raise ValueError(f"Unsupported risk: {context.risk}")
    cfg = load_routing_toml(toml_path)
    p_ver = cfg.get("meta", {}).get("policy_version", POLICY_VERSION)
    project = project_for(prompt, context.project, context.cwd)
    intent = intent_for(prompt, context.intent)
    gates = ["source_truth_first"]

    if context.missing_decision or not prompt.strip():
        return Route(
            prompt=prompt,
            mode="light",
            primary_workflow="material decision clarification",
            skills=["karpathy-guidelines"],
            agents=["intake-griller"],
            gates=gates + ["clarify_material_decision"],
            reason="Material missing decision; ask only the blocking question.",
            confidence="high",
            project=project,
            intent=intent,
            risk=context.risk,
            policy_version=p_ver,
            plugins=["skills-showcase"],
        )

    if intent == "continue":
        return Route(
            prompt=prompt,
            mode="direct",
            primary_workflow="inherit established session context",
            skills=[],
            agents=[],
            gates=gates + ["inherit_established_context"],
            reason="Continuation prompt; inherit active task scope without re-interviewing.",
            confidence="high",
            project=project,
            intent=intent,
            risk=context.risk,
            policy_version=p_ver,
        )

    r_action = remote_action(prompt, intent)
    main_target = r_action in {"push", "merge"} and (
        _has(r"\b(to|into|branch)\s+(main|master)\b", prompt)
        or _has(r"(?:^|/)(main|master)$", context.requested_target or "")
    )
    if r_action and (main_target or not _authority_lead(context, r_action)):
        return Route(
            prompt=prompt,
            mode="blocked-for-approval",
            primary_workflow="remote target & owner approval gate",
            skills=["agent-governance", "karpathy-guidelines"],
            agents=["release-steward"],
            gates=gates + ["exact_action_target_authority", "no_direct_main_master_push"],
            reason=f"Remote action `{r_action}` requires explicit owner approval naming account, repo, and feature branch.",
            confidence="high",
            project=project,
            intent=intent,
            risk="consequential",
            policy_version=p_ver,
            plugins=["skills-showcase"],
        )

    matched = []
    for entry in sorted(cfg.get("routes", []), key=lambda x: int(x.get("priority", 0)), reverse=True):
        kw = entry.get("keywords", "")
        ph = entry.get("path_hint", "")
        kw_hit = bool(kw and _has(kw, prompt))
        ph_hit = bool(ph and context.cwd and _has(ph, context.cwd))
        if kw_hit or ph_hit:
            matched.append(entry)
        if len(matched) >= 2:
            break

    readiness = _has(r"\b(production ready|ready for release|release[- ]ready|launch readiness|go/no-go|final submission)\b", prompt)
    if intent in {"answer", "status"} and not readiness and context.risk == "routine":
        return Route(
            prompt=prompt,
            mode="direct",
            primary_workflow="direct answer or status check",
            skills=[],
            agents=[],
            gates=gates,
            reason="Explanation/status intent stays direct without PRD or multi-agent ceremony.",
            confidence="high",
            project=project,
            intent=intent,
            risk="routine",
            policy_version=p_ver,
            matched_route_ids=[m["id"] for m in matched],
        )

    plugins: list[str] = []
    skills: list[str] = []
    agents: list[str] = []
    mcp_tools: list[str] = []
    route_ids: list[str] = []
    inferred_risk = context.risk

    for m in matched:
        route_ids.append(m["id"])
        plugins.extend(m.get("plugins", []))
        skills.extend(m.get("skills", []))
        agents.extend(m.get("agents", []))
        mcp_tools.extend(m.get("mcp_tools", []))
        r_level = m.get("risk", "routine")
        if RISK_RANK.get(r_level, 0) > RISK_RANK.get(inferred_risk, 0):
            inferred_risk = r_level

    broad = context.scope in {"repo-wide", "multi-repo", "cross-system"} or _has(
        r"\b(end[- ]to[- ]end|all\s+\d+|across all|multi[- ]host|multi[- ]repo|full\s+architecture|rebuild)\b", prompt
    )
    if broad or readiness:
        inferred_risk = max((inferred_risk, "consequential"), key=RISK_RANK.__getitem__)

    k_cfg = cfg.get("karpathy", {})
    karpathy_list: list[str] = []
    if intent in set(k_cfg.get("apply_on_intents", [])):
        k_skill = k_cfg.get("skill", "karpathy-guidelines")
        if k_skill not in skills:
            skills.insert(0, k_skill)
        karpathy_list = list(k_cfg.get("practices", []))

    consequential = RISK_RANK[inferred_risk] >= RISK_RANK["consequential"]
    if intent == "optimize":
        mode = "autoresearch-loop"
        gates += ["frozen_baseline_and_evaluator", "single_hypothesis_step", "offline_candidate_comparator"]
    elif consequential:
        mode = "full-war-room"
        verifier = cfg.get("defaults", {}).get("consequential_verifier", "independent-verifier")
        if verifier not in agents:
            agents.append(verifier)
        gates += ["independent_verification", "surgical_diff_check"]
    else:
        mode = "light"

    return Route(
        prompt=prompt,
        mode=mode,
        primary_workflow=matched[0]["workflow"] if matched else f"{intent} workflow",
        skills=list(dict.fromkeys(skills)),
        agents=list(dict.fromkeys(agents)),
        gates=list(dict.fromkeys(gates)),
        reason="Matched declarative routing.toml rules." if matched else "Applied default Karpathy risk-proportional routing.",
        confidence="high" if matched else "medium",
        project=project,
        intent=intent,
        risk=inferred_risk,
        policy_version=p_ver,
        plugins=list(dict.fromkeys(plugins)),
        mcp_tools=list(dict.fromkeys(mcp_tools)),
        karpathy_checklist=karpathy_list,
        matched_route_ids=route_ids,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Advisory TOML task router.")
    parser.add_argument("prompt", help="Prompt text to classify")
    parser.add_argument("--cwd", help="Optional working directory")
    parser.add_argument("--toml", type=Path, help="Optional explicit routing.toml path")
    args = parser.parse_args(argv)
    route = classify(args.prompt, Context(cwd=args.cwd), toml_path=args.toml)
    print(json.dumps(route.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
