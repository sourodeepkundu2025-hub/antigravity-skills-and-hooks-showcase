# IBM QPU Mode (Dual-Gate Preflight, Heron Physics & Clustered Stats)

Use when preparing, executing, or auditing physical IBM Quantum hardware jobs. Delegate full scriptable validation to `qpu-preflight-and-hardware-validation` (`q1-research-foundry`) and `qpu_preflight_auditor.py`.

## 1. Access, Auth & Secret Hygiene

- **Cloudflare 403 MCP Pitfall:** Direct REST via `ibm-quantum` MCP hits Cloudflare HTTP 403 Error 1010 even when IAM auth succeeds. **ALWAYS use `qiskit_ibm_runtime` (`QiskitRuntimeService()`)** inside an isolated venv (e.g., `quantum-nnc-sota-bench` with `qiskit==2.6.2`, `qiskit_ibm_runtime==0.52.1`).
- Never print, echo, or commit API keys, IBM CRNs, `%USERPROFILE%\.qiskit\qiskit-ibm.json`, or raw QPU job IDs. Watch for curly-brace JSON paste errors when configuring local credentials.
- In public artifacts and manuscripts, redact raw provider job IDs to deterministic SHA-256 prefixes (`job_id_sha256`).

## 2. Mandatory Hard Gate 4 Pre-Flight Stop (Before Any Hardware Spend)

Before submitting a single physical job:
1. Run read-only live telemetry (backend status, rolling 28-day Open Plan quota remaining, calibration snapshot timestamp, median 2Q error, readout error).
2. Freeze exact native-ISA QASM3 circuits + SHA-256 manifest with `qpu_jobs_submitted = 0`, `optimization_level = 0`, and explicit DD/Twirling settings (`False` unless experimentally studied).
3. Verify noiseless exact replay TVD `<= 1e-10` via zero-author-import verifier and run `qpu_preflight_auditor.py --mode preflight --quota-safety-multiplier 2.0 --hardware-modality superconducting`.
4. **Quota Safety Margin (`>= 2.0×`):** Observed IBM billing exceeded preflight runtime estimates by **`1.87×`** (`18.74 s` est -> `35.0 s` billed on `ibm_kingston`). Always verify `estimated_qpu_seconds * 2.0 <= quota_remaining_seconds` and confirm owner authorization before submission.

## 3. Experimental Design & IBM Heron r2 Physics

- **Counterbalanced Interleaving:** Submit comparator arms in counterbalanced Latin-square + mirror-reversed interleaved batches inside a single job/session to neutralize temporal drift (verify batch-order correlation `|r| ≈ 0`, e.g., `r = +0.0002`, and pass `--check-interleaved-balance`).
- **Observable Completeness:** Never rely solely on computational-basis `|0>^n` distributions (phase-blind) or 100%-Clifford stabilizer checks. Include multi-basis `{X, Y, Z}` phase-sensitive controls and non-Clifford / application-relevant observables.
- **Heron r2 Hardware Realities (`ibm_fez`, `ibm_marrakesh`, `ibm_kingston`):** Account for symmetric `cz` (`dt = 4 ns`), unmodeled global `if_else` dynamic-circuit controller stall (`tau_sync ≈ 3.06 µs`), GHZ-ancilla `|ZZ|` phase inversion, ALAP `|0>` spectator shielding, and chip-gated `measure_2` behavior.
- **Exact Physical Modality:** IBM Heron/Eagle chips are **superconducting transmon** processors — NEVER write `"silicon"` in prose, JSON summaries, or embedded vector figure PDFs! Label illustrative vs live qubit-patch figures explicitly.

## 4. Statistical Rigor & Public Results-Only Hygiene

- **Clustered Inference (Never Pool `M chips × W workloads` as iid!):** Aggregate to independent experimental clusters (`W` workloads), compute crossed random-effects ICC, exact cluster-level Wilcoxon (`k / 2^W`) + Holm–Bonferroni (`p_H2` primary vs `p_H_all`), **absolute Δ** as primary endpoint (never fragile near-zero ratios), finite-shot ideal ceilings, and covariance-aware SEs.
- **Saved Private Evidence:** backend name, calibration snapshot, frozen ISA manifest + SHA-256, shots, `optimization_level=0`, raw counts, timestamps, billed vs estimated QPU seconds, and parser version.
- **Results-Only Public Artifacts:** Publish sanitized snapshots, raw counts (`job_id_sha256`), benchmark JSONs, `SHA256SUMS.txt`, and pure-stdlib `verify_artifact_integrity.py` + `reproduce_tables.py` — ZERO proprietary compiler source code.
- **Paper Wording:** Say `"physical IBM QPU execution"` only for provider-returned jobs, never claim circuit-layer runs validate an entire end-to-end system, and never leak internal primitive names (`SamplerV2`, `Fake*`) or raw credentials into manuscripts.
