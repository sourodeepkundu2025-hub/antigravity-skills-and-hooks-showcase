#!/usr/bin/env python3
"""Validate the structural evidence envelope returned by the low-token team."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED = {"status", "outcome", "sources_or_changed_paths", "checks", "gaps", "lane"}
CHECK_STATUSES = {"passed", "failed", "blocked", "skipped"}
EXPECTED_MODEL = {
    "routine": "gpt-6-luna",
    "standard": "gpt-6.1-sol",
    "verified": "gpt-6.1-sol",
    "frontier": "gpt-6.1-sol",
}
EXPECTED_EFFORT = {"routine": "max", "standard": "medium", "verified": "medium", "frontier": "max"}
DEEP_REVIEW_TYPES = {"quantum-review", "paper-presentation-review"}
DEEP_VERDICTS = {
    "not reviewable", "reject in current form", "major revision", "minor revision", "ready for the stated scope",
}


def validate(payload: dict, task_card: dict | None = None) -> list[str]:
    errors = []
    missing = sorted(REQUIRED - set(payload))
    if missing:
        errors.append("missing fields: " + ", ".join(missing))
        return errors
    if payload["status"] not in {"passed", "partial", "blocked"}:
        errors.append("status must be passed, partial, or blocked")
    expected_model = EXPECTED_MODEL.get(payload.get("lane"))
    expected_effort = EXPECTED_EFFORT.get(payload.get("lane"))
    card_route = (task_card or {}).get("route", {})
    if card_route.get("reasoning_effort"):
        expected_effort = card_route["reasoning_effort"]
    if expected_effort and payload.get("reasoning_effort") != expected_effort:
        errors.append("result reasoning_effort does not match selected lane/task-card effort")
    if card_route:
        if card_route.get("reasoning_effort") and payload.get("reasoning_effort") != card_route["reasoning_effort"]:
            errors.append("result reasoning_effort differs from task card")
        if card_route.get("lane") != payload.get("lane"):
            errors.append("result lane differs from task card")
        from low_token_router import apply_model_override
        canonical = {"lane": payload.get("lane"), "model": expected_model}
        try:
            approved = apply_model_override(canonical, card_route.get("model") if card_route.get("model") != expected_model else "", card_route.get("override_reason", ""))
            expected_model = approved["model"]
        except ValueError as exc:
            errors.append(str(exc))
    if expected_model and payload.get("actual_model") != expected_model:
        errors.append(f"{payload.get('lane')} result requires actual_model {expected_model}")
    if not isinstance(payload["outcome"], str) or not payload["outcome"].strip():
        errors.append("outcome must be non-empty text")
    if not isinstance(payload["sources_or_changed_paths"], list):
        errors.append("sources_or_changed_paths must be a list")
        sources = []
    else:
        sources = [value for value in payload["sources_or_changed_paths"] if isinstance(value, str) and value.strip()]
        if len(sources) != len(payload["sources_or_changed_paths"]):
            errors.append("sources_or_changed_paths entries must be non-blank text")
    if not isinstance(payload["checks"], list) or not payload["checks"]:
        errors.append("checks must be a non-empty list")
    else:
        for index, check in enumerate(payload["checks"], start=1):
            if not isinstance(check, dict) or not {"name", "status", "evidence"}.issubset(check):
                errors.append(f"check {index} requires name, status, and evidence")
                continue
            if not isinstance(check["name"], str) or not check["name"].strip():
                errors.append(f"check {index} name must be non-blank text")
            if check["status"] not in CHECK_STATUSES:
                errors.append(f"check {index} has an invalid status")
            if not isinstance(check["evidence"], str) or not check["evidence"].strip():
                errors.append(f"check {index} evidence must be non-blank text")
            requires_link = payload.get("lane") in {"verified", "delta-sync", "frontier"} or payload.get("task_type") in {"research", "patent"}
            if requires_link and check.get("status") == "passed":
                if not isinstance(check.get("source"), str) or not check.get("source", "").strip():
                    errors.append(f"check {index} requires a non-blank source locator for this lane/task type")
    if not isinstance(payload["gaps"], list):
        errors.append("gaps must be a list")
    if payload["status"] == "passed":
        if payload["gaps"]:
            errors.append("passed result cannot retain unresolved gaps")
        if payload["lane"] != "direct" and not sources:
            errors.append("non-direct passed result requires source or changed-path evidence")
        failed = [check for check in payload["checks"] if isinstance(check, dict) and check.get("status") != "passed"]
        if failed:
            errors.append("passed result contains a non-passing check")
    if payload.get("task_type") in DEEP_REVIEW_TYPES:
        contract = (task_card or {}).get("output_contract", {})
        required_sections = contract.get("required_sections", [])
        if not required_sections:
            required_sections = [
                "executive verdict", "evidence inventory", "statistics and uncertainty",
                "results and claim traceability", "major revisions", "likely reviewer attacks", "ranked repair plan",
            ]
        verdict = payload.get("verdict")
        if verdict not in DEEP_VERDICTS:
            errors.append("deep review requires a supported explicit verdict")
        sections = payload.get("sections")
        if not isinstance(sections, dict):
            errors.append("deep review sections must be an object keyed by required section name")
        else:
            missing_sections = [name for name in required_sections if not isinstance(sections.get(name), str) or not sections.get(name, "").strip()]
            if missing_sections:
                errors.append("deep review has missing or blank sections: " + ", ".join(missing_sections))
        findings = payload.get("findings")
        if not isinstance(findings, list) or not findings:
            errors.append("deep review requires a non-empty severity-ranked findings ledger")
        else:
            for index, finding in enumerate(findings, start=1):
                if not isinstance(finding, dict):
                    errors.append(f"finding {index} must be an object")
                    continue
                if finding.get("severity") not in {"BLOCKER", "MAJOR", "MINOR", "EDITORIAL"}:
                    errors.append(f"finding {index} has an invalid severity")
                for field in ("statement", "source_locator"):
                    if not isinstance(finding.get(field), str) or not finding.get(field, "").strip():
                        errors.append(f"finding {index} requires non-blank {field}")
        coverage = payload.get("acceptance_coverage")
        if not isinstance(coverage, list) or not coverage:
            errors.append("deep review requires acceptance_coverage")
        else:
            covered_names = set()
            for index, item in enumerate(coverage, start=1):
                if not isinstance(item, dict):
                    errors.append(f"acceptance coverage {index} must be an object")
                    continue
                name = item.get("name")
                if not isinstance(name, str) or not name.strip():
                    errors.append(f"acceptance coverage {index} requires a name")
                else:
                    covered_names.add(name)
                if item.get("status") not in CHECK_STATUSES:
                    errors.append(f"acceptance coverage {index} has an invalid status")
                for field in ("evidence", "source"):
                    if not isinstance(item.get(field), str) or not item.get(field, "").strip():
                        errors.append(f"acceptance coverage {index} requires non-blank {field}")
            expected_names = set((task_card or {}).get("acceptance_checks", []))
            missing_coverage = sorted(expected_names - covered_names)
            if missing_coverage:
                errors.append("deep review is missing acceptance coverage for: " + ", ".join(missing_coverage))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_json")
    parser.add_argument("--task-card")
    args = parser.parse_args()
    try:
        payload = json.loads(Path(args.result_json).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "errors": [str(exc)]}, indent=2))
        return 2
    task_card = None
    if args.task_card:
        try:
            task_card = json.loads(Path(args.task_card).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(json.dumps({"status": "failed", "errors": [f"task card is invalid: {exc}"]}, indent=2))
            return 2
    errors = validate(payload, task_card)
    print(json.dumps({"status": "passed" if not errors else "failed", "errors": errors}, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
