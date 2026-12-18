# Global Patent Platform Memory

## Fixed Lessons

- Use canonical template profiles, not a previous topic's polished DOCX.
- Keep one authoritative release DOCX. Drafts and builders remain internal.
- Separate source extraction, invention architecture, research, validation, figures, drafting, evidence audit, visual QA, and release.
- Link sources, claims, results, and figures with stable IDs.
- Hash completed outputs; reopen upstream tasks when any approved artifact changes.
- Require distinct technical purposes for related figures. Exact duplicates are blockers.
- Every quantitative figure must map to machine-readable data and an execution record.
- Structural DOCX checks do not replace full-page render inspection.
- Never leak local paths, agent notes, notebooks, CSV names, or image-generation metadata into the official disclosure.

## Evidence Language

Use evidence-class-specific wording:

- `measured`: obtained from a recorded physical or software experiment;
- `published`: reported by a cited external source;
- `simulated`: obtained from an executed model or simulator;
- `synthetic`: generated data used for controlled validation;
- `surrogate`: proxy for unavailable hardware or environment;
- `proposal`: technically specified but not yet validated.

Do not blend these classes.

## TRL Policy

Default to TRL 4 for an integrated laboratory or simulation prototype. Use TRL 5 or higher only when relevant-environment evidence is verified. Keep legal patentability, freedom-to-operate, clinical approval, and regulatory conclusions outside automated release claims.

## Memory Update Policy

After a completed topic, add only durable lessons to the appropriate agent `MEMORY.md`: successful queries, verified source families, figure patterns, validation pitfalls, and domain cautions. Keep topic-specific records inside the project evidence ledgers. Do not copy user data or absolute paths into reusable memory.
