# Quantum Compiler, Pauli Synthesis & Dynamic LOCC Mode

Use when designing, benchmarking, or auditing quantum circuit routers, Pauli-frame/Clifford synthesizers, dynamic LOCC/CPTP compilers, or modular multi-core interconnect compilers.

## 1. Explicit Contract Taxonomy (Zero Conflation)

Declare and isolate the exact compilation contract in every table, figure, and test:
- **Track-R:** strict CNOT-only ideal-graph routing (no hidden 1Q/basis folding).
- **Track-N:** native 1Q+2Q hardware-aware compilation (`cz`/`ecr`, `rz`, `sx`, `x`).
- **Dynamic LOCC / CPTP:** mid-circuit measurement + classical feed-forward channels (evaluated via exact CPTP Kraus/Choi equivalence, never unitary-only checks).
- **Equivalence Contracts:** **`[S]`** strict fixed-site exact unitary, **`[O]`** open layout/permutation/term-reordering, **`[A]`** observable-absorbed. When benchmarking open-layout external tools (`TKET-GPS`, `Canopus`, `QuCLEAR`, `Rustiq`, `Qiskit-Opt3`, `Lazy-Synth`), report BOTH `[S]` and native `[O]`/`[A]` with uncapped tuning rather than imposing silent post-hoc SWAP penalties.

## 2. Single-Engine Parity & Symbolic-to-Executable Oracle Checks

- **Single-Engine Rule:** Every table and figure claiming to evaluate "Method X (Algorithm 1)" MUST run the exact same unified compiler module/commit. Never mix v1 simulation tables with v2 hardware tables under one algorithm name.
- **Equation-to-Code Oracle:** For every DP, scoring rule, or closed-form proposition, run an exhaustive small-$n$ oracle against BOTH the LaTeX formula and the Python function. Never trust filenames (`dp.py`, `1D_astar.py`) as proof of optimality.
- **Parameter Lock:** Verify analytical constants plugged into closed-form predictions (`|S_spec|`, `tau_sync`, gate error rates) match the live experimental configuration bit-for-bit.

## 3. Zero-Author-Import Blind Replay & Adversarial Mutations

Independent Gate 4/5/6 verification MUST import ZERO author compiler modules (enforced via AST + `sys.modules` checks):
- Replay operator equivalence from scratch using dense NumPy unitaries, CPTP Kraus/Choi matrices (verify exact normalization: `mode=="tgt"` drop-Z equals X-dephasing `H Z H = X` with `2^{-(k+2)}` max entry diff vs `2^{-(k+1)}` for `mode=="ctrl"`), or GF(2) symplectic / CHP stabilizer tableaux.
- **Dirty-State Contract Check:** Test arbitrary non-`|0>` / dirty input states programmatically (catches silent `|0>` state-prep assumptions such as deferred `H` after Bell pairs).
- **Negative-Mutation Witnesses:** Inject deliberate faults (swapped gate order, dropped terminal Clifford, flipped 1-bit feed-forward parity) and assert `100%` detection.

## 4. Symmetric Baselines, `H-01` Prevention & Honest Timing

- **Hardware-Awareness Symmetry:** Give every baseline (`LightSABRE`, `Qiskit-Opt3`, external synthesizers) the exact same calibration tier (`Target` vs `CouplingMap`) and fair post-optimization — never cripple a baseline with an unoptimized tail or noise-blind graph.
- **Prevent Double-Lowering (`H-01`):** When evaluating profile-blind arms across multiple/direction-flipped hardware snapshots, pass raw undirected operations (`eval_undirected=True`) into held-out evaluators and keep a regression test verifying zero snapshot-0 pre-lowering bleed.
- **Matched Classical & Dequantization Controls:** Include matched-budget classical surrogates (`[C-Surr]`) or zero-entanglement/zero-CZ ablations (`[Q-0CZ]`) whenever claiming quantum or architectural gains.
- **Timing & Windows Execution Hygiene:** Report compile time as **5-repeat warm-import median ± IQR** on strictly matched cohorts (single-run Windows timing is invalid). Run with `$env:PYTHONDONTWRITEBYTECODE="1"`, `python -B`, explicit `PYTHONPATH=src` (avoids non-editable site-packages shadows), `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, and `MPLBACKEND=Agg`. Prefer exact `method='stabilizer'` over slow MPS on Clifford-dominated circuits, and watch Windows `ProcessPoolExecutor` deadlocks.
