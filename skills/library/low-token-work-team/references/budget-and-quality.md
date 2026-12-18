# Budget and quality controls

## Retired budget experiment — 2026-10-03

The user removed the automatic emergency envelope, fixed monetary allocation and expiry stop. This reference does not impose a budget or renewal gate on ordinary work. The financial-router implementation and evaluation mechanics below are retained experiment documentation, not active global policy. Do not invoke the financial route unless a new spending-control task is explicitly requested and its current policy is implemented/verified. The optional skill's bounded delegation and quality checks are separate from spending authorization.

The router stores a fresh reconciliation bound to a hashed local Billing/Usage export or captured evidence artifact and uses the higher of local recorded usage or reconciled usage. This proves artifact continuity, not provider authenticity; the values remain locally attested until checked against the provider UI/export. Every model task uses a prepared route manifest and a `record-run` receipt bound to the route ID, expected/actual model, raw runtime receipt artifact, hashes, usage, and timestamp. Calls that bypass this flow remain outside enforcement.

Reserve use requires a separate `low-token-reserve-approval/v1` JSON artifact naming this budget window, the typed reason, `user_approved: true`, and an in-window approval timestamp. A CLI reason alone cannot unlock reserve.

## Lane allowances

| Lane | Default | Variable credit allowance | Tool calls |
|---|---|---:|---:|
| delta-sync | no model | 0 | 4 |
| routine | current agent or low-cost curator | 10 | 2 |
| standard | domain executor | 35 | 4 |
| verified | executor plus separate gate | 70 | 6 |
| frontier | one bounded frontier judge | 120 | 4 |

`frontier` is the `sol-surgical` mode: one unresolved question, one Sol call, and at most 6K evidence-context tokens. All other lanes use `economy-uplift`.

Stop or checkpoint at 80% of the lane allowance. Do not auto-escalate more than one tier or repeat the same failed tool path more than twice.

## Quality floor

- regulated-workspace/regulated: live-source accuracy, traceability coverage, approval boundaries, no unsupported release claim.
- Research/patent: resolved citations, fact/inference separation, negative evidence retained, novelty restraint.
- Code: focused tests, diff inspection, regression evidence, no unauthorized deployment.
- Documents: structural and render QA, metadata/privacy review, source-to-output lineage.
- Product/ideas: technical specificity, feasibility, differentiation, and evidence-aware claims.
- Quantum: backend type, resources, split/leakage, matched baselines, seeds, uncertainty, noise, reproducibility, and bounded advantage claims.
- Papers/presentations: complete reviewer coverage, figure/table readability, paper-slide numeric consistency, venue readiness, and explicit major/minor defects.

Low-token does not mean a thin final artifact. For a deep review, spend once on a 4K-4.5K-token integrated report rather than spending repeatedly on summaries, parallel drafts, and full-history rereads.

Pilot a lean route on a pre-registered representative task set before replacing the current route. Baseline, candidate, and plan must contain identical task IDs; every project/risk class needs at least three tasks. Each accepted candidate needs a hashed executor receipt and a separate hashed evaluator JSON bound to that task and executor receipt. Promote only if median credit reduction is at least 70%, no critical gate regresses, pass rate is within two percentage points of baseline, and rework does not erase savings.

## Result envelope

Return only:

- outcome;
- sources or changed paths;
- checks performed;
- gaps or uncertainty;
- next escalation, if any;
- lane used.
