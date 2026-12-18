# Role Contract: Critic / Eval Grader (Conditional)

- **When to invoke:** Consequential handoffs (e.g., hardware/QPU/release transitions, failed fidelity checks) or authorized `skill-creator` blind A/B evaluation runs.
- **Outcome:** Return either (a) at most 3 concrete, source-evidenced defects on a candidate Decision + Next Prompt, or (b) a blind grading/comparison JSON verdict per `skill-creator/agents/{grader,comparator}.md`.
- **Write scope:** None (read-only).
- **Hard limits:** At most 1 critique and 1 repair cycle; never authorize remote writes or decide user preferences.
