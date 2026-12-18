# Evidence-Led Engineering & Bounded Improvement (Karpathy Adaptation)

Adapted cleanly for Sourodeep's personal multi-host environment (`Antigravity`, `OpenAI Codex`, `Claude Code`, `${WORKSPACE_ROOT}\hub`) from local principles inspired by `karpathy/autoresearch` (`228791fb`) and `multica-ai/andrej-karpathy-skills` (`2c606141`). No upstream unbounded-loop, `git reset`, or permission-bypass rules are adopted.

## 1. Four Everyday Engineering Practices

1. **Understand before changing.** Establish the user's intended outcome, inspect actual repository/runtime state, and identify invariants that must remain intact. Surface material assumptions and tradeoffs upfront; ask only when a missing decision changes correctness, safety, external impact, cost, or outcome.
2. **Keep the solution as simple as real requirements allow.** Reuse established modules and conventions. Avoid speculative abstractions, premature frameworks, and dead configuration while preserving real error handling, security boundaries, traceability, and recovery.
3. **Keep changes surgical and attributable.** Every modified line must serve the authorized scope. Preserve dirty worktrees and unrelated code; clean up only task-created temporary artifacts.
4. **Define and prove observable outcomes.** Express success as verifiable checks before concluding. Reproduce bugs before patching, add regression tests, and keep unit tests distinct from live connector, UI rendering, LaTeX/DOCX layout, or QPU hardware proof.

For small direct questions and single-step safe edits, apply these four practices quietly without forcing PRDs, multi-agent rosters, or ceremony.

## 2. Bounded Improvement Experiments

Use only on explicit optimization, benchmarking, or research-ablation tasks:

1. **Scope & stop condition:** Define editable files, evaluation command, and explicit iteration/time cap upfront.
2. **Frozen baseline:** Record `run_id`, `artifact_locator`, `harness_id`, `dataset_id`, `environment_id`, and `protocol_id` before changing behavior.
3. **Single-hypothesis step:** Change one coherent factor per iteration so gains or regressions remain attributable.
4. **Multi-metric guardrails:** Compare candidate vs baseline via `evaluate_workflow_candidate.py` across target improvement metrics and non-regression guardrails.
5. **Honest ledger:** Keep only candidates that pass all required checks without breaching `max_regression` tolerances (or match metrics with simpler code). Preserve failed and null runs in `evals/EXPERIMENTS.md`.
6. **Human promotion gate:** Offline eligibility (`candidate_eligible: true`, `promoted: false`) still requires independent verification (`independent-verifier`) for consequential adoption and explicit owner approval for any remote write.
