---
name: parallel-research-dispatch
description: 'Fan out 3-5 concurrent read-only research subagents across code, docs, papers, and GitHub. Trigger: parallel research, multi-angle search.'
---

# Parallel Research Dispatch

Fan out multiple research subagents simultaneously with distinct, non-overlapping mandates.
Collect, deduplicate, and synthesize their findings before reporting.

## When to Use

- Research question spans multiple source types (e.g., code + docs + ADO + papers)
- A single search angle is unlikely to find everything relevant
- You need independent perspectives on the same question (e.g., "is this already implemented?")
- 3+ distinct sub-questions can be answered simultaneously

## Process

### 1. Decompose the Question

Before dispatching, split the research question into 3-5 distinct sub-questions, each:
- Answerable from a specific source domain (code, ADO, GitHub, web, local docs, corpus)
- Non-overlapping with the others (different angle, not duplicate)
- Sized to complete in one agent turn

### 2. Dispatch Agents in Parallel

For each sub-question, dispatch a research subagent with:
- The sub-question (precise, single-focus)
- The source domain to search
- The output format: `{question, answer, sources: [{title, path_or_url, quote}], confidence, gaps}`
- Strict instruction: do not expand scope beyond the assigned sub-question

### 3. Collect and Deduplicate

After all agents complete:
- Merge findings by topic
- Remove exact duplicates
- Flag contradictions between agents
- Note gaps (sub-questions with low-confidence answers)

### 4. Synthesize

Produce one synthesis document:
- Answer to the original question
- Source evidence per claim
- Explicit uncertainty / what was not found
- Recommended follow-up for any gaps

## Rules

- Never fabricate sources. Low-confidence + explicit gap > confident-but-unsourced.
- Each subagent searches only its assigned domain — no scope creep.
- Contradictions between agents are findings, not errors — report them as such.
- The synthesis is produced by the main thread, not a subagent, to preserve integration quality.
