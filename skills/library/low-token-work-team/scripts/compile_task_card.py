#!/usr/bin/env python3
"""Compile a raw prompt into a compact task card without calling a model."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from low_token_router import classify_prompt, apply_model_override


ACCEPTANCE_CHECKS = {
    "regulated-compliance": [
        "current source or connector coverage is explicit",
        "traceability and approval boundaries are preserved",
        "no unsupported release or device-impact claim",
    ],
    "research-patent": [
        "material claims resolve to primary-source locators",
        "facts, inference, contradictions, and negative evidence are separated",
        "novelty and legal conclusions remain appropriately bounded",
    ],
    "engineering": [
        "current repository and dirty worktree are inspected",
        "focused tests or deterministic checks cover the change",
        "diff and regression risks are reviewed",
    ],
    "portfolio": [
        "result is technically specific and useful to the intended audience",
        "feasibility, differentiation, and claim boundaries are explicit",
    ],
    "agent-system": [
        "routing and tool behavior are observable",
        "no unnecessary agent activation or security regression",
        "quality and token claims are measured rather than assumed",
    ],
}

TASK_TYPE_CHECKS = {
    "research": [
        "search scope and source-quality rule are explicit",
        "freshness and contradictory evidence are assessed",
    ],
    "quantum-research": [
        "execution backend is classified as hardware, noisy simulation, ideal simulation, or unexecuted proposal",
        "quantum resources, data split, classical baselines, seeds, and uncertainty are reported",
        "claims do not imply quantum advantage without a matched resource-aware comparison",
    ],
    "quantum-review": [
        "backend, qubits, circuit depth, shots, gates, trainable parameters, seeds, and noise assumptions are audited",
        "data leakage, preprocessing, split parity, compute budget, and classical baselines are matched",
        "statistics include uncertainty, effect size, calibration where relevant, and multiple-comparison handling",
        "every reported result and figure is traceable to an executable artifact or explicitly marked unverified",
        "quantum advantage, novelty, and readiness claims are no stronger than the evidence",
    ],
    "paper-presentation-review": [
        "novelty, methods, results, limitations, reproducibility, and venue fit are reviewed",
        "paper, tables, figures, slides, and spoken claims are numerically and semantically consistent",
        "major defects, minor defects, missing evidence, likely reviewer attacks, and a verdict are explicit",
    ],
    "patent": [
        "research evidence and patentability conclusions remain separate",
        "claim or novelty language is tied to prior-art locators and human/legal review",
    ],
    "engineering": [
        "behavioral acceptance criteria are observable",
    ],
    "product": [
        "the intended user, decision, and value proposition are explicit",
    ],
    "agent-system": [
        "routing behavior is tested on realistic prompts",
    ],
}


def compile_card(prompt: str, source_reference: str, data_classification: str, mode: str, frontier: bool, model_override: str = "", override_reason: str = "") -> dict:
    if data_classification == "secret":
        raise ValueError("Secret input must be replaced with safe metadata or locators before task-card compilation")
    clean_prompt = " ".join(prompt.split())
    route = apply_model_override(classify_prompt(clean_prompt, frontier, "pending", mode), model_override, override_reason)
    task_id = hashlib.sha256(clean_prompt.encode("utf-8")).hexdigest()[:12]
    deep_review = route["output_depth"] == "deep-review"
    context_budget = 6000 if route["operating_mode"] == "sol-surgical" else (5000 if deep_review else 3000)
    checks = list(dict.fromkeys(ACCEPTANCE_CHECKS[route["category"]] + TASK_TYPE_CHECKS[route["task_type"]]))
    required_sections = ["outcome", "evidence", "gaps", "verdict"]
    if route["task_type"] == "quantum-review":
        required_sections = [
            "executive verdict", "evidence inventory", "quantum execution audit", "data and leakage audit",
            "classical baseline parity", "statistics and uncertainty", "results and claim traceability",
            "paper structure and venue readiness", "figures and tables", "presentation consistency",
            "slide-by-slide critique", "major revisions", "minor revisions", "likely reviewer attacks", "ranked repair plan",
        ]
    elif route["task_type"] == "paper-presentation-review":
        required_sections = [
            "executive verdict", "evidence inventory", "novelty and significance", "methods completeness",
            "statistics and results", "claim traceability", "figures and tables", "slide-by-slide critique",
            "paper-slide consistency", "limitations and reproducibility", "major revisions", "minor revisions",
            "likely reviewer questions", "ranked repair plan",
        ]
    return {
        "task_id": task_id,
        "outcome": clean_prompt,
        "source_of_truth": source_reference,
        "data_classification": data_classification,
        "route": route,
        "inputs": [source_reference] if source_reference else [],
        "acceptance_checks": checks,
        "context_budget_tokens": context_budget,
        "output_contract": {
            "depth": route["output_depth"],
            "target_output_tokens": route["target_output_tokens"],
            "required_sections": required_sections,
            "thin_summary_prohibited": deep_review,
            "single_integrated_deliverable": True,
        },
        "evidence_packet": {
            "include": ["artifact index", "only facts needed by acceptance checks", "exact locators", "shared claim/evidence ledger", "contradictions and gaps"],
            "exclude": ["full chat history", "unrelated repository files", "whole skill catalogs", "credentials or private payloads"],
            "oversize_policy": "use linked bounded review phases or return not reviewable; never silently thin required coverage",
        },
        "execution_contract": {
            "primary_outputs": 1,
            "repair_passes": 1,
            "parallel_agents_max": 2,
            "frontier_questions_max": 1 if route["operating_mode"] == "sol-surgical" else 0,
            "review_plan": route.get("review_plan", {}),
            "review_bundle_required": bool(route.get("review_plan")),
        },
        "result_fields": ["status", "outcome", "sources_or_changed_paths", "checks", "gaps", "lane", "task_type", "actual_model", "reasoning_effort"],
        "stop_condition": "Every acceptance check has observable evidence, or the result is explicitly partial/blocked with the missing evidence named.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--source-reference", default="")
    parser.add_argument("--data-classification", choices=("public", "internal", "controlled", "secret"), default="internal")
    parser.add_argument("--mode", choices=("auto", "economy-uplift", "sol-surgical"), default="auto")
    parser.add_argument("--frontier", action="store_true")
    parser.add_argument("--model-override", choices=("gpt-6-sol", "gpt-6-astra"), default="")
    parser.add_argument("--override-reason", default="")
    parser.add_argument("--output")
    args = parser.parse_args()
    try:
        card = compile_card(args.prompt, args.source_reference, args.data_classification, args.mode, args.frontier, args.model_override, args.override_reason)
    except ValueError as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc)}, indent=2))
        return 2
    rendered = json.dumps(card, indent=2) + "\n"
    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
