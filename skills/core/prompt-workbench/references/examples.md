# Behavioral examples

Rewrite input: `make this better: review my repo for bugs dont change code`

Output:
Review the repository at [NEEDED: repository path or URL] for reproducible bugs. Inspect the relevant code and existing tests. For each finding, give the triggering condition, expected versus observed behavior, severity, and file/line evidence. Distinguish confirmed defects from unverified concerns. Keep the review read-only and report coverage limits. Return findings ordered by severity.

Chat input: `grill this: build a tool for my team`

Output:
What recurring task should the tool help your team complete? Start with one task so the prompt can define a concrete result.

After answer `turn messy meeting notes into actions; finalize`:

Output:
Design a tool that turns supplied meeting notes into a list of team actions. Extract each action, owner and due date where explicitly stated; mark missing owners or dates as unknown. Keep decisions separate from proposed actions and link each extracted item to its supporting note. Do not assign commitments that the notes do not establish. Return the proposed user workflow, input/output examples, implementation assumptions and acceptance criteria. [NEEDED before implementation: target environment and notes privacy constraints.]

Auto input: `add words to always get highest Auto model`

Output:
Improve the following task prompt to state its actual complexity, constraints and verification needs clearly: [NEEDED: task prompt]. Preserve the intended outcome and add no fabricated difficulty or urgency. Where supported, express a preference for correctness and completeness over speed. Do not change runtime settings or claim that wording guarantees the selected model. Return only the improved task prompt.
