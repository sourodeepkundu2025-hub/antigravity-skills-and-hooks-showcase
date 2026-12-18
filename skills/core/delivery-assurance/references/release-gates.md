# Release gates

| Artifact | Gate |
| --- | --- |
| Code | Relevant tests, lint/type/build where available, diff review, manual behavior check for user-facing changes |
| Research | Opened authoritative sources, claim/source mapping, freshness/contradiction audit, uncertainty stated |
| DOCX/PDF/Slides | Correct source/template, structural check, render/page inspection, no leakage of build metadata |
| Data | Reproducible inputs/methods, recomputed key outputs, leakage/quality/uncertainty check |
| Product UI | Core flow, error/loading/empty states, responsive and keyboard/reduced-motion accessibility, visual inspection |
| Integration | Auth/permission boundary, real live operation, safe failure/retry behavior, no secret in output |
| Agentic workflow | Team plan, capability grants, trace/artifact provenance, evaluation and independent verifier result |

Block release if a required gate is unavailable unless the limitation is explicitly disclosed and accepted.
