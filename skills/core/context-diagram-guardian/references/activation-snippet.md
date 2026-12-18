# Optional Activation Snippet

Use this only after the user/main thread explicitly approves wiring the skill into global or project behavior.

```markdown
## Context Diagram Guardian

When creating or materially updating Markdown artifacts that will guide future agents, invoke `context-diagram-guardian` to generate or audit sidecar context diagrams and source ledgers. Apply it especially to repo cartography, knowledge bases, PRDs, implementation plans, ticket-to-code maps, code-doc-ticket linkage maps, release evidence, and war-room planning documents.

Do not use it as ceremony for tiny answers. Use it when the diagram materially improves correctness, handoff quality, or agent reuse.

Default behavior:
- create sidecar files instead of mutating the target document unless the user asked to update the target;
- every diagram must have a source/evidence ledger;
- unverified relationships must be marked as gap/blocked/not-extracted, not drawn as proven facts;
- downstream agents must use the ledger as authoritative over the visual.
```
