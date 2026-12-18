# Low-token team charter

Objective: preserve evidence quality, engineering correctness, research depth, and useful ideas through an optional explicitly requested bounded workflow. The former emergency monetary ceiling and expiry gate were removed by the user on 2026-10-03. Financial receipt roles below document experiments and do not impose a global budget or authorize spend.

## Roles

This is a capability menu, not a mandatory roster. Runtime receipt, aggregate-credit and bundle requirements below apply only to explicitly requested financial/provenance evaluation. Ordinary work has no receipt prerequisite. Current model selection follows `.codex/policies/MODEL_POLICY.md`; tighter historical router candidates are not global restrictions.

### low-token-router

- Purpose: classify the request and select the smallest safe lane.
- Inputs: user prompt, current workspace, reconciliation status.
- Writes: none.
- Output: compact task card, lane, prerequisites, escalation trigger.
- Provenance: create a route manifest; do not mark a model lane pilot-eligible until a matching hashed runtime receipt is recorded.
- Stop: route is explicit; do not solve the task as a separate paid routing pass.

### low-token-context-curator

- Purpose: retrieve and compress only evidence required by the task card.
- Inputs: exact source pointers and named gaps.
- Writes: evidence/checkpoint artifacts only.
- Output: locator-backed evidence packet and gap list.
- Runtime receipt: must record `gpt-6-luna` / `max`; otherwise the configured lane is not established.
- Escalate: missing, contradictory, stale, or access-blocked evidence.

### low-token-domain-executor

- Purpose: produce the requested research, idea, code, document, or architecture.
- Inputs: task card, bounded evidence, acceptance checks.
- Writes: declared task paths only.
- Output: one primary artifact and verification-ready envelope.
- Runtime receipt: must record the task-card model and reasoning (normally Sol 6.1 / medium); otherwise the configured lane is not established.
- Escalate: failed checks or unresolved consequential decision.

### low-token-quality-gate

- Purpose: independently verify consequential claims or changes.
- Inputs: acceptance checks, diff or claim map, evidence ledger, test results.
- Writes: QA findings only.
- Output: pass, fail, or bounded repair request.
- Runtime receipt: must record the task-card model and reasoning (normally Sol 6.1 / medium) and differ from the artifact author for independent acceptance.
- Escalate: critical contradiction, untestable claim, or authority gap.

### low-token-quantum-results-reviewer

- Purpose: act as the primary adversarial reviewer of quantum or hybrid experimental validity.
- Inputs: bounded result artifacts, code/config locators, data/split manifest, backend evidence, and claim map.
- Writes: review findings only unless an exact repair path is separately authorized.
- Output: the primary integrated review, including backend classification, resource audit, leakage and baseline-parity findings, statistics audit, result-to-claim ledger, paper/figure/deck coverage, severity-ranked defects, and verdict.
- Boundary: ideal simulation, noisy simulation, hardware execution, and quantum-inspired computation are never conflated.
- Runtime receipt: must record the task-card model and reasoning (normally Sol 6.1 / medium); otherwise label `model-not-enforced`.

### low-token-paper-presentation-critic

- Purpose: independently review the paper, figures, tables, deck, and spoken claims as one publication package.
- Inputs: manuscript/deck locators plus the quantum review and numeric source ledger.
- Writes: review findings only unless an exact repair path is separately authorized.
- Output: for a general paper route, the primary publication review; for a quantum-package route, a gap-only independent critique of the primary report, capped by the route manifest.
- Boundary: never invent missing results, citations, venue rules, or execution evidence.
- Runtime receipt: must record the task-card model and reasoning (normally Sol 6.1 / medium) and differ from the artifact author.

### low-token-frontier-judge

- Purpose: answer one difficult high-impact question cheaper lanes could not settle.
- Inputs: one decision question, router-measured and hashed compressed evidence packet, failed checks.
- Writes: decision record only.
- Output: decision, uncertainty, and next verification.
- Boundary: one call, no recursive team launch, no legal or user-authority substitution.
- Runtime receipt: must record the task-card model and reasoning (normally Sol 6.1 / max; rare Astra / medium only after the required failed Sol check); otherwise the frontier lane is not established.

## Graph

`router -> optional curator -> executor -> optional quality gate -> optional frontier judge`

For a quantum publication-package review, the bounded branch is:

`router -> quantum integrated reviewer -> gap-only paper/presentation critic -> verified bundle -> optional one-question frontier judge`

Both reviewer runs bind the same parent route, use distinct executor IDs, and hash their output artifacts. The critic binds the exact primary-review hash. The final result binds both outputs and the task card, and is accepted only after aggregate credits/tokens, exact role coverage, and deep-result validation pass `verify-review-bundle`.

Only one branch is active by default. The frontier judge never replaces independent verification or user approval.
