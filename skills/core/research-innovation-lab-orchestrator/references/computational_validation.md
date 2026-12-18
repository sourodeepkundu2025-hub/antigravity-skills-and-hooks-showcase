# Computational Validation Contract

Create `EXP-*` before execution. Freeze:

- source paper reproduction protocol and deviations;
- dataset identity, licence, preprocessing, split, exclusions, and leakage checks;
- code revision, dependencies, hardware/backend, seeds, repetitions, and compute budget;
- fair baselines and tuning budget;
- primary and secondary metrics, statistical unit, uncertainty, multiplicity, and stopping rules;
- ablations, robustness axes, expected failure modes, and success/null/failure criteria.

Run a faithful reproduction separately from a recreated baseline. Never call a recreation the paper's result.

Every execution receives `RUN-*` linked to its environment, code, data, and `EXP-*`. Every plot must derive from registered machine-readable data. Preserve failed reproductions, regressions, instability, exclusions, and inconclusive outcomes as `NEG-*`.

Use ACM artifact-review terminology and require functional, documented artifacts:
https://www.acm.org/publications/artifacts

For ML, also check current NeurIPS reproducibility, transparency, ethics, and societal-impact requirements:
https://neurips.cc/public/guides/PaperChecklist
