---
name: karpathy-guidelines
description: "Apply Karpathy engineering discipline (understand, simplicity, surgical diffs, fail-closed checks, Windows hygiene). Trigger: implement, fix, refactor."
---

# Karpathy Engineering Guidelines

Apply these four everyday practices across software, research/QML, UI, agent/TOML, and MCP work, plus the bounded improvement loop when optimizing. Read [engineering-principles.md](./references/engineering-principles.md) when scoping consequential or multi-file changes.

## 1. Four Everyday Practices (Always Active on Build / Fix / Refactor)

1. **Think Before Coding (`understand_first`)**
   - Inspect live repository/runtime sources before proposing edits; historic handoffs and memories are leads, not current truth.
   - **Pre-Code Contract Verification:** For research or multi-module extensions, verify proposed contracts against live baseline code (capacities, invariants, denominators, schemas) before writing implementation code.
   - State material assumptions and tradeoffs explicitly. Ask only when an unresolved choice changes correctness, safety, external impact, cost, or outcome.
2. **Simplicity First (`simplest_complete`)**
   - Build the simplest solution that satisfies real requirements using existing project seams.
   - Reject speculative abstractions and unused flags while retaining real error handling, security, accessibility, lineage, and recovery.
3. **Surgical / Attributable Changes (`surgical_diff`)**
   - Every changed line must trace directly to the authorized request. Never rewrite neighboring style or erase dirty user worktrees.
4. **Goal-Driven Execution, Fail-Closed Safety & Windows Hygiene (`observable_checks`)**
   - Convert every request into runnable checks (`reproduce -> regression test -> minimal fix -> rerun`). Separate unit-test pass from UI rendering, document layout, hardware parity, or live API health.
   - **Fail-Closed Safety Gates (`F-1`–`F-7`):** Fail closed on missing required dependencies or safety keys (`F-1`/`F-3`), test all 3 Windows/POSIX path slash forms (`F-2`), keep docstring-to-test parity with zero hardcoded project strings (`F-4`), handle multi-suffix extensions (`.synctex.gz`) + atomic gated writes + explicit `encoding="utf-8", errors="replace"` subprocesses (`F-5`), pair static and executable verifiers (`F-6`), and guard `isinstance(x, int) and not isinstance(x, bool)` + synced thresholds (`F-7`).
   - **PowerShell 5.1 & Headless Test Discipline:** Always set `$env:PYTHONDONTWRITEBYTECODE="1"`, run `python -B`, pipe multi-line inline Python via `@'...'@ | python -B -` (use `;` + `$LASTEXITCODE`, never `&&`), and set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` + `MPLBACKEND=Agg` for headless pytest runs.

## 2. Bounded Improvement Loop (Explicit Optimization / Benchmark Tasks Only)

When optimizing, tuning, benchmarking, or running ablations, pair with `autoresearch`:
1. Lock allowed files, stop condition, and baseline identity (`harness_id`, `dataset_id`, `environment_id`, `protocol_id`).
2. Test **one coherent hypothesis** per run; time benchmarks with **5-repeat warm-import median ± IQR** on matched cohorts, and verify **dual-build determinism (`logical_hash`)** on knowledge/index builds.
3. Gate candidates offline with [evaluate_workflow_candidate.py](./scripts/evaluate_workflow_candidate.py) (rejecting any guardrail regression even if secondary metrics rise):
   ```powershell
   $env:PYTHONDONTWRITEBYTECODE="1"
   py -3.12 -B "${PLUGIN_ROOT}\skills\karpathy-guidelines\scripts\evaluate_workflow_candidate.py" baseline.json candidate.json plan.json
   ```
4. Keep only non-regressing wins (`method_promoted = false` until confirmatory sign-off). Log negative/null runs honestly; never auto-reset Git or auto-push.

## 3. Application by Work Type

| Domain | Required Observable Verification |
|---|---|
| **Code (`py`/`ts`/`js`/`rs`)** | Isolated `.venvs` + `python -B` + `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` + `MPLBACKEND=Agg` + regression test |
| **Frontend / UI** | Build check + visual/DOM interaction check + keyboard/a11y sanity |
| **Quantum / ML Research** | Fixed splits, matched `[C-Surr]`/`[Q-0CZ]` baselines, simulator-vs-QPU boundary explicit, 5-rep median ± IQR timing |
| **Agents / Skills / TOML** | `tomllib`/YAML parse, `<= 160` char quoted descriptions, `quick_validate.py`, `GetAllPlugins` RPC `0` exclusions |
| **MCP / Connectors** | Distinguish `configured` vs `loaded` vs `authenticated` vs `reachable`; owner fingerprint before remote writes |
| **Personal Brain / Search** | Exact (`2.0`) -> FTS5 (`1.0`) -> Graph (`0.6`), dual-build `logical_hash` parity, immutable commit/line citations |
