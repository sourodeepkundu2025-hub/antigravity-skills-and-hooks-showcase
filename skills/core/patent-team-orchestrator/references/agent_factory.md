# Specialist Agent Factory

Create a specialist only when a topic needs judgment outside the standard team, such as quantum-circuit fidelity, clinical validation, regulatory evidence, cryptography, embedded safety, materials, or manufacturing.

## Required Agent Files

```text
agents/<agent-name>/SKILL.md
agents/<agent-name>/GUARDRAILS.md
agents/<agent-name>/MEMORY.md
```

`SKILL.md` must define role, typed inputs, work steps, owned outputs, and required judgment. `GUARDRAILS.md` must define prohibited claims, source requirements, escalation conditions, and conflicts of interest. `MEMORY.md` stores only durable reusable lessons, source families, useful search terms, and known pitfalls; do not store project secrets or absolute local paths.

## Runtime Registration

Add a disjoint specialist task to a live project:

```powershell
python scripts/patent_pipeline.py add-specialist `
  --project "<project>" `
  --id "quantum-circuit-review" `
  --owner "quantum-circuit-specialist" `
  --after invention-architecture `
  --before validation-design `
  --output "analysis/quantum_circuit_review.md" `
  --gate "Circuit, noise, backend, and fidelity assumptions are technically reviewed."
```

Do not let two agents own the same output. Insert the specialist before every task that consumes its judgment. If a specialist changes an upstream artifact, reopen that task so dependent work is invalidated.

The main orchestrator reconciles specialist findings and owns release.
