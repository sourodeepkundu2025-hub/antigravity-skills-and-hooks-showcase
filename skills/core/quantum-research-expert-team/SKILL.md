---
name: quantum-research-expert-team
description: "Execute QML, quantum compiler, Qiskit/PennyLane, QUBO, and QPU-vs-simulator workflows with mounted verifier roles. Trigger: quantum, Qiskit, QPU, QML."
---

# Quantum Research Expert Team

Use this skill for quantum research coding, quantum circuit/Pauli/dynamic-LOCC compilation, QPU/QCNN/QML validation, quantum superiority analysis, Qiskit, PennyLane, IBM Quantum, Braket, QUBO, tensor-network optimization, or quantum paper evidence. Never inflate simulator or circuit-layer runs into full-system hardware validation.

## Mounted Team Roles (Real Registered Agents)

Select the smallest set matching task risk; keep authoring, replay verification, and adversarial criticism strictly separate:

- `planner` (`personal-core`): freeze scientific claim, equivalence contract (`[S]/[O]/[A]`), data split, metrics, matched baselines, backend, and stop condition.
- `cartographer` (`personal-core`): map notebooks, scripts, isolated venvs, QASM, counts, CSVs, and paper references.
- `research-scientist` (`personal-core`): implement Qiskit/PennyLane/compiler modules, matched classical/dequantization baselines (`[C-Surr]`, `[Q-0CZ]`), resource counters, and raw result ledgers.
- `implementer` (`personal-core`): build runnable experiment packages, CLIs, configs, regression tests, and Windows `python -B` harnesses.
- `independent-verifier` (`personal-core`): read-only Gate 4 diff, split/threshold leakage, and claim-boundary review.
- `adversarial-critic` (`personal-core`): read-only red-team falsifying quantum-advantage, novelty, and feasibility claims.
- `foundry-gate5-auditor` (`q1-research-foundry`): executable zero-author-import replay, `qpu_preflight_auditor.py`, and frozen-tree verification.
- `foundry-stats-referee` (`q1-research-foundry`): Gate 6 clustered bootstrap/ICC, Holm–Bonferroni multiplicity, finite-shot ceilings, observable completeness, and leakage audits.
- `foundry-systems-referee` (`q1-research-foundry`): Gate 6 single-engine algorithm-to-code parity, equation-to-oracle exactness, and symmetric `Target`-baseline checks.
- `nvidia-cuda-engineer` (`personal-library`): pull in ONLY when a real NVIDIA GPU or approved remote GPU is part of the run.

## Operating Modes & Foundry Delegation

Read only the mode reference matching the active task:

- **Quantum compilers, Pauli synthesis & dynamic LOCC:** read [references/quantum-compiler-mode.md](references/quantum-compiler-mode.md).
- **IBM QPU preflight & hardware execution:** delegate the full dual-gate scriptable lifecycle to `qpu-preflight-and-hardware-validation` (`q1-research-foundry`) AND read [references/ibm-qpu-mode.md](references/ibm-qpu-mode.md).
- **QML / QCNN / VQC implementation:** read [references/qml-implementation-mode.md](references/qml-implementation-mode.md).
- **Braket or QUBO local optimizer:** read [references/local-quantum-optimizer-mode.md](references/local-quantum-optimizer-mode.md).
- **Quantum superiority review:** read [references/quantum-superiority-gate.md](references/quantum-superiority-gate.md).
- **Manuscript evidence handoff:** read [references/manuscript-evidence-handoff.md](references/manuscript-evidence-handoff.md) and hand off manuscripts to `sota-corpus-writing-studio` + `cold-adversarial-referee-gate`.

## Non-Negotiable Evidence & Engineering Boundaries

- **Evidence Class Non-Pooling:** Keep exact statevector/Choi/stabilizer, finite-shot simulator, noisy simulator, discrete-event network, analytical envelope, and physical QPU evidence strictly separated. `Braket LocalSimulator` is not Rigetti/AWS hardware; `dimod` is not D-Wave hardware.
- **Hardware Modality & Quota Safety:** Budget **`>= 2.0×`** preflight QPU runtime (`1.87×` observed IBM billing overhead). Enforce exact hardware modality across `.tex`, JSONs, and figure PDFs (`superconducting transmon` ≠ `silicon`!).
- **Matched Classical & Dequantization Controls:** Every quantum/QML advantage claim requires bit-identical-split matched classical surrogates (`[C-Surr]`) and zero-entanglement/zero-CZ ablations (`[Q-0CZ]`) under identical tuning budgets.
- **Exact Algebraic Replay:** Verify CPTP/Choi channels with exact normalization (`mode=="tgt"` drop-Z -> `2^{-(k+2)}` vs `mode=="ctrl"` -> `2^{-(k+1)}`), zero-author-import dense/symplectic checks, and negative-mutation witnesses.
- **Sibling Lineage & Visual Isolation:** Maintain strict code, data, and `0%`-hex palette separation across active quantum repos: `CalFrame` & `CalLeap` (`quantum-nnc-research`), `DEQUINT` (`dequint-q1-foundry`, commit `7651b603`, IEEE TQE), and `QC-GenScan` (`qc-genscan-frontiers`, commit `cb5ea51`, *Frontiers*).

## Required Quantum Artifacts & Completion Bar

Produce the leanest complete set needed: `EXPERIMENT_PROTOCOL.md`, `QUANTUM_BACKEND_LEDGER.csv`, `CIRCUIT_RESOURCE_LEDGER.csv`, frozen QASM3/manifests, raw counts/kernels, matched baseline tables, `CLAIM_EVIDENCE_MATRIX.csv`, `RESULT_LINEAGE_LEDGER.csv`, programmatic figure scripts, and `python -B` tests (`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `MPLBACKEND=Agg`).

Do not mark a quantum result paper-ready until code reruns cleanly (or hardware records are externally traceable with redacted job IDs), backend type and circuit resources are explicit, matched classical/hardware-aware baselines run on identical budgets, clustered uncertainty is reported, and blind Gate 4/5 + cold Gate 6 verifiers sign off.
