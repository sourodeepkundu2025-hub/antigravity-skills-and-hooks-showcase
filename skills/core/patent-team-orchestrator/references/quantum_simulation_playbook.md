# Quantum Validation Playbook

## Evidence Classes

State exactly which class produced each result:

- physical quantum hardware;
- noisy quantum simulator;
- ideal statevector or shot simulator;
- quantum annealer or annealing simulator;
- quantum-inspired classical surrogate;
- classical baseline.

Never merge these classes in one performance claim.

## Preregistered Protocol

For every quantum experiment record:

- problem encoding and feature map;
- qubit count and mapping;
- ansatz, layers, depth, gate counts, entanglement, and trainable parameters;
- shots, seeds, repetitions, optimizer, stopping criteria, and initialization;
- backend/provider/version and calibration or noise model;
- error mitigation, transpilation, embedding, chain strength, or decoding;
- classical baselines with comparable data and tuning budgets;
- primary metric, uncertainty, acceptance threshold, and failure criterion.

## Required Evidence Families

Use those relevant to the claimed mechanism:

- predictive or optimization performance;
- approximation ratio or energy convergence;
- kernel alignment/separability;
- circuit depth, two-qubit gates, and parameter count;
- shot sensitivity and variance;
- noise robustness and mitigation;
- scaling in qubits, variables, samples, communication, or runtime;
- ablation of the quantum component;
- simulator-to-hardware or surrogate-fidelity comparison when hardware claims are made.

## Quantum Figures

- encoding and measurement circuit;
- variational or annealing control loop;
- classical-quantum-classical data path;
- backend/noise/fallback path;
- convergence with uncertainty;
- depth/noise/shot/resource trade-off;
- ablation against strong classical baselines.

Circuit figures must match executable code or a clearly marked proposed embodiment.

## Dependency Fallback

When a quantum SDK or backend is unavailable, a NumPy/PIL surrogate may demonstrate pipeline mechanics only. Record it as `surrogate`, state the missing fidelity test, and prohibit quantum-advantage, hardware-performance, deployment-readiness, or TRL-elevation claims from that result.

The preferred recovery order is:

1. use the project-pinned quantum environment;
2. use an installed simulator with recorded version;
3. generate a reproducible surrogate with explicit mathematical definition;
4. leave the result as a proposed validation when no credible execution is possible.
