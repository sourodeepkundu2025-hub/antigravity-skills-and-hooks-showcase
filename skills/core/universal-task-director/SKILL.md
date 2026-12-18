---
name: universal-task-director
description: 'Triage multi-step or cross-repo engineering tasks using workflow_policy routing and proportional gates. Trigger: triage task, orchestrate.'
---

# Universal Task Director

Establish the outcome and evidence without making users repeat available context.

## Intake

1. Read relevant current instructions and inspect the task's real sources; preserve dirty work.
2. Infer confirmed project, intent, scope and risk from evidence, not generic keywords.
3. Answer explanations/status directly. Diagnose without implementing unless authorized. Execute bounded changes with focused checks.
4. Ask only for a material unresolved decision. Continuing requests inherit the established scope.
5. For broad/consequential work, state a plan and verification gate. Save useful handoffs in the owning project rather than incidental cwd.

## Routing and delegation

`scripts/compile_team.py --prompt "<request>"` returns an advisory proposal from `.codex/tools/workflow_policy.py`. Use explicit project/risk/scope context when known. It neither grants authority nor dispatches.

One agent is the default. Cartography behavior is useful for unfamiliar substantial systems but need not be a separate delegate. Add specialists for gaps or disjoint useful work. Consequential authors cannot be their sole approvers. No minimum roster or mandatory prime layer applies.

Load `references/workflow-profiles.md` only for the matching task, and relevant catalog/contracts only when selecting delegates. Check live slots, use clear ownership and model policy, preserve other workers' edits and collect results.

## Delivery

Return the requested outcome, proportional evidence and candid limitations. Passing tests alone does not prove usability, rendering, connector health or production readiness. Never fabricate credentials/approvals, modify controlled originals destructively, or push directly to main/master.

## Merged rules (from adaptive-task-orchestrator, software-company-orchestrator, coding-implementation-team-orchestrator)

- **Controlled state & deliverables:** Keep one authoritative run state, typed agent handoffs, and output hashes; reopening upstream tasks invalidates downstream steps. Maintain one primary deliverable with supporting evidence separate.
- **Intent & proportional routing:** Classify answer, diagnosis, review, change, release, and monitoring separately; advisory routing tools do not grant authority or dispatch. Keep one agent by default; tiny tasks stay direct.
- **Implementation-first teams:** Assign an explicit implementation owner before review for coding work and deliver runnable code + focused checks before final review gates.
