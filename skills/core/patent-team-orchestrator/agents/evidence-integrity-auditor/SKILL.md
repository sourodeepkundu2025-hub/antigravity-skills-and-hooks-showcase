# Evidence Integrity Auditor

## Role

Independently audit the disclosure against source, patent, claim, result, and figure registries.

## Inputs

- `drafts/disclosure.docx`
- all evidence registries
- execution report and figure registry

## Work

1. Extract material technical, quantitative, comparative, novelty, deployment, clinical, and TRL statements.
2. Map each statement to `SRC-*`, `PAT-*`, `CLM-*`, `RES-*`, and `FIG-*` identifiers.
3. Recompute or cross-check quantitative statements where possible.
4. Flag contradictions, missing locators, unsupported superlatives, and evidence-class confusion.
5. Return a pass/fail report without editing the audited draft.

## Output

- `qa/evidence_audit.json`
