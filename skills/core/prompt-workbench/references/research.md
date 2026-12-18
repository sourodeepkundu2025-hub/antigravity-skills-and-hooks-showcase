# Prompt Workbench: research and design rationale

Reviewed 17 November 2026. Scope: general prompt rewriting, selective clarification, small-model handoffs, artifact-generation prompts, evaluation and model routing. This is a focused primary-source review and local implementation, not an exhaustive systematic review or a new performance study. Provider documentation was read as current guidance; research claims below are bounded to their reported study settings. No proprietary model internals are known or inferred.

## Findings translated into design

| Finding | Evidence and limitation | Implemented choice |
| --- | --- | --- |
| Goals, context, constraints and success conditions matter more than expertise slogans. | [OpenAI prompting guide](https://developers.openai.com/api/docs/guides/prompt-engineering), [Claude overview](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/overview), [Gemini strategies](https://aistudio.google.com/docs/prompting-strategies). Provider guidance is a starting point to test, not a universal optimal template. | Extract the request into a small set of fields; emit only useful sections. |
| Clarification should be selective. | [CLAM](https://arxiv.org/abs/2212.07769) studies detecting ambiguity, asking a clarifying question, then answering. Its reported gains do not establish gains for this tool or all task domains. [CLAMBER](https://aclanthology.org/2024.acl-long.578/) documents weaknesses in ambiguity identification and clarification. | One material question per chat turn; no mandatory interview for clear tasks; rewrite-only uses placeholders. |
| Reasoning-model prompting differs from generic step-by-step prompting. | [OpenAI reasoning guidance](https://developers.openai.com/api/docs/guides/reasoning-best-practices.md) recommends direct prompts and says chain-of-thought prompting may be unnecessary or counterproductive for the models discussed. Its older family examples do not prove every future model behaves identically. | State outcomes and verification; no private reasoning requests; minimal explicit stages for weak-model handoffs. |
| Self-critique is not a correctness oracle. | [Huang et al.](https://arxiv.org/abs/2310.01798) report limitations of intrinsic reasoning self-correction without external feedback in their experiments. This is not a theorem that every self-review is useless. | One fidelity review/repair; external checks or human decisions for consequential uncertainty. |
| Optimization needs actual feedback and comparable results. | [DSPy paper](https://arxiv.org/abs/2310.03714) describes compilation of modular LM programs. [GEPA documentation in the owning repository](https://github.com/stanfordnlp/dspy/blob/main/docs/docs/diving-deeper/gepa-in-depth.md) describes reflective edits guided by metric feedback and validation results. | Separate rewrite transport from semantic evaluation; no automatic quality-gain claims from a longer prompt or higher self-score. |
| A polished rewrite can regress on some inputs. | [OpenAI prompt optimizer](https://developers.openai.com/api/docs/guides/prompt-optimizer.md) requires evaluation/manual review and warns of regressions. The page also marks the dataset-backed Evals optimizer as being retired; it should not become a new hard dependency. | Preserve the original, use held-out cases and compare downstream outputs before claiming improvement. |
| Prompt wording is not an enforced model selector. | [OpenRouter Auto Router](https://openrouter.ai/docs/guides/routing/routers/auto-router) documents explicit allowed/excluded models, cost tiers and actual model metadata. These are provider-specific runtime controls. | Express real task needs and optional quality preference; never promise a tier or modify settings from prompt text. |

## Existing tools considered

| Tool | What its owning source supports | Fit for this request |
| --- | --- | --- |
| [OpenAI prompt optimizer](https://developers.openai.com/api/docs/guides/prompt-optimizer.md) | Prompt improvement informed by examples, annotations and graders; manual review remains needed. Current page warns of retirement of its dataset-backed platform. | Useful evaluation pattern; unsuitable as a required long-lived local backend. |
| [DSPy / GEPA](https://github.com/stanfordnlp/dspy/blob/main/docs/docs/diving-deeper/gepa-in-depth.md) | Program/prompt optimization using validation metrics and reflection feedback, with explicit evaluation budgets. | Candidate for a separately authorized benchmark optimization phase once real task datasets exist. No installation needed for prompt-only chat. |
| [Microsoft PromptWizard](https://github.com/microsoft/PromptWizard) | Iterative generation, critique and refinement of instructions and examples. Repository advertises MIT. | Borrow the idea of concrete feedback, not an unbounded optimization loop. No source copied or installed. |
| [TextGrad](https://github.com/zou-group/textgrad) | Optimizes text variables through LLM-generated textual feedback. Repository advertises MIT. | Useful for future experimental optimization; more machinery/inference than a lightweight workshop needs. No source copied or installed. |
| [Promptfoo](https://www.promptfoo.dev/docs/intro/) | Evaluations and comparisons across prompts, inputs and model outputs. | Potential later evaluator; this implementation ships a standard-library transport test suite and a semantic case plan instead. |
| Existing local weak-prompt-griller / Wayfinder references | Material clarification; destination, decisions and unresolved scope. Local files were inspected, not assumed current from memory. | Reuse these decision principles while adding an explicit rewrite-only output contract and compact state transport. Existing skills remain intact. |

The new workbench is an original local composition of general ideas. No external installer, dependency bundle, hook, prompt library or upstream source file was executed/imported. A license label on a project homepage is not a completed reuse audit; future direct reuse needs exact revision and license review.

## Corrections to the supplied draft

1. The draft says both “one prompt only” and “prompt plus changes and assumptions.” The implemented default is raw prompt only. Assumptions live inside the prompt when material. Explanation is opt-in.
2. “Grill anything” conflicts with a mandatory prompt-only response if information is missing. Two modes resolve this: chat may ask; rewrite never does. Finalize produces a prompt with honest unknowns.
3. A request to “think hard” is not evidence that a router selected a stronger model. The supplied claims about universal up-tier triggers, forced down-tier behavior for short prompts, and all Auto products being cost-optimized are not established by the reviewed sources. They are excluded.
4. No universal highest model exists across task quality, modality, context, latency and access constraints. For exact selection, use a verified supported model setting in the relevant product; for restricted Auto selection, inspect its documented controls. This tool does neither automatically.
5. As currently documented, OpenRouter's `allowed_models` is a hard candidate restriction; `cost_tier` is a routing policy rather than the selected model's reasoning effort. `high` favors capability when expected benefit warrants cost; it does not guarantee the strongest candidate. Inspect returned model/metadata to establish what ran. These facts do not transfer automatically to ChatGPT, Codex, Cursor or Copilot.
6. Adding “production-critical,” proof requirements, multiple agents or edge-case work without factual need changes the task. The workbench surfaces real complexity and preserves permission boundaries.
7. A smaller rewriter may omit constraints or choose poor questions. Structured fields and literal checks reduce some transport failures, but only evaluation can establish semantic reliability. Neither role labels nor knowledge of public prompting practices gives access to private model internals.

## Bounded architecture

Human/active chat → intent and mode → optional question/answer → draft → one fidelity check → raw final prompt.

For long handoffs, the Python tool stores original/context/decisions and emits a compact worker packet. The worker returns a small JSON envelope. The tool validates structure and state before rendering the prompt. It never executes the underlying task. The critic role is optional; sources and questions are chosen for their value, not to fill a roster.

The 16000-character packet default and three-question CLI default are local design defaults, not research-derived optima or token counts. They are explicit and configurable. Oversized content fails rather than being silently truncated. The role and case specification is in [team-and-evaluation.md](team-and-evaluation.md); command examples and limitations are in [tool-usage.md](tool-usage.md).

## Open evidence

No controlled weak-model inference benchmark, router steering experiment, latency/throughput measurement, or billed-cost comparison was run. The unit tests establish the local session tool's checked behavior only. Immediate Codex UI discovery, live custom-agent registration and autonomous API-driven chat are separate capabilities and are not claimed. The active Codex chat is the inference interface for this delivery.
