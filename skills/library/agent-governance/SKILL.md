---
name: agent-governance
description: 'Enforce trust boundaries, approval gates, and least-privilege policies before external writes. Trigger: agent governance, remote write gate.'
---

# Agent Governance

Apply structured guardrails before any consequential agent action. Governance is not a
bureaucratic step — it is the difference between fast confident delivery and an irreversible mistake.

## When to Apply

Apply this skill before:
- A new agent or skill is added to the active registry
- An agent is granted write access to a new MCP server or tool
- Any action with external impact: git push, ADO ticket update, PR merge, SharePoint write, deploy
- An agent chain is about to run autonomously for > 3 steps without a human checkpoint

## The Four Governance Checks

### 1. Scope Boundary Check

For each planned action, verify:
- Is this action within the declared write scope of the assigned agent?
- Does it touch any files or systems outside the current task boundary?
- Does it affect any shared state (ADO, GitHub, SharePoint) that another person might be acting on simultaneously?

If any answer is "yes or maybe" → pause and confirm with the user.

### 2. Trust Level Check

Classify the action:
- **Level 1 — Read-only:** always safe, no checkpoint needed
- **Level 2 — Local write:** safe within session, checkpoint at task boundaries
- **Level 3 — MCP write (internal):** requires scope confirmation before executing
- **Level 4 — External publish:** ADO ticket state change, GitHub PR, SharePoint write → requires explicit user approval
- **Level 5 — Irreversible:** force-push, delete, release to production → requires explicit written approval with reason

### 3. Evidence Check

Before claiming completion:
- Is there a concrete artifact or MCP response that proves the action succeeded?
- Is the proof from the real system, not simulated?
- Is the proof timestamped and traceable?

### 4. Blast Radius Check

If this action fails or produces wrong output:
- Can it be undone?
- Who else is affected?
- What is the recovery path?

For high blast radius: state recovery plan before executing.

## Governance Record Format

For Level 3+ actions, record:

```markdown
## Governance Record — <action>
- Agent: <name>
- Action: <description>
- Trust level: 3 / 4 / 5
- Scope boundary: within scope / requires confirmation
- Evidence of completion: <MCP tool call + response reference>
- Blast radius: <low/medium/high, recovery path>
- Approved by: <user confirmation or autonomous under Level ≤ 2>
```

## Rules

- Never grant a sub-agent write access beyond its declared MCP tool grants in `agent_contracts.md`.
- Never merge a PR without `github-pr-agent` review.
- Never close an ADO ticket — only Resolved. Closed requires human action.
- Never push to `main` or `master` directly.
- If an agent chain runs more than 3 steps autonomously, add a human checkpoint.
- Secrets, credentials, and API keys are never passed in agent prompts.
