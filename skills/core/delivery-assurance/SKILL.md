---
name: delivery-assurance
description: 'Run independent pre-release readiness verification against outcomes and evidence. Trigger: launch readiness, release check, go/no-go.'
---

# Delivery Assurance

Review the actual result against the user's goal. Consequential authors cannot be their sole approvers.

## Procedure

1. Select relevant gates from `references/release-gates.md`; do not apply every domain's gates to every task.
2. Inspect source/artifact lineage and actual deliverable, not just author summaries.
3. Independently inspect or re-run sufficient tests, renders, calculations, relevant live calls or user flows. Avoid duplicating adequate independent evidence without reason.
4. Identify correctness, security, usability and completeness gaps proportionate to risk.
5. Report passed checks, evidence, limitations and blockers. No release approval with unresolved high/critical issues.

## Claim boundaries

Evidence must support material claims. Passing tests does not alone prove UX, Word rendering, live connector health or production readiness. Disclose stale, unavailable or partial validation. Keep direct answers and bounded low-risk edits lightweight; their focused checks do not require a separate assurance team or report.
