---
name: research-innovation-lab-orchestrator
description: "Turn papers, drafts, or code into verified gap ledgers, pre-code contracts, and Foundry-ready research plans. Trigger: research gap, novelty ledger."
---

# Research Innovation Lab Orchestrator

Run a pre-patent, pre-publication research laboratory as a gated evidence project. This skill discovers, contracts, and validates candidate research directions; it does not perform patent-family searching, claim drafting, patentability analysis, IDF-B drafting, or legal clearance.

## Start Or Resume

1. Read `references/ORCHESTRATOR.md`, `references/pipeline_contract.json`, and `references/team_charter.md`.
2. Read `references/evidence_protocol.md` before searching.
3. Read `references/gap_and_idea_protocol.md` before proposing ideas.
4. Read `references/computational_validation.md` when data, code, simulation, or empirical claims are involved.
5. Read `references/untrusted_input_protocol.md` before opening supplied notebooks, archives, code, or documents with embedded content.
6. Read `references/runtime_artifact_contracts.md` before writing task outputs.
7. Read `references/domain_routing.md` and add only the specialists triggered by the topic.
8. Initialize and orchestrate natively in Antigravity using `personal-core` (`universal-task-director` + `routing.toml`) and hand off publication/coding waves to `q1-research-foundry` (`q1-research-swarm-orchestrator` + `q1-research-coding-harness`). Resume from `state/run_state.json` and `docs/PROGRESS.md`.

## Operating Rules & V2.0 Hard Gates

- **Freeze Inputs & Protocol:** Lock input hashes, review protocol, eligibility criteria, and search strategy before synthesis. Treat search snippets, AI summaries, citation graphs, and rankings as discovery aids, never evidence.
- **Historical Rejection & Contamination Banlist (`R-*`, `BAN-*`):** When building on prior attempts or rejected drafts, audit historical versions up front into a root-cause ledger (`R-01..R-N`) and explicit contamination banlist (`BAN-01..BAN-N`) so debunked numbers, unit errors, or quarantined batches are never recycled.
- **Evidence-Class Non-Pooling (`01_CONTRACTS.md`):** Preserve facts, observations, inferences, hypotheses, and proposals separately. NEVER pool distinct evidence classes (discrete-event network, exact statevector/Choi, noisy simulator, physical hardware, analytical envelope) into a single unstratified claim.
- **Pre-Code Contract Verification (Wave 1 -> Wave 2 Gate):** Before spawning implementation workers, have an independent verifier test every proposed contract (`02_V2_CONTRACTS.md`) live against the frozen baseline codebase (slot capacities, hop-distance distributions, denominator conservation, runtime budgets). Catching contract defects before coding saves wasted experiment waves.
- **Mechanism Over Gap:** A research gap is not an invention. Promote an `IDEA-*` only when it specifies a concrete mechanism, measurable technical effect, matched baselines, ablations, counter-evidence, and explicit kill criteria. Record contradictory and negative findings (`NEG-*`) honestly.
- **Preregistration & Traceability:** Preregister baselines, metrics, seeds, ablations, statistics, and failure criteria before execution; trace every quantitative result and figure to machine-readable raw outputs and an execution record.
- **Claim Restraint:** Never use `novel`, `patentable`, `first`, `no prior art`, or `freedom to operate` as lab conclusions. Always run independent verification before handoff.

## Stable Internal IDs & Zero-Tracker Manuscript Handoff

Use internal IDs `RSC-*` (supplied sources), `LIT-*` (verified literature), `RQ-*` (research questions), `GAP-*` (gaps), `IDEA-*` (concepts), `HYP-*` (hypotheses), `EXP-*` (preregistered experiments), `RUN-*` (executions), `RES-*` (results), `NEG-*` (negative findings), `BAN-*` (banlist entries), and `FIG-*` (figures).

**ZERO-TRACKER MANUSCRIPT HANDOFF LAW:** All internal lab/campaign IDs (`RSC-*`, `GAP-*`, `HYP-*`, `EXP-*`, `NEG-*`, `BAN-*`, `KILL-*`, `H0..H9`, `EC-*`) stay strictly inside `work/`, `plan/`, and `qa/`. When handing off to `q1-research-foundry` (`q1-research-swarm-orchestrator`, `sota-corpus-writing-studio`, `programmatic-vector-figures`), translate every surviving finding into clean first-principles archival prose and **never leak internal IDs into manuscripts, `.bib`, `README.md`, or vector figure PDFs/filenames**.

## Patent & Publication Handoffs

- **Publication Handoff:** Hand verified contracts, frozen baselines, and raw result packets to `q1-research-foundry` (`q1-research-coding-harness` -> `sota-corpus-writing-studio` -> `cold-adversarial-referee-gate`).
- **Patent Handoff:** Write `work/research_innovation_manifest.json` using `references/patent_handoff_schema.json`. For combined requests, route through `personal-core` `routing.toml` to run this lab BEFORE `patent-team-orchestrator` (which independently verifies the package and creates its own `SRC-*`, `PAT-*`, and `CLM-*` records).

## Release Gate

Pass handoff only when: searches/citations are URL- and DOI-verified; contradictions, banlist exclusions, and uncertainty are explicit; Pre-Code Contract Verification passed; each `IDEA-*` links to a `GAP-*`, mechanism, experiment, counter-evidence, and kill criteria; evidence classes are unpooled and independently verified; and zero patent claims or IDF-B text were generated inside the lab.
