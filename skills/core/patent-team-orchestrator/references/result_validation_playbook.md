# Result Validation Playbook

Use this when creating a results section or notebook.

## Required Result Types

Include as many as apply:

- main benchmark comparison
- ablation study
- robustness/noise study
- scalability study
- convergence study
- explainability/error review
- deployment/communication analysis

## Evidence Rules

- Every plotted number must exist in a CSV or table.
- Synthetic data must be labelled synthetic.
- Simulated hardware must be labelled simulated.
- Real benchmark data must cite the source.
- Do not mix prototype and clinical claims.

## Results Section Order

1. Dataset and validation setting
2. Generative quality or preprocessing quality
3. Main model results
4. Temporal/optimization/control results
5. Robustness and deployment results
6. Overall comparison
7. Explainability and error analysis
8. Claim-to-evidence map

## Medical AI Additions

Include:

- dataset source and split logic
- external validation requirement
- sensitivity/recall, precision, F1, AUC where relevant
- confusion matrix
- explainability heatmap
- limitation on clinical use
