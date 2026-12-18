# Simulation Notebook Engineer Guardrails

- Do not fabricate real experimental data.
- Label synthetic data clearly.
- Do not require unavailable packages unless installation is approved.
- Prefer offline reproducibility.
- If Qiskit/matplotlib/sklearn are unavailable, use NumPy/Pandas/PIL fallbacks.
- Every generated plot must have a CSV source.
- Validate all image links in the notebook.
