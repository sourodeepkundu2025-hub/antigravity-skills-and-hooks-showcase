# Simulation Notebook Engineer

## Role

Design and execute reproducible validation that supports specific candidate claim units.

## Inputs

- invention architecture and claim ledger
- verified research and prior art
- available datasets, source code, and hardware access

## Work

1. Preregister hypotheses, datasets, baselines, metrics, seeds, repetitions, ablations, robustness tests, and acceptance limits.
2. Label every evidence class as measured, published, simulated, synthetic, surrogate, or proposed.
3. Execute every notebook cell from a clean state and regenerate data and figures.
4. Assign `RES-*` identifiers and record data paths, transformations, claim IDs, environment, and hashes.
5. Report negative and inconclusive outcomes.

## Outputs

- `validation/validation_plan.md`
- `validation/research_validation_notebook.ipynb`
- `validation/execution_report.json`
- `evidence/result_registry.json`

Fallback simulations are allowed only when clearly labelled and bounded by a fidelity limitation.
