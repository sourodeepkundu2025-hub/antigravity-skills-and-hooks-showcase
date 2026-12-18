# Patent Platform Orchestration

## Control Model

Use one project directory, one frozen pipeline contract, one run state, and one authoritative release. Agents communicate through declared artifacts and stable IDs; they do not pass untracked prose between one another.

The project state is `state/run_state.json`. The orchestrator is the only role allowed to change task status or release files.

## Fixed Workflow

If a passed research-innovation handoff is available, register it during intake. Treat its `IDEA-*`, `HYP-*`, `EXP-*`, and `RES-*` records as bounded research inputs, not as patent conclusions. Patent searching, claim-unit creation, patentability boundaries, template drafting, and release remain mandatory.

1. `intake`: register every input, requested output, jurisdiction, domain, and known evidence limitation.
2. `source-extraction`: extract text, tables, equations, figures, datasets, code, and factual assertions without drafting.
3. `template-lock`: select and fingerprint the institutional template/profile. For Generic IDF, use `template_profiles/generic_idf.json`.
4. `mental-map`: map source content to every required disclosure section and record missing content.
5. `invention-architecture`: define the technical problem, components, interfaces, data/control flow, inventive combination, variants, and candidate claim units.
6. `literature-research` and `patent-search`: run in parallel after the invention architecture is stable. Verify every source URL.
7. `validation-design`: define which claims require results, the data source, baselines, metrics, ablations, robustness tests, and limitations before running code.
8. `simulation-execution`: run reproducible code and produce a notebook, data tables, execution record, and result registry. Never backfill numbers to fit a narrative.
9. `figure-plan`: assign each figure one purpose, claim IDs, source data, caption, and distinction from related figures.
10. `figure-production`: generate and visually inspect architecture, mechanism, evidence, and audit figures. Related figures must be different technical views, not duplicate decoration.
11. `draft-disclosure`: draft from the frozen mental map and evidence ledgers. Do not import rough-work metadata.
12. `submission-readiness-audit`: run the IDF Submission Readiness Guardian to remove weak or rough prose, enforce the official prior-art table schema, integrate figures/captions into the IDF body, and scan the DOCX for visible metadata leakage before evidence audit.
13. `evidence-audit`: trace every material claim and quantitative statement to verified sources or executed results.
14. `document-qa`: verify schema, tables, figure embedding, typography, pagination, readability, filenames, and render snapshots.
15. `release-review`: confirm all blockers are closed and the release contains one authoritative DOCX.
16. `release`: copy the approved disclosure to `release/official/` and support evidence to `release/support/`.

## Parallelism

The orchestrator may run these independent branches together:

- literature research and patent search;
- validation implementation and non-result architecture figure drafting after validation design;
- evidence audit and document layout preflight after a complete draft exists.

Do not parallelize tasks that share ownership of the same artifact. Do not let drafting begin before template lock, invention architecture, and the two research branches pass.

## Handoff Contract

Each task packet must state:

- task ID and owning role;
- immutable input paths and dependency hashes;
- required output paths;
- IDs the output must preserve (`SRC-*`, `PAT-*`, `CLM-*`, `RES-*`, `FIG-*`);
- acceptance gate;
- unresolved questions and failure conditions.

An agent may write only inside its declared work area. It must return `passed`, `failed`, or `needs-input`; it may not silently weaken requirements.

## Evidence Model

- `source_inventory.json`: user-supplied files and extraction status.
- `literature_matrix.json`: verified scientific/technical sources.
- `prior_art_matrix.json`: verified patent/publication records and specific gaps.
- `claim_ledger.json`: each material claim, evidence class, supporting IDs, wording limit, and status.
- `result_registry.json`: each result table/CSV, method, run seed, metrics, and linked claim IDs.
- `figure_registry.json`: each figure, purpose, linked claims, data provenance, distinct-view rationale, and visual QA status.

Use stable IDs from the start. If an upstream artifact changes after a task passed, reopen that task; the pipeline invalidates downstream work.

## Release Rules

- Intermediate DOCX files remain under `drafts/`.
- `release/official/` contains exactly one `.docx`.
- `release/support/` contains only evidence used by the official document or required for reproducibility.
- Never include local paths, agent names, notebook filenames, CSV filenames, build notes, image-generation labels, or rough-work commentary in the official disclosure.
- A render failure blocks release. Local CLI waivers are disabled because approver identity cannot be authenticated.
- The main orchestrator owns the final reconciliation. Specialist agents cannot self-approve release.
