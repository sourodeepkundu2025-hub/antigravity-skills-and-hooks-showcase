---
name: low-token-work-team
description: 'Optional explicitly requested token-efficiency workflow preserving full verification gates. Trigger: low-token team.'
---

# Low Token Work Team

Preserve the quality gate, not the historic volume of agents or conversation. The target is to use Luna 6 / max for bounded routine work and Sol 6.1 for substantive work while preserving the same observable acceptance checks. This is a measured target, not a promise that smaller models equal Sol on every frontier problem.

## Policy status — 2026-10-03

The user removed the former USD 100 emergency policy, its operating/reserve split and its date-expiry stop. There is no automatic global budget gate or budget-renewal prerequisite. Apply this skill only when explicitly requested. Its efficiency, quality and evaluation techniques remain optional; historical budget documentation and financial-router scripts do not govern ordinary chats. Never infer paid-service, purchase or external-write authorization from this retirement.

For an explicitly requested spending-control experiment, provider Billing/Usage remains authoritative and financial evidence must be reconciled. The existing financial `route` command still encodes the retired experiment; do not use it as an ordinary-work gate or bypass its checks to approve spend. A separately requested new financial policy needs its own implementation and verification.


Use two modes:

- `economy-uplift`: compile the prompt, retrieve a compact evidence packet, use deterministic tools for facts/calculation/tests, run one focused execution using the configured default, and add a gap-only verifier only when the risk requires it.
- `sol-surgical`: give Sol one decision, the acceptance rubric, and at most a compact 6K-token evidence packet. Sol must not reread the full chat, repository, or corpus.

Read [quality-amplification.md](references/quality-amplification.md) for the mechanisms and evidence behind these modes.

## Intake

For a small doubt, brief explanation, status question, tiny correction, or one-step command, answer directly and do not run the team.

For other prompts:

1. Establish the current source of truth: workspace, repository, supplied artifact, tracker, or live endpoint.
2. Run `python scripts/compile_task_card.py --prompt "<request>" --source-reference "<source>"` for a non-trivial task. It deterministically compiles the raw prompt into a bounded, model-ready task card without another AI call.
3. Run `python scripts/low_token_router.py classify --prompt "<request>"` when only route classification is needed.
4. Read only the matching section of [project-routing.md](references/project-routing.md). Do not load every project profile.
5. If financial enforcement is requested, run the `route` command after a fresh `reconcile`. Never invent the credits-per-USD conversion or actual usage.
6. Only for an explicitly requested financial or runtime-provenance evaluation experiment, create `--route-manifest-out <file>` for a model lane, dispatch the routed model explicitly, and capture a raw Codex/provider usage receipt. The experimental route stays `pending-record-run` and is not pilot-eligible yet. Deep-review routes still execute sequentially: one primary integrated review and one gap-only critic with distinct executor IDs.
7. Only for that experiment, bind the route and actual runtime with `record-run --route-manifest <file> --run-receipt <file> --provenance-out <new-file>`. A mismatched model, route ID, timestamp, usage field, or artifact hash fails closed for experiment eligibility, not ordinary-work continuation. Only the generated provenance artifact is eligible for pilot comparison.
8. Execute the smallest route that can satisfy the task, verify it, and return one primary result plus a compact evidence envelope. Validate that envelope with `python scripts/validate_result.py <result.json> --task-card <task-card.json>` when the result is consequential or handed off. For an explicitly requested two-role runtime-provenance evaluation, record both runs and require `verify-review-bundle` before claiming the experimental evidence bundle completed; financial receipts are not a prerequisite for an ordinary substantive review.

## Model authority

Read `${USER_HOME}\.codex\policies\MODEL_POLICY.md` when selecting a model. This optional skill's medium/max lanes apply only when explicitly requested; active-chat/user overrides remain controlling. Do not edit runtime configuration or the picker as a side effect. Historical financial/provenance experiments retain their separately documented candidate gates, not global model restrictions.

## Runtime lanes

- `direct`: current agent answers or acts; no team ceremony.
- `delta-sync`: deterministic connector or script work with `model: none`. A no-change claim requires successful complete coverage. Changed evidence reroutes to `verified`.
- `routine`: current agent or one `low-token-context-curator` for locating, extracting, normalizing, or formatting bounded evidence.
- `standard`: one `low-token-domain-executor` for substantial research, ideas, code, architecture, or documents.
- `verified`: add one separate `low-token-quality-gate` for regulated, security, release, patent, controlled-document, or consequential implementation claims.
- `verified/deep-review`: for quantum results, manuscripts, figures, or presentations, use `low-token-quantum-results-reviewer` plus `low-token-paper-presentation-critic`. Read [quantum-deep-review.md](references/quantum-deep-review.md) and [paper-presentation-deep-review.md](references/paper-presentation-deep-review.md). Produce one substantive integrated review; do not save tokens by omitting required analytical sections.
- `frontier` / `sol-surgical`: one `low-token-frontier-judge` only after a recorded failed check, unresolved contradiction, or high-impact ambiguity. Pass no more than a 6K evidence packet and never launch another team from this lane.

