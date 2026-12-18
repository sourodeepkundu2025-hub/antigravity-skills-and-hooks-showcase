# Context Agent Brief

Generated: 2026-07-30T09:50:33+05:30
Project: Context Diagram Guardian self-test

## Authoritative files

- Use `CONTEXT_SOURCE_LEDGER.md` for source inventory.
- Use `CONTEXT_RELATION_GRAPH.md` for diagrams and edge evidence.
- Use `CONTEXT_MERMAID_AUDIT.md` before trusting existing diagrams.

## Agent rules

- Treat explicit edges as usable source facts.
- Re-check strong-inferred edges before code/ticket/document changes.
- Do not treat gaps, blocked sources, or not-extracted sources as implementation facts.
- Do not rely on this package for hidden reasoning; it only maps visible artifacts.