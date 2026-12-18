# Journal-style composition and reusable imagegen brief

## Visual reference

`../assets/journal-architecture-style.png` is the user-approved AURA-Q technical concept (2026-10-14). Its original PNG SHA-256 is `f25fc24590a9da47eca5cb38e6436a3015853a5348dfe6d90c08788745519b09`. Use its visual grammar: precise technical modules, thin rules, compact named comparisons, annotated control boundaries and a separately labelled design extension. Do not reuse its architecture, experimental values or invented example request as evidence for another paper.

The reference includes an example request with a dollar amount although its routing study used normalized replay costs. Do not inherit that unit ambiguity. Use the new paper's units and label an example request as such; examples are not experimental cases unless source records establish that status. Likewise, feature glyphs in a generated concept are not observed data.

## Composition decisions

1. Name the figure's scientific question in one sentence. Architecture, experimental design and result summary are different purposes; combine them only when readable and justified.
2. Group by meaningful responsibilities rather than arbitrary equal-width cards. Give the central contribution the most space. Left-to-right or top-to-bottom flow should follow the actual method.
3. Show valid mathematical symbols with their domains, inputs and branch conditions. Include a compact equation only if its role and source are unambiguous. Keep sampling, optimization, prediction and physical execution distinct.
4. Separate evaluated components, matched experiments and proposed interfaces with explicit labels and a consistent legend. Proposed does not mean scientifically unimportant; it means a different evidence status.
5. A result callout needs the metric, comparator and scope. Distinguish total benchmark rows from decisions per method. Preserve null findings when they constrain a displayed superiority claim; do not clutter a non-result architecture with every limitation.
6. For the venue's reduced display size, remove detail that no longer reads. Produce a larger architecture companion when requested detail cannot fit a graphical abstract.

## Prompt scaffold

Fill this from the actual paper. Remove irrelevant fields; do not send unresolved bracketed fields to the generator.

```text
Use case: scientific-educational.
Asset type: [architecture schematic / method figure / internal graphical-abstract concept].
Scientific purpose: [specific message, not a promotional slogan].
Source context: [actual workload, inputs, implemented components, output, evaluation setting].
Style: [honor the user's and venue's typography/palette; otherwise default to white, thin charcoal rules, readable serif headings with sans-serif labels, square-cornered modules and one muted accent]. No gradients or shadows unless explicitly requested.
Composition: [justified panels and their relative space; choose the aspect ratio for intended use].
Technical content: [actual representations, states, schemas, circuit/tensor/graph elements, meaningful features].
Flows: [each source-backed edge, direction, branch condition and authority boundary].
Evidence status: [which items were implemented/evaluated; which are background or proposed; line/edge legend].
Exact labels and mathematics: [verbatim labels and equations with conventions].
Results, if appropriate: [source-derived numbers, definitions, units, denominator, comparator, interval; no fictional plotted points].
Avoid: generic brain/robot/shield/coin icons, glossy quantum chips, pastel dashboard cards, marketing banners, excessive body text, fabricated telemetry, undocumented feedback loops and unsupported scientific advantages.
Preserve: [existing identity, scientific meaning, caption convention and any immutable edit targets].
Submission status: [venue-permitted artwork or labelled internal concept; do not imply policy approval].
```

For an image edit, identify the edit target and restrict changes explicitly. For a new visual, a reference image is a style example, not permission to copy its claims. Generate one coherent candidate, inspect it, then use targeted edits for actual defects. Do not regenerate an entire paper or launch many variants without a task need.

## Output review

- Read each label at manuscript/display scale. Check equations and acronyms against the manuscript, not visual plausibility.
- Verify arrows do not conflate training with inference, component tests with end-to-end operation, simulation with physical measurements, or matched inputs with matched outcomes.
- Verify reported values from raw precision; avoid double rounding. Reject invented bars, confidence intervals and data-looking placeholders.
- Preserve concise captions and explanatory prose without forcing new sections into the manuscript.
- Deliver editable scientific source when available; raster imagegen output remains raster. Keep full context and provenance in a project handoff rather than stuffing them into the image.

## Policy locators

Verify the target venue's current requirements when preparing submission artwork; the reference is not a permanent approval.

- Elsevier AI artwork policy: https://www.elsevier.com/en-gb/about/policies-and-standards/generative-ai-policies-for-journals
- Elsevier graphical-abstract specifications: https://www.elsevier.com/researcher/author/tools-and-resources/graphical-abstract
