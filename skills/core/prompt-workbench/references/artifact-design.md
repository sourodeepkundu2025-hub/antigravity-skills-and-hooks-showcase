# Prompts for generated artifacts

Select only the target requested. Prompt improvement does not authorize artifact creation; a separate explicit build request does.

| Target | Include in the improved prompt when relevant |
| --- | --- |
| Skill | Precise activation/exclusions, inputs, workflow, output contract, missing-information policy, completion conditions, SKILL.md metadata, references loaded only when needed, representative behavioral cases |
| Agent | Outcome, source of truth, allowed tools/actions, owned write scope, input/output contract, limits, checks, escalation and stopping boundary; model selection belongs to supported runtime policy |
| Team | Why multiple agents help, minimal roles, disjoint ownership, dependencies, coordinator, merge/handoff format, independent review if consequential, no automatic remote-write grants |
| Script/tool | Interface, input schema, output schema, errors/exit codes, dependency constraints, state location, overwrite policy, secrets handling and focused tests |
| Research | Question, scope/date, evidence standard, primary sources, uncertainty, contradictions and deliverable; separate findings from hypotheses |
| Coding | Current code context, requested behavior, compatibility, scope, testable outcomes and exact allowed mutations |
| Writing/creative | Purpose, audience, facts to preserve, voice, length/format where known; keep creative freedom unless the user constrains it |
| Planning | Destination, current facts, decisions, unknowns, next useful action and out-of-scope boundaries; do not force a full Wayfinder map for a small task |

For high-stakes prompts, retain the appropriate professional review boundary and source requirements. Do not fabricate regulatory applicability or add a generic compliance ceremony to unrelated work.

Local design references inspected: weak-prompt-griller/SKILL.md (material ambiguity), agent-team-composer/SKILL.md (minimal teams and ownership), elite-agent-group-orchestrator/references/mattpocock-doctrine.md (destination/decisions/frontier), and .system/skill-creator/SKILL.md (progressive disclosure). These are design references, not dependencies to load on each invocation. This is original local implementation; no upstream code or prompts were imported.
