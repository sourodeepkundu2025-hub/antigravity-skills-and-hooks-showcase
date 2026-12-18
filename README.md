# Antigravity Skills & Declarative Auto-Router Showcase

Curated, portable, zero-secret showcase of **Sourodeep Kundu's 26 original generalizable Agent Skills** (`21` core engineering/research skills + `5` governance/orchestration/security library skills) paired with a pure-stdlib **`PreInvocation` TOML auto-routing hook** (`hooks/auto_route_hook.py`, `hooks/workflow_policy.py`, `routing.toml`).

Designed for **Google Antigravity**, **Claude Code**, and **OpenAI Codex** with zero hardcoded machine paths (`${PLUGIN_ROOT}` / `${WORKSPACE_ROOT}`), zero third-party prompt pack redistribution, and fail-closed safety gates.

---

## Architecture Overview

1. **Declarative `PreInvocation` Auto-Router (`hooks/` + `routing.toml`):**
   - `hooks/auto_route_hook.py` hashes `(conversationId, lastUserInput)` to emit at most one advisory `<AUTO_ROUTE>` block per distinct user prompt (zero duplicate injections across multi-step tool turns).
   - `hooks/workflow_policy.py` classifies intent, risk tier (`routine` -> `consequential`), Karpathy engineering checklists, matched skills/agents, and explicit remote-write approval gates (`no_direct_main_master_push`).
   - `projects.example.json` demonstrates portable project auto-discovery via `AUTO_ROUTE_PROJECTS` (never hardcoding local paths).
2. **21 Core Generalizable Skills (`skills/core/`):**
   - **Engineering & Execution Craft (`7`):** `karpathy-guidelines`, `autoresearch`, `delivery-assurance`, `universal-task-director`, `agent-team-composer`, `repo-cartographer`, `repo-loc-navigator`
   - **Research & Scientific Workflows (`7`):** `q1-journal-paper-team`, `quantum-research-expert-team`, `low-resource-research-mentor`, `research-architecture-figures`, `research-innovation-lab-orchestrator`, `research-paper-form-extractor`, `venue-and-paper-schema-miner`
   - **Tooling, Diagrams & Diagnostics (`5`):** `chat-conductor`, `context-diagram-guardian`, `live-chrome-tool-factory`, `mcp-doctor`, `prompt-workbench`
   - **Evidence-Gated Patent Tooling (`2`):** `patent-team-orchestrator` *(institution-agnostic `generic_idf.json` schema)*, `patent-gemini-image-studio` *(fail-closed journal-exclusion guard)*
3. **5 Original Library Skills (`skills/library/`):**
   - `agent-governance` — explicit remote-write authority & branch protection discipline
   - `ai-team-bootstrap` — proportional minimum-sufficient team scaffolding
   - `low-token-work-team` — budget-aware routing, task-card compilation, and verification scripts
   - `parallel-research-dispatch` — disjoint fan-out coordination for independent investigations
   - `security-scan` — pre-delivery secret, hygiene, and threat-surface checklist

---

## Quick Verification (Zero External Dependencies)

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"

# 1. Verify PreInvocation hooks & routing.toml
python -B -m unittest discover -s hooks -p "test_*.py" -v

# 2. Verify skill-bundled unit test suites
python -B -m unittest discover -s skills/core/chat-conductor/tests -p "test_*.py" -v
python -B -m unittest discover -s skills/core/patent-gemini-image-studio/scripts -p "test_*.py" -v
python -B -m unittest discover -s skills/library/low-token-work-team/scripts -p "test_*.py" -v
```

---

## Intentional Exclusions & Third-Party Attribution

This repository showcases **strictly Sourodeep Kundu's original, generalizable skills and hooks**. The following are intentionally excluded:

- **Personal / PII / Career Workflows:** `resume`, `cv-forge`, `job-apply-copilot`, `linkedin-copilot`, `linkedin-post-studio`, `whatsapp-job-copilot`, `.local/` history directories, and private runtime configs.
- **Unpublished / Paper-Specific Bindings:** Private manuscript-bound skills and institutional template forms (replaced with the generic `generic_idf.json` schema).
- **Standalone Companion Plugins:** [`q1-research-foundry`](https://github.com/sourodeepkundu2025-hub) (published separately as a standalone v2.0.0 research-to-publication plugin) and [`academic-prose-humanizer`](https://github.com/sourodeepkundu2025-hub/academic-prose-humanizer) (published separately as v3.x).
- **Third-Party / Marketplace Works (Credited, Not Redistributed):** Workflows inspired by or installed alongside upstream community plugins — notably Jesse Vincent's [`superpowers`](https://github.com/obra/superpowers), Google's official Antigravity/Gemini/Chrome/Firebase plugins, Anthropic/OpenAI/NVIDIA community skill packs, Neo4j, n8n, and Zapier — are **not redistributed here**. Install them directly from their official upstream repositories or the Antigravity Marketplace.

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Sourodeep Kundu.
