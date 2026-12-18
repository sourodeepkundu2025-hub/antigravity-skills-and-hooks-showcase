---
name: autoresearch
description: "Run bounded single-hypothesis optimization/research loops with frozen baselines, guardrail checks, and Windows test hygiene. Trigger: autoresearch, ablation."
---

# AutoResearch — Bounded Evidence & Improvement

Read [engineering-principles.md](../karpathy-guidelines/references/engineering-principles.md) (mirrored at `${USER_HOME}\.codex\policies\ENGINEERING_PRINCIPLES.md`). Use for explicit research/optimization loops, not ordinary edits or questions.

## 1. Establish Outcome, Authority & Pre-Code Contract Verification

- Inspect live sources and resolve only material missing decisions. Lock the hypothesis, allowed files/tools/data, output location, and explicit stop condition (iteration/time cap).
- **Pre-Code Contract Verification (Wave 1 -> Wave 2 Gate):** Before writing candidate code, verify every proposed mechanism/contract live against the frozen baseline codebase (capacities, hop distributions, denominator conservation, runtime budgets) to eliminate broken designs at zero compute cost.

## 2. Frozen Baseline & Deterministic Harness

- Preserve exact baseline identities (`run_id`, `artifact_locator`, `harness_id`, `dataset_id`, `environment_id`, `protocol_id`), evaluator, splits, and required guardrails before editing.
- **Fail-Closed Safety Gates (`F-1`–`F-7`):** Fail closed on missing audit dependencies or required keys (`F-1`, `F-3`), use cross-platform Windows path regexes (`F-2`), maintain docstring-to-test parity with zero project hardcoding (`F-4`), check multi-suffix debris (`.synctex.gz`) + atomic gated writes + explicit UTF-8 subprocesses (`F-5`), pair static and shell verifiers (`F-6`), and guard `bool`-is-`int` + synced thresholds (`F-7`).
- **Windows Execution & Timing Discipline:** Run Python via PowerShell 5.1 `@'...'@ | python -B -` with `$env:PYTHONDONTWRITEBYTECODE="1"`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, and `MPLBACKEND=Agg`. Measure runtime strictly via **5-repeat warm-import median ± IQR** on matched cohorts (never single-run Windows timing). On knowledge/index builds, verify **dual-build determinism** (identical `logical_hash` across two clean builds).

## 3. Bounded Single-Hypothesis Loop

- Test **one coherent hypothesis** per iteration (`H1..Hk`) against the fixed evaluator; log every hypothesis in `HYPOTHESIS_LOG.jsonl` / `evals/EXPERIMENTS.md`.
- Guard correctness, security, recall/abstention, lineage, and citation accuracy alongside target metrics. **Reject any guardrail regression** (e.g., reject `EXP-001` on recall drop even if secondary metrics improve; accept only clean non-regressing wins like `EXP-002`) and honestly `REVERT` regressions.
- Never alter the evaluator mid-comparison, loop indefinitely, auto-reset Git, disable permissions, or spend cloud/QPU quota automatically.

## 4. Offline Verification & Promotion Gate

Compare recorded JSON summaries with `evaluate_workflow_candidate.py`:
```powershell
$env:PYTHONDONTWRITEBYTECODE="1"
py -3.12 -B "${PLUGIN_ROOT}\skills\karpathy-guidelines\scripts\evaluate_workflow_candidate.py" baseline.json candidate.json plan.json
```
(`${USER_HOME}\.codex\tools\evaluate_workflow_candidate.py` is an identical mirror.) Keep `method_promoted = false` until locked confirmatory evaluation passes `independent-verifier` (and `foundry-gate5-auditor` / Cold Gate 6 for Q1 research) plus explicit owner approval for any remote write.
