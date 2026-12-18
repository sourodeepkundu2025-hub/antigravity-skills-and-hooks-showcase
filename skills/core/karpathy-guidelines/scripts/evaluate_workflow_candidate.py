"""Compare recorded summaries offline. No experiment execution or promotion authority."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def finite(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def evaluate(baseline: dict, candidate: dict, plan: dict) -> dict:
    problems: list[str] = []
    improvements: list[dict] = []
    result = {
        "candidate_eligible": False,
        "promoted": False,
        "independent_review_required": True,
        "problems": problems,
        "improvements": improvements,
        "limit": "Summary comparison cannot prove source authenticity, billing or causal attribution.",
    }
    if not all(isinstance(value, dict) for value in (baseline, candidate, plan)):
        problems.append("Records and plan must be objects")
        return result
    for key in ("harness_id", "dataset_id", "environment_id", "protocol_id"):
        if not isinstance(baseline.get(key), str) or not baseline[key].strip() or candidate.get(key) != baseline[key]:
            problems.append(f"Missing or incomparable {key}")
    for label, run in (("baseline", baseline), ("candidate", candidate)):
        for key in ("run_id", "artifact_locator"):
            if not isinstance(run.get(key), str) or not run[key].strip():
                problems.append(f"Missing {label} {key}")
    if baseline.get("run_id") == candidate.get("run_id"):
        problems.append("Baseline and candidate must be distinct runs")
    checks, metrics = plan.get("required_checks"), plan.get("metrics")
    if not isinstance(checks, list) or not checks or not all(isinstance(key, str) and key.strip() for key in checks):
        problems.append("Declare nonempty required acceptance checks")
        checks = []
    for label, run in (("baseline", baseline), ("candidate", candidate)):
        observed = run.get("checks", {})
        for key in checks:
            if not isinstance(observed, dict) or observed.get(key) is not True:
                problems.append(f"{label} check failed/missing: {key}")
    if not isinstance(metrics, dict) or not metrics:
        problems.append("Declare nonempty guarded metrics")
        metrics = {}
    for key, rule in metrics.items():
        if not isinstance(rule, dict):
            problems.append(f"Invalid metric rule: {key}")
            continue
        direction = rule.get("direction")
        minimum, tolerance = rule.get("min_improvement"), rule.get("max_regression")
        if direction not in {"higher", "lower"} or not finite(minimum) or minimum <= 0 or not finite(tolerance) or tolerance < 0:
            problems.append(f"Invalid metric rule: {key}")
            continue
        values = [run.get("metrics", {}).get(key) if isinstance(run.get("metrics"), dict) else None for run in (baseline, candidate)]
        if not all(finite(value) for value in values):
            problems.append(f"Missing/nonfinite metric: {key}")
            continue
        gain = (values[1] - values[0]) * (1 if direction == "higher" else -1)
        if gain < -tolerance:
            problems.append(f"Guarded metric regressed: {key}")
        if gain >= minimum:
            improvements.append({"metric": key, "gain": round(gain, 6)})
    if not improvements:
        problems.append("No declared meaningful improvement")
    result["candidate_eligible"] = not problems
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(*(json.loads(path.read_text(encoding="utf-8")) for path in (args.baseline, args.candidate, args.plan)))
    except (OSError, ValueError) as error:
        result = {"candidate_eligible": False, "promoted": False, "problems": [f"{type(error).__name__}: input unavailable or invalid"]}
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["candidate_eligible"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
