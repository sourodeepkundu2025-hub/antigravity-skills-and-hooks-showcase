---
name: ai-team-bootstrap
description: 'Bootstrap role-owned parallel AI sprint tracks (PM, design, FE, BE, QA) with clean handoffs. Trigger: bootstrap sprint team.'
---

# AI Team Bootstrap

Instantiate a small, named specialist team with explicit role contracts and a sprint cadence.

## When to Use

- Starting a new feature or sprint that needs multiple parallel tracks
- Project requires distinct concerns: product design + engineering + QA + DevOps
- You want named personas with stable context across a multi-day effort
- The work has at least 3+ distinct workstreams

## Standard Team Roster

Customize for your project — not every role is needed every time.

| Persona | Role | Focus | When to include |
|---|---|---|---|
| **Remy** | Producer / Sprint Lead | Scope control, handoffs, issue triage | Always |
| **Kira** | Product Designer | UX flows, feature design, user value | When UX matters |
| **Milo** | Visual / Art Director | CSS, animations, design system, polish | When UI is being built |
| **Nova** | Frontend Engineer | React/TypeScript, state, components | When frontend work exists |
| **Sage** | Backend Engineer | API, database, auth, security | When backend work exists |
| **Dash** | DevOps Engineer | CI/CD, pipelines, cloud, deployments | When infra changes needed |
| **Ivy** | QA Engineer | E2E tests, automation, bug filing, sign-off | Always for features |


## Bootstrap Protocol

1. **Name the sprint goal** — one sentence.
2. **Select 3-5 personas** from the roster above (or define custom ones).
3. **Assign each persona one primary file or module** they own this sprint.
4. **Define the handoff protocol** — how does Sage's API output become Nova's component prop?
5. **Set the sprint cadence** — what is "done" for each task? (Minimum: unit tests pass + code reviewed)
6. **Create the sprint ledger** — `sprint_N_ledger.md` with tasks, owners, status.

## Sprint Ledger Template

```markdown
# Sprint N — <goal>

## Team
- Remy (Producer): owns <scope>
- Sage (Backend): owns <module>
- Nova (Frontend): owns <component>
- Ivy (QA): owns <test suite>

## Tasks
| ID | Owner | Task | Status | Blocker |
|----|-------|------|--------|---------|
| T1 | Sage | ... | pending | — |
| T2 | Nova | ... | pending | T1 |

## Handoffs
- Sage → Nova: <API contract / type definition>
- Nova → Ivy: <component + mock data>
```

## Rules

- Remy never writes code — only coordinates and reviews PRs.
- Each persona owns exactly one primary artifact per sprint.
- Handoffs are explicit typed contracts, not verbal agreements.
- Ivy signs off before any task is declared done.
- Context recovery: if a persona loses context, they re-read their owned file first.