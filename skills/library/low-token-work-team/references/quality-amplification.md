# Quality amplification

The team does not make a smaller model intrinsically identical to a larger one. It increases the probability of matching the larger model's accepted outcome by moving work out of free-form generation and into evidence, tools, constraints, and selective verification.

## Economy-uplift pipeline

1. **Compile the task:** convert the raw prompt into one outcome, exact source references, constraints, acceptance checks, and a stop condition.
2. **Retrieve, do not replay:** give the executor only the evidence needed for the named checks. Preserve full raw evidence on disk.
3. **Use tools for brittle facts:** use code, tests, calculators, repository search, live connectors, schemas, and render inspection instead of asking a smaller model to remember or guess.
4. **Generate once:** one Sol 6.1 / medium execution should produce the primary result. Do not create several independent drafts by default.
5. **Verify the gap:** deterministic checks first; a separate Sol 6.1 / medium verifier inspects only failed/high-risk checks, not the whole task history.
6. **Repair proportionately:** return a bounded defect list; stop or escalate when evidence shows no useful progress. A single failed attempt is not a compulsory model-escalation or restart gate.

This applies test-time compute selectively. It avoids naive best-of-N sampling, repetitive self-critique, and multi-agent debate, which can spend more than one strong call.

## Sol-surgical pipeline

Use the model authority in `.codex/policies/MODEL_POLICY.md`. A scoped frontier decision may justify higher effort directly; do not manufacture a failed lower-effort run. Historical financial candidate gates remain experiment-specific.

The packet contains:

- one decision question;
- acceptance rubric;
- competing evidence with locators;
- failed check or contradiction;
- explicit exclusions;
- at most 6K context tokens;
- requested output capped to a decision, uncertainty, and next verification.

Sol must not repeat evidence collection, broad repository mapping, prose generation, or deterministic verification already completed by cheaper lanes.

## Evidence basis

- FrugalGPT and RouteLLM support cascades that route easy work to cheaper models and difficult work to stronger models.
- LLMLingua supports selective prompt compression, but benchmark compression ratios are not assumed for this portfolio.
- Tool-integrated verification research shows that external tools can reduce small-model weaknesses on memorization-heavy verification.
- Test-time-compute research supports adaptive compute allocation, not unlimited retries on every prompt.
- Current OpenAI guidance supports explicit prompt caching, persisted reasoning, current-turn reasoning context, and evaluation when changing instructions or effort.

## Proof rule

Call a lower-cost routed result “baseline-equivalent for this task class” only after representative evaluations show:

- every critical acceptance check passes;
- pass rate is within two percentage points of the Sol baseline;
- source/test/render coverage is not lower;
- rework cost does not erase savings;
- median total credits are at least 70% lower;
- each candidate run has route, runtime, and independent-evaluator artifacts linked by IDs and hashes.

Until then, label it `candidate uplift`, not `equivalent`.

Use `python scripts/compare_routes.py <sol-baseline.json> <lean-candidate.json> <preregistered-plan.json>` to evaluate the promotion rule from recorded task outcomes, independent acceptance evidence, and credits. Missing candidate tasks are failures of the comparison input, not rows to silently discard.

## Research-backed improvement roadmap

1. **Now — deterministic advisory routing:** use current intent, confirmed project, scope and risk with regression tests. Generic keywords do not establish a project or grant authority; the classifier is not a semantic oracle.
2. **After 50-100 labeled tasks — calibrated routing:** learn from which Luna 6/max and Sol 6.1/medium outputs actually passed the user's checks, following the preference-routing direction studied by RouteLLM. Do not train from thumbs-up alone; include defects and rework.
3. **Selective context compression:** benchmark extractive/project-checkpoint compression first. Consider LLMLingua-style compression only if citations, identifiers, code, and controlled-document fields remain intact.
4. **Tool-verifier expansion:** replace model memory with calculators, tests, schemas, repository queries, link resolution, render QA, and live tracker coverage wherever the property is deterministic.
5. **Failure-specific Sol packets:** maintain a library of short packet schemas for architecture contradictions, patent novelty questions, security boundary decisions, and regulated release blockers.
6. **Stable-prefix caching:** keep common instructions and schemas stable; move task-specific data to the end and use current-turn reasoning context when older reasoning is irrelevant.
7. **Shadow evaluation, not permanent duplication:** compare a small representative sample against Sol, then stop paying for the baseline once a task class passes promotion gates.

## Primary sources

- OpenAI model/context guidance: https://developers.openai.com/api/docs/guides/latest-model
- RouteLLM, ICLR 2025: https://proceedings.iclr.cc/paper_files/paper/2025/hash/5503a7c69d48a2f86fc00b3dc09de686-Abstract-Conference.html
- FrugalGPT: https://arxiv.org/abs/2305.05176
- LLMLingua, EMNLP 2023: https://aclanthology.org/2023.emnlp-main.825/
- Tool-integrated verification for small models: https://arxiv.org/abs/2504.04718
- Compute-optimal test-time scaling: https://arxiv.org/abs/2408.03314
- Matched-budget collaboration study: https://www.nature.com/articles/s42256-026-01268-y
