---
name: patent-team-orchestrator
description: 'Coordinate prior-art search, claim charts, figures, and Generic IDF patent disclosures without fabricated evidence. Trigger: patent, IDF, prior art.'
---

# Patent Team Orchestrator

Run patent work as a gated evidence pipeline. Treat the final disclosure as a release artifact, not a free-form document-generation task.

## Start Or Resume

1. Read `references/ORCHESTRATOR.md` and `references/pipeline_contract.json`.
2. Read `references/global_memory.md`, `references/failure_modes.md`, and the relevant template profile.
3. Read only the domain references required by the topic:
   - automatic specialist routing: `references/domain_routing.md`
   - research and prior art: `references/search_query_templates.md`
   - figures: `references/figure_taxonomy.md`
   - results: `references/result_validation_playbook.md`
   - quantum topics: `references/quantum_simulation_playbook.md`
   - new specialist roles: `references/agent_factory.md`
4. Initialize a project with:

```powershell
python scripts/patent_pipeline.py init --topic "<topic>" --workspace "<workspace>" --template generic-idf
```

5. Resume only from the project's `state/run_state.json`. Do not infer completion from file presence alone.

## Research Innovation Handoff

When `work/research_innovation_manifest.json` is supplied by `$research-innovation-lab-orchestrator`, import it with:

```powershell
python scripts/patent_pipeline.py init --topic "<topic>" --workspace "<workspace>" `
  --template generic-idf --research-handoff "<path-to-research_innovation_manifest.json>"
```

The importer verifies the sealed manifest, approval record, referenced relative paths, and SHA-256 hashes before copying an immutable handoff package into the patent project. Do not accept its scientific differentiation as patent novelty. The patent searcher must still verify patent families, and the invention architect must create new `CLM-*` records under this pipeline.

## Operating Rules

- Freeze the selected template before drafting.
- Keep research claims, patent records, result data, figures, and disclosure text linked through IDs.
- Start a task only when its declared dependencies have passed.
- Complete a task only after its required outputs exist and pass its gate.
- Reopen an upstream task when evidence changes; invalidate all dependent work.
- Keep intermediate work under `work/`. Place the single authoritative DOCX under `release/official/`.
- For Generic IDF disclosures, run `idf-b-submission-readiness-guardian` after drafting and before evidence audit to catch weak prose, table-schema drift, figure/caption gaps, and visible DOCX metadata leakage.
- Use subagents for bounded specialist work when the user requests an AI team. The main orchestrator owns integration and release.
- Do not release when evidence, figure, notebook, DOCX, or render checks fail. The local CLI cannot authenticate approver identity, so local waivers are disabled; add an authenticated approval integration before accepting any exception.

## Commands

```powershell
python scripts/patent_pipeline.py status --project "<project>"
python scripts/patent_pipeline.py start --project "<project>" --task <task-id> --actor <agent>
python scripts/patent_pipeline.py complete --project "<project>" --task <task-id>
python scripts/patent_pipeline.py fail --project "<project>" --task <task-id> --reason "<reason>"
python scripts/patent_pipeline.py reopen --project "<project>" --task <task-id> --reason "<reason>"
python scripts/patent_pipeline.py validate --project "<project>"
python scripts/patent_pipeline.py release --project "<project>"
```

## Release Contract

Release only when:

- the source and template are locked;
- literature and patent records are URL-verified;
- every material claim has evidence or is labelled as a proposal;
- every result figure maps to data and an execution record;
- exact duplicate figures are absent and related figures state distinct purposes;
- the notebook is valid and its linked assets exist;
- the DOCX follows the frozen profile, contains no rough-work metadata, and has one authoritative filename;
- visual rendering passed;
- TRL and regulated-domain claims match the available evidence.

Deliver the official DOCX first. Mention support artifacts only when they are part of the evidence package.
