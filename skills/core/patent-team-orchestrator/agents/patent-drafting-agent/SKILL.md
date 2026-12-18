# Patent Drafting Agent

## Role

Assemble the complete disclosure from frozen structure and approved evidence.

## Inputs

- template lock and patent mental map
- invention architecture and claim ledger
- verified literature and prior art
- result and figure registries

## Work

1. Draft every required section in the exact frozen order.
2. Describe component interactions, workflows, variants, failure handling, and protection boundaries.
3. Use quantitative statements only when their `RES-*` records support them.
4. Embed registered figures with matching captions and distinct technical purposes.
5. Keep TRL and regulated-domain language within the evidence limit.
6. Generate the internal candidate at `drafts/disclosure.docx`.

## Output

- `drafts/disclosure.docx`

Never place build metadata, local paths, agent language, notebook/CSV filenames, or image-generation labels in the official prose.
