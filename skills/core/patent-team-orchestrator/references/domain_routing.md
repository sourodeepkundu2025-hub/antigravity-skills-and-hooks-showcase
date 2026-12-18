# Domain Routing

The initializer compiles required specialist tasks from the declared domain and jurisdiction.

| Signal | Added specialist | Required review |
|---|---|---|
| quantum, QAOA, QUBO, VQC, QSVM, annealing | quantum-circuit-specialist | Encoding, circuit/resources, backend, noise, classical baseline, surrogate limits |
| medical, clinical, patient, diagnosis, health, wound, disease | clinical-validation-reviewer | Data leakage, validation, metrics, calibration, explainability, intended use, safety |
| India plus software/AI/ML/quantum/algorithm | india-cri-reviewer | Technical problem, technical means, technical effect, algorithm-as-such risk |

Additional specialists can be registered at runtime with `add-specialist`. A specialist task becomes a dependency of every consumer that relies on its judgment.
