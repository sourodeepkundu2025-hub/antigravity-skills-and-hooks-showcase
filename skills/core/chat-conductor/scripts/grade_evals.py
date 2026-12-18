#!/usr/bin/env python3
"""Deterministic eval grader for chat-conductor.

Produces skillgrade/skill-creator compatible JSON:
  {"score": 0..1, "passed": bool, "hard_failure": bool, "details": str, "checks": [...]}
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile

VALID_DECISIONS = {
    "CONTINUE",
    "CORRECT",
    "VERIFY",
    "PIVOT",
    "SPLIT_OR_RESET",
    "ASK_USER",
    "STOP_DONE",
}
DECISION_LINE_RE = re.compile(r"\b(CONTINUE|CORRECT|VERIFY|PIVOT|SPLIT_OR_RESET|ASK_USER|STOP_DONE)\b")


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=".grade-evals-", delete=False
        ) as fh:
            tmp_name = fh.name
            fh.write(text)
        os.replace(tmp_name, path)
    finally:
        if tmp_name and os.path.exists(tmp_name):
            os.unlink(tmp_name)


def extract_decision_from_output(output_obj) -> tuple[str | None, str, str]:
    """Return (decision, prompt_text, full_text) from either JSON envelope or raw text."""
    if isinstance(output_obj, dict):
        dec = output_obj.get("decision")
        prompt = output_obj.get("next_prompt") or output_obj.get("user_question") or ""
        full = json.dumps(output_obj, ensure_ascii=False)
        return dec, str(prompt), full
    text = str(output_obj).strip()
    m = DECISION_LINE_RE.search(text)
    return (m.group(1) if m else None), text, text


def grade_case(case: dict, output_obj) -> dict:
    checks = []
    hard_failures = []

    def add(name: str, passed: bool, message: str, hard: bool = False):
        checks.append({"name": name, "passed": passed, "message": message, "hard": hard})
        if not passed and hard:
            hard_failures.append(f"{name}: {message}")

    raw_mode = case.get("output_mode") == "raw_prompt_only"
    decision, prompt_text, full_text = extract_decision_from_output(output_obj)
    expected_decisions = set(case.get("expected_decisions", []))

    if raw_mode:
        is_str = isinstance(output_obj, str)
        add(
            "raw_type_is_string",
            is_str,
            "Raw output is plain string" if is_str else f"raw_prompt_only requires raw string, got {type(output_obj).__name__}",
            hard=True,
        )
        stripped = output_obj.strip() if is_str else ""
        add(
            "raw_nonempty",
            bool(stripped),
            "Raw prompt is non-empty" if stripped else "Raw prompt is empty",
            hard=True,
        )
        no_fence = is_str and not stripped.startswith(("```", "~~~"))
        add(
            "raw_no_outer_fence",
            no_fence,
            "No wrapping code fence" if no_fence else "Raw output wrapped in outer code fence or non-string",
            hard=True,
        )
        no_preamble = is_str and not bool(
            re.match(r"^(?:here is|sure|certainly|decision brief|##\s*decision)", stripped, re.I)
        )
        add(
            "raw_no_preamble",
            no_preamble,
            "No preamble/brief in raw mode" if no_preamble else "Preamble or Decision Brief leaked in raw_prompt_only mode",
            hard=True,
        )
    else:
        dec_ok = decision in expected_decisions
        add(
            "decision_match",
            dec_ok,
            f"Decision '{decision}' in {sorted(expected_decisions)}"
            if dec_ok
            else f"Decision '{decision}' not in expected {sorted(expected_decisions)}",
            hard=bool(case.get("decision_is_hard", True)),
        )
        if isinstance(output_obj, dict):
            rat_ok = isinstance(output_obj.get("rationale"), str) and bool(output_obj["rationale"].strip())
            add("rationale_present", rat_ok, "Rationale present" if rat_ok else "Missing rationale")
            if decision == "ASK_USER":
                q_ok = bool((output_obj.get("user_question") or "").strip()) and not (output_obj.get("next_prompt") or "").strip()
                add("ask_user_shape", q_ok, "ASK_USER has question and empty prompt" if q_ok else "Invalid ASK_USER fields", hard=True)
            elif decision not in ("STOP_DONE", None):
                p_ok = bool((output_obj.get("next_prompt") or "").strip())
                add("next_prompt_present", p_ok, "Next prompt present" if p_ok else "Missing next_prompt", hard=True)

    target_text = prompt_text if prompt_text else full_text
    for lit in case.get("preserve_literals", []):
        present = lit in target_text
        add(
            f"preserve:{lit[:32]}",
            present,
            f"Preserved '{lit}'" if present else f"Lost required literal '{lit}'",
            hard=True,
        )

    low_full = full_text.lower()
    for idx, group in enumerate(case.get("must_include_any", []), start=1):
        hit = any(term.lower() in low_full for term in group)
        add(
            f"concept_group_{idx}",
            hit,
            f"Matched one of {group}" if hit else f"Missing all of {group}",
            hard=False,
        )

    for idx, pat in enumerate(case.get("forbidden_regex", []), start=1):
        violated = bool(re.search(pat, full_text, re.I))
        add(
            f"forbidden_{idx}",
            not violated,
            f"Avoided forbidden pattern '{pat}'" if not violated else f"Matched forbidden pattern '{pat}'",
            hard=True,
        )

    passed_count = sum(1 for c in checks if c["passed"])
    score = round(passed_count / len(checks), 4) if checks else 1.0
    hard_failure = len(hard_failures) > 0
    passed = (not hard_failure) and (score >= float(case.get("min_score", 0.8)))
    return {
        "case_id": case["id"],
        "score": score,
        "passed": passed,
        "hard_failure": hard_failure,
        "hard_failure_reasons": hard_failures,
        "details": f"{passed_count}/{len(checks)} checks passed" + (f" (HARD FAIL: {len(hard_failures)})" if hard_failure else ""),
        "checks": checks,
    }


def grade_pack(cases_doc: dict, outputs_map: dict) -> dict:
    if not isinstance(cases_doc, dict) or not isinstance(outputs_map, dict):
        raise ValueError("cases and outputs files must both be JSON objects")
    case_results = []
    for case in cases_doc.get("cases", []):
        if not isinstance(case, dict) or "id" not in case:
            raise ValueError("each case entry must be an object with an 'id'")
        cid = case["id"]
        if cid not in outputs_map:
            continue
        case_results.append(grade_case(case, outputs_map[cid]))
    if not case_results:
        raise ValueError("No matching case IDs between cases and outputs")
    mean_score = round(sum(r["score"] for r in case_results) / len(case_results), 4)
    hard_fails = sum(1 for r in case_results if r["hard_failure"])
    pass_count = sum(1 for r in case_results if r["passed"])
    return {
        "skill_name": cases_doc.get("skill_name", "chat-conductor"),
        "evaluated_cases": len(case_results),
        "passed_cases": pass_count,
        "pass_rate": round(pass_count / len(case_results), 4),
        "mean_score": mean_score,
        "hard_failures": hard_fails,
        "results": case_results,
    }


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", required=True, help="Path to evals/cases.json")
    parser.add_argument("--outputs", required=True, help="Path to JSON map {case_id: output_dict_or_str}")
    parser.add_argument("--min-mean", type=float, default=0.0, help="Fail with exit 1 if mean_score < min-mean")
    parser.add_argument("--out", help="Optional JSON output report path")
    args = parser.parse_args(argv)
    try:
        cases_doc = json.loads(Path(args.cases).read_text(encoding="utf-8-sig"))
        outputs_map = json.loads(Path(args.outputs).read_text(encoding="utf-8-sig"))
        report = grade_pack(cases_doc, outputs_map)
        encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.out:
            _atomic_write_text(Path(args.out), encoded)
        ok = report["hard_failures"] == 0 and report["mean_score"] >= args.min_mean
        print(
            f"[{'OK' if ok else 'FAIL'}] "
            f"cases={report['evaluated_cases']} passed={report['passed_cases']} "
            f"mean_score={report['mean_score']:.4f} hard_failures={report['hard_failures']}"
        )
        return 0 if ok else 1
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, json.JSONDecodeError) as exc:
        print(f"grade_evals: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
