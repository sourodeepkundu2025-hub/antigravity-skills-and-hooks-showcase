# QML and medical-AI reporting checklist

## Data and clinical context

- Dataset version, source, license, ethics/consent route.
- Patient/subject count, sample/image count, class count.
- Prediction unit and reference standard.
- Inclusion, exclusion, missing data, and cohort flow.
- Subject/site/time-aware split and external evaluation.

## Classical AI

- Input representation and feature-selection scope.
- Matched baselines and comparable tuning budgets.
- Seeds, folds/repeats, thresholds, calibration.
- AUROC/AP plus threshold metrics and confidence intervals.
- Subgroup, subject-level, and error analyses.

## Quantum/QML

- Encoding/feature map and mathematical definition.
- Qubits, depth, repetitions, gates, trainable parameters.
- Backend name and version; simulator versus named hardware.
- Shots, seeds, transpilation/noise settings, and run dates.
- Kernel construction, centering/normalization, PSD handling.
- Resource/time/cost accounting and exact classical comparator.
- Statevector/shot/hardware agreement where applicable.

## Claims

- `feasibility`: code and bounded experiment executed.
- `predictive performance`: frozen test or grouped validation supports the metric.
- `generalization`: independent data or appropriate external validation.
- `clinical utility`: decision-impact or prospective evidence.
- `quantum advantage`: resource-aware matched evidence beyond a classical alternative.

Never promote a claim across these levels without new evidence.
