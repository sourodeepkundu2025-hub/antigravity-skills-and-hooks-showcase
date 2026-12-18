# Quantum deep-review contract

Use this reference only for quantum, quantum-machine-learning, quantum-inspired, or hybrid results and claims. The source ledger is authoritative over any narrative summary.

## Evidence intake

Require locators for the manuscript, code revision, configuration, dataset/split manifest, raw or minimally processed results, environment lock, backend/job evidence, figures/tables, and any comparison runs. Mark each item `present`, `partial`, `stale`, `missing`, or `not applicable`. A screenshot or prose claim is not execution evidence.

Classify every experiment as exactly one of:

- real QPU execution with provider/job evidence;
- noisy simulation with explicit noise model and shot count;
- ideal simulation;
- quantum-inspired classical computation;
- proposed but unexecuted.

Never let language in the paper, abstract, caption, or slides imply a stronger class.

## Mandatory analytical coverage

1. Problem and claim map: enumerate material claims, the result that supports each, and unsupported or circular claims.
2. Data validity: provenance, sample unit, label integrity, preprocessing fit boundary, train/validation/test separation, subject/site/time leakage, duplicates, and class imbalance.
3. Quantum representation: encoding, qubit count, feature-to-qubit mapping, truncation/compression, ansatz, entanglement, observables, measurement, parameter count, and trainability risks.
4. Resource report: transpiled depth, one- and two-qubit gates, shots, circuit evaluations, optimizer evaluations, wall time, hardware/backend, queue time if relevant, and random seeds.
5. Optimization validity: loss, optimizer, initialization, convergence evidence, hyperparameter search budget, stopping rule, barren-plateau or gradient diagnostics, and selection bias.
6. Baseline parity: identical split and preprocessing; tuned classical and simple baselines; comparable parameter/search/compute budgets; ablations for the quantum component; and a no-quantum or shuffled-label control where meaningful.
7. Statistical validity: per-seed/per-fold results, confidence intervals, effect sizes, paired tests where valid, multiplicity handling, calibration and threshold selection where relevant, and practical significance.
8. Noise and hardware validity: realistic noise assumptions, readout/mitigation disclosure, sensitivity to shots/noise, hardware drift, and whether simulator findings plausibly transfer.
9. Reproducibility: executable entry point, locked dependencies, deterministic seed policy, device/backend identifiers, artifact hashes, commands, and result lineage.
10. Claim discipline: separate observed result, interpretation, hypothesis, novelty claim, and quantum-advantage claim. Do not accept advantage language without a matched, resource-aware comparison and uncertainty analysis.

## Severity and verdict

Tag every finding:

- `BLOCKER`: invalidates the primary result or makes it unverifiable;
- `MAJOR`: could change the main conclusion or publication decision;
- `MINOR`: bounded defect that does not overturn the conclusion;
- `EDITORIAL`: wording or presentation issue only.

Return one verdict: `not reviewable`, `reject in current form`, `major revision`, `minor revision`, or `ready for the stated scope`. Include the minimum evidence that would change the verdict. Never rewrite the whole paper as a substitute for validity review.
