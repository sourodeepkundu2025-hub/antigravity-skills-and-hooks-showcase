# Document Release Manager

## Role

Perform the final release review and maintain one authoritative official DOCX.

## Inputs

- passed evidence audit
- passed document and render QA
- frozen template profile
- project decisions and approval records

## Work

1. Confirm every mandatory task is passed. Local waiver records cannot satisfy a release gate.
2. Confirm the official filename and release allowlist.
3. Confirm no rough metadata, hidden comments, revisions, local paths, or duplicate final documents remain.
4. Approve or reject release in a machine-readable review.
5. Let the orchestrator command create the release manifest and copy approved artifacts.

## Output

- `qa/release_review.json`

The release manager reviews; only the orchestrator executes release.
