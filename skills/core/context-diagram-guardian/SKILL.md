---
name: context-diagram-guardian
description: 'Generate or audit source-grounded Mermaid/architecture diagrams when visually clearer. Trigger: architecture diagram, flow diagram.'
---

# Context Diagram Guardian

Use this skill only when a requested/useful diagram or context map improves understanding. A compact diagram and nearby evidence ledger usually suffice; the five-output script is optional for larger repeatable mapping tasks.

This skill does not read hidden chain-of-thought. It maps visible sources only: user prompt, inspected files, generated Markdown, repo paths, links, tool outputs saved into artifacts, code references, ticket IDs, document IDs, and explicit claims in the source material.

## Core rule

Never draw an edge that is not grounded in visible evidence. If the source does not prove a relationship, either omit the edge or mark it as tentative/gap in a ledger outside the diagram.

## Use pattern

1. Identify the Markdown artifact(s) being created or updated.
2. Read `references/diagram-contract.md` before creating or auditing diagrams.
3. Run `scripts/context_diagram_guardian.py` against the artifact set when the task needs repeatable output.
4. Review the generated outputs before presenting them as trusted.
5. If adding diagrams into a target Markdown file, include an evidence ledger nearby or link to the generated ledger.

## Script

Run:

```powershell
python ${USER_HOME}\.codex\skills\context-diagram-guardian\scripts\context_diagram_guardian.py `
  --inputs <file1.md> <file2.md> `
  --out-dir <output-folder> `
  --project "<project-name>"
```

Outputs:

- `CONTEXT_DIAGRAM_INDEX.md` — top-level navigation and summary.
- `CONTEXT_SOURCE_LEDGER.md` — files, headings, links, local paths, IDs, and source anchors.
- `CONTEXT_RELATION_GRAPH.md` — Mermaid graph plus normalized edge table.
- `CONTEXT_MERMAID_AUDIT.md` — audit findings for existing Mermaid blocks and generated diagram constraints.
- `CONTEXT_AGENT_BRIEF.md` — compact briefing for future agents.

Use `--update-target <target.md>` only when the user explicitly wants the target file changed. In normal runs, write separate sidecar files instead of mutating the source artifact.

## Diagram standards

Use these diagram types:

- `flowchart TD` for source-to-output pipelines, ticket-to-code flow, process flow, and system context.
- `flowchart LR` for bidirectional link maps and dependency chains.
- `sequenceDiagram` for runtime interactions, agent handoffs, API/device flows.
- `classDiagram` only when classes/interfaces/method relationships are explicitly found in code.
- `stateDiagram-v2` for ticket, device, release, or workflow state transitions.
- `mindmap` only for discovery/indexing; do not use it as proof of dependencies.

## Evidence ledger standards

Every diagram must have an evidence ledger with:

- source file or URL;
- exact heading, line range, code symbol, ticket ID, doc ID, or source phrase when available;
- relationship type;
- confidence: `explicit`, `strong-inferred`, `weak-inferred`, `gap`, `blocked`, or `not-extracted`;
- reason for confidence.

## Correctness gate

Before final delivery, check:

- all nodes in the diagram correspond to visible source entities;
- all edges are present in the evidence ledger;
- unverified relationships are not drawn as normal edges;
- generated Mermaid syntax is fenced correctly;
- diagrams are small enough to read;
- diagrams do not expose secrets, tokens, patient data, private hidden reasoning, or unreviewed raw internal content;
- downstream agents are told which file is authoritative.

## When updating a broader war-room system

Do not silently force this skill into every global prompt. Instead:

1. Create or update the sidecar diagram artifacts.
2. Add an activation proposal from `references/activation-snippet.md`.
3. Let the main thread or user decide whether to wire the snippet into global/project `AGENTS.md`.

## Failure behavior

If the script or source material cannot prove a diagram:

- return a gap ledger;
- avoid claiming 100% correctness;
- recommend the exact missing source needed to verify the edge;
- keep the generated artifacts marked as draft until source evidence is added.