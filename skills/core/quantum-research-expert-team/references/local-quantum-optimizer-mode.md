# Local Quantum Optimizer Mode

Use for Braket LocalSimulator, QAOA/QUBO local runs, dimod exact solving, tensor checks, or D-Wave alternatives when paid hardware access is unavailable.

Allowed evidence:

- local QUBO construction;
- exact local solver optimum;
- Braket local simulator QAOA/Ising samples;
- tensor-network contraction/resource checks.

Forbidden wording:

- Do not describe Braket LocalSimulator as Rigetti/AWS hardware.
- Do not describe dimod local results as D-Wave hardware.
- Do not imply paid solver access exists unless verified.

Required outputs:

- QUBO coefficients;
- solver/backend name;
- shots or exact-solver status;
- best energy/objective;
- sample distribution;
- mapping from optimization result to the manuscript claim.