Prefer the existing current agent over spawning a redundant router. When delegation is useful, pass a compact task card rather than full conversation history. Use at most two agents concurrently, only for disjoint work. The author of consequential work cannot be its sole approver.

Use the router's model and reasoning fields explicitly with a fresh bounded context, and propagate them to deeper delegates. Routine uses Luna 6 / max; standard and verified use Sol 6.1 / medium; frontier uses Sol 6.1 / max. A justified Sol 6 fallback uses --model-override gpt-6-sol --override-reason; rare Astra/medium additionally requires a frontier route and --failed-sol-check pointing to a JSON failed-check record, plus the measured evidence packet. These flags select a candidate; route still enforces all financial and evidence gates. Frontier remains a bounded decision role, not the only role permitted to use Sol. The TOML role alone does not change the active model. A route is eligible for pilot evaluation only after `record-run` verifies a model-matching receipt and raw receipt hash. If model selection or a receipt is unavailable, keep the same lane/packet/verification contract but label the result `model-not-enforced` and exclude it from promotion evidence.

For regulated-workspace `no-change` or `changed`, pass `--delta-manifest <json>`; caller-supplied attestations are not proof. For `sol-surgical`, pass the evidence artifact with `--evidence-packet <file>` so the router measures and hashes the packet instead of trusting a token estimate.

## Task card

Pass only:

```yaml
outcome: one concrete result
source_of_truth: exact paths, repositories, artifacts, or endpoints
risk: routine | consequential | regulated | critical
inputs: required locators only
acceptance_checks: observable checks
write_scope: exact paths or none
token_allowance: lane allowance
stop_condition: completion evidence
```

When context becomes crowded, checkpoint useful decisions and locators in the owning project and drop stale detail. There is no arbitrary 32K/64K hard stop, forced new chat or claim of an unavailable context-percent hook. Do not replay whole corpora when exact sources and deltas suffice.

Deep review uses an artifact index and sufficient evidence chunks against one persistent claim/evidence ledger. Packet/output caps are optional preregistered experiment parameters, not global limits that can omit necessary evidence or analysis. Cover the rubric once, prioritize defects and avoid duplicate drafts.

## Tool and safety policy

Read [tool-policy.md](references/tool-policy.md) before remote connectors, external web research, documents, devices, or writes. Controlled or secret payloads never go to external web search. Remote writes, destructive actions, releases, device operations, and pushes retain their existing approval boundaries.

Use [budget-and-quality.md](references/budget-and-quality.md) for financial controls, escalation caps, evaluation, and the result envelope. The local router is a preflight and reconciliation guard; it cannot intercept calls that bypass it and is not a provider invoice.

Use [pilot-artifact-schemas.md](references/pilot-artifact-schemas.md) for the runtime receipt, regulated-workspace delta manifest, and evaluator artifact formats.

The full role contracts and task graph are in [team-charter.md](references/team-charter.md). Read only the role needed for the active lane.

## Invocation examples

In a new Codex task, invoke the skill naturally:

- `$low-token-work-team Research the latest evidence for this idea, propose three options, and verify the claims. Use economy-uplift.`
- `$low-token-work-team Handle this regulated-workspace status request from current issue trackers and GitHub evidence. Do not call a model if the verified delta is empty.`
- `$low-token-work-team Implement this regulated-workspace change with the configured default, run the focused checks, and use Sol surgically only for a failed acceptance check that the selected execution lane cannot resolve.`

For deterministic local preflight, run commands from this skill directory:

```powershell
python .\scripts\compile_task_card.py --prompt "<request>" --source-reference "<path-or-URL>"
python .\scripts\low_token_router.py classify --prompt "<request>" --mode economy-uplift
python .\scripts\low_token_router.py classify --prompt "<one-unresolved-decision>" --mode sol-surgical --frontier
```

Use `route`, not `classify`, when financial enforcement is required; model lanes require `--estimated-credits`, a fresh locally attested provider evidence artifact, and `--route-manifest-out`. After execution, use `record-run` with the route manifest and hashed runtime receipt. A deep review additionally requires one recorded run for each manifest reviewer role and a successful `verify-review-bundle`. Inspect each command's `--help` for the full guarded interface.
