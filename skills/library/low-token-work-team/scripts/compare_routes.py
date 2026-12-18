#!/usr/bin/env python3
"""Compare a lean candidate route with a stronger-model baseline."""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from pathlib import Path


def load_tasks(path: Path) -> dict[str, dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    tasks = payload.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        raise ValueError(f"{path}: tasks must be a non-empty list")
    result = {}
    for row in tasks:
        for key in ("id", "project", "risk", "credits", "accepted", "critical_failures", "rework_credits"):
            if key not in row:
                raise ValueError(f"{path}: task missing {key}")
        task_id = str(row["id"])
        if task_id in result:
            raise ValueError(f"{path}: duplicate task id {task_id}")
        result[task_id] = row
    return result


def load_plan(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    for key in ("id", "preregistered_at", "task_ids", "minimum_per_project_risk_class"):
        if key not in payload:
            raise ValueError(f"{path}: evaluation plan missing {key}")
    return payload


def read_hashed_artifact(path_text: str, expected_hash: str, label: str) -> tuple[bytes, dict | None]:
    path = Path(path_text)
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ValueError(f"{label} unavailable: {exc}") from exc
    actual = hashlib.sha256(raw).hexdigest()
    if actual != str(expected_hash).lower():
        raise ValueError(f"{label} SHA-256 mismatch")
    try:
        return raw, json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return raw, None


def compare(baseline: dict[str, dict], candidate: dict[str, dict], plan: dict) -> dict:
    baseline_ids = set(baseline)
    candidate_ids = set(candidate)
    planned_ids = {str(value) for value in plan.get("task_ids", [])}
    if not baseline_ids or baseline_ids != candidate_ids or baseline_ids != planned_ids:
        raise ValueError("baseline, candidate, and pre-registered plan must contain identical task-id sets")
    if not str(plan.get("id", "")).strip() or not str(plan.get("preregistered_at", "")).strip():
        raise ValueError("evaluation plan id and preregistered_at must be non-blank")
    minimum = int(plan.get("minimum_per_project_risk_class", 0))
    if minimum < 3:
        raise ValueError("minimum_per_project_risk_class must be at least 3")
    class_counts: dict[tuple[str, str], int] = {}
    for task_id in sorted(baseline_ids):
        base = baseline[task_id]
        cand = candidate[task_id]
        for field in ("project", "risk"):
            if not str(base.get(field, "")).strip() or cand.get(field) != base.get(field):
                raise ValueError(f"task {task_id}: project/risk class is missing or differs between routes")
        group = (str(base["project"]), str(base["risk"]))
        class_counts[group] = class_counts.get(group, 0) + 1
        if bool(cand.get("accepted")):
            if not str(cand.get("evidence_locator", "")).strip():
                raise ValueError(f"task {task_id}: accepted candidate lacks persisted evidence_locator")
            author = str(cand.get("author", "")).strip()
            evaluator = str(cand.get("independent_evaluator", "")).strip()
            if not author or not evaluator or author == evaluator:
                raise ValueError(f"task {task_id}: accepted candidate requires a distinct independent evaluator")
            provenance_raw, provenance_payload = read_hashed_artifact(
                str(cand.get("executor_provenance_path", "")),
                str(cand.get("executor_provenance_sha256", "")),
                f"task {task_id} executor provenance",
            )
            if not isinstance(provenance_payload, dict):
                raise ValueError(f"task {task_id}: executor provenance must be JSON")
            embedded = provenance_payload.pop("provenance_sha256", "")
            if embedded != hashlib.sha256(json.dumps(provenance_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest():
                raise ValueError(f"task {task_id}: executor provenance embedded hash is invalid")
            provenance_payload["provenance_sha256"] = embedded
            required_provenance = {
                "schema", "pilot_eligible", "task_id", "route_id", "executor_id", "project", "actual_model",
                "credits", "provider_receipt_reference", "route_manifest_file_sha256", "run_receipt_file_sha256",
                "raw_runtime_receipt_sha256",
            }
            if not required_provenance.issubset(provenance_payload):
                raise ValueError(f"task {task_id}: executor provenance schema is incomplete")
            if provenance_payload.get("schema") != "low-token-run-provenance/v1" or provenance_payload.get("pilot_eligible") is not True:
                raise ValueError(f"task {task_id}: executor provenance is not pilot-eligible")
            if str(provenance_payload.get("task_id")) != task_id:
                raise ValueError(f"task {task_id}: executor provenance task_id mismatch")
            if provenance_payload.get("executor_id") != author:
                raise ValueError(f"task {task_id}: candidate author does not match executor provenance")
            if provenance_payload.get("project") != cand.get("project"):
                raise ValueError(f"task {task_id}: candidate project does not match executor provenance")
            if float(provenance_payload.get("credits")) != float(cand.get("credits")):
                raise ValueError(f"task {task_id}: candidate credits do not match executor provenance")
            for field in ("route_manifest_file_sha256", "run_receipt_file_sha256", "raw_runtime_receipt_sha256"):
                if not isinstance(provenance_payload.get(field), str) or len(provenance_payload[field]) != 64:
                    raise ValueError(f"task {task_id}: executor provenance {field} is invalid")
            _, evaluator_payload = read_hashed_artifact(
                str(cand.get("evaluator_artifact_path", "")),
                str(cand.get("evaluator_artifact_sha256", "")),
                f"task {task_id} evaluator artifact",
            )
            if not isinstance(evaluator_payload, dict):
                raise ValueError(f"task {task_id}: evaluator artifact must be JSON")
            if str(evaluator_payload.get("task_id")) != task_id:
                raise ValueError(f"task {task_id}: evaluator artifact task_id mismatch")
            if evaluator_payload.get("independent_evaluator") != evaluator:
                raise ValueError(f"task {task_id}: evaluator artifact identity mismatch")
            if evaluator_payload.get("accepted") is not True:
                raise ValueError(f"task {task_id}: evaluator artifact does not accept the candidate")
            if evaluator_payload.get("executor_provenance_sha256") != hashlib.sha256(provenance_raw).hexdigest():
                raise ValueError(f"task {task_id}: evaluator artifact is not bound to the executor provenance")
            if Path(str(cand.get("evaluator_artifact_path", ""))).resolve() == Path(str(cand.get("executor_provenance_path", ""))).resolve():
                raise ValueError(f"task {task_id}: evaluator and executor provenance artifacts must be distinct")
    undersized = [f"{project}/{risk}={count}" for (project, risk), count in class_counts.items() if count < minimum]
    if undersized:
        raise ValueError("under-sized project/risk classes: " + ", ".join(sorted(undersized)))

    common = sorted(baseline_ids)
    reductions = []
    baseline_passes = 0
    candidate_passes = 0
    critical_failures = 0
    baseline_total = 0.0
    candidate_total = 0.0
    for task_id in common:
        base = baseline[task_id]
        cand = candidate[task_id]
        base_cost = max(0.0, float(base["credits"]) + float(base["rework_credits"]))
        cand_cost = max(0.0, float(cand["credits"]) + float(cand["rework_credits"]))
        baseline_total += base_cost
        candidate_total += cand_cost
        if base_cost > 0:
            reductions.append((base_cost - cand_cost) / base_cost)
        baseline_passes += bool(base["accepted"])
        candidate_passes += bool(cand["accepted"])
        critical_failures += int(cand["critical_failures"])
    baseline_rate = baseline_passes / len(common)
    candidate_rate = candidate_passes / len(common)
    median_reduction = statistics.median(reductions) if reductions else 0.0
    promoted = (
        median_reduction >= 0.70
        and candidate_rate >= baseline_rate - 0.02
        and critical_failures == 0
        and candidate_total < baseline_total
    )
    return {
        "status": "promoted" if promoted else "not-promoted",
        "evaluation_plan_id": plan["id"],
        "tasks_compared": len(common),
        "project_risk_classes": {f"{project}/{risk}": count for (project, risk), count in sorted(class_counts.items())},
        "median_credit_reduction": round(median_reduction, 4),
        "baseline_pass_rate": round(baseline_rate, 4),
        "candidate_pass_rate": round(candidate_rate, 4),
        "candidate_critical_failures": critical_failures,
        "baseline_total_credits_with_rework": round(baseline_total, 3),
        "candidate_total_credits_with_rework": round(candidate_total, 3),
        "promotion_rules": {
            "median_reduction_at_least_70_percent": median_reduction >= 0.70,
            "pass_rate_within_2_points": candidate_rate >= baseline_rate - 0.02,
            "zero_candidate_critical_failures": critical_failures == 0,
            "positive_net_savings": candidate_total < baseline_total,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline_json")
    parser.add_argument("candidate_json")
    parser.add_argument("evaluation_plan_json")
    args = parser.parse_args()
    try:
        result = compare(
            load_tasks(Path(args.baseline_json)),
            load_tasks(Path(args.candidate_json)),
            load_plan(Path(args.evaluation_plan_json)),
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, indent=2))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "promoted" else 1


if __name__ == "__main__":
    raise SystemExit(main())
