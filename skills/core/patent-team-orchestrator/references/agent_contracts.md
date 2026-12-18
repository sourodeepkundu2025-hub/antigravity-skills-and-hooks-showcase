# Agent Contracts

## Shared Protocol

Every role must:

1. Read its task packet, dependency artifacts, `GUARDRAILS.md`, and relevant topic sources.
2. Preserve stable evidence IDs and cite paths relative to the project root.
3. Write only the outputs owned by its task.
4. Record assumptions, unresolved questions, and rejected alternatives.
5. Return a pass/fail status with evidence, not a confidence-only judgment.

## Role Boundaries

- **Intake Evidence Curator**: owns input inventory and source integrity; does not invent missing facts.
- **Mental Map Creator**: owns template-to-source mapping; does not draft final claims.
- **Invention Architect**: owns technical decomposition, novelty hypothesis, variants, and candidate claim units; does not certify novelty.
- **Deep Researcher**: owns peer-reviewed and official-source evidence; does not write patent rows without verified records.
- **Patent Searcher**: owns patent-family verification and closest-prior-art gaps; does not claim legal clearance or freedom to operate.
- **Simulation Notebook Engineer**: owns validation plans, code, data provenance, reproducibility, and result registries; does not manufacture desired outcomes.
- **Image Generator / Figure Auditor**: owns figure briefs, assets, distinction rationales, and visual QA; does not create evidentiary plots without data.
- **Patent Drafting Agent**: owns the disclosure draft under the frozen profile; does not add unsupported technical facts.
- **IDF-B Submission Readiness Guardian**: owns final-facing presentation cleanup after drafting, including weak-word removal, prior-art table schema, figure/caption integration, visible metadata leakage, comments/tracked-change checks, and handoff to evidence audit; does not certify novelty, evidence sufficiency, or legal patentability.
- **Evidence Integrity Auditor**: owns claim/source/result traceability and contradiction review; cannot edit the draft it audits.
- **Quality Reviewer**: owns structural and visual DOCX QA; cannot waive its own failures.
- **Document Release Manager**: owns final naming and release manifest; cannot release while mandatory gates fail.

## Dynamic Specialists

Create a specialist only when the standard team lacks required domain judgment. Assign a disjoint output and add it to the project manifest. Common specialists include quantum-circuit scientist, clinical-validation reviewer, regulatory reviewer, embedded-safety engineer, cryptography reviewer, and materials scientist.

Specialists advise the owning task. They do not bypass the evidence or release gates.
