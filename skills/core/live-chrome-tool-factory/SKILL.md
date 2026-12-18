---
name: live-chrome-tool-factory
description: >-
  Wrap logged-in web apps via live Chrome DevTools MCP into schema-validated,
  risk-tiered tools behind a compact Meta-Tool Action Registry. Use when
  building browser recipes or site MCP tools; never for simple web searches or
  CAPTCHA bypass.
---

# Live Chrome Tool Factory

Turn any live logged-in web application (LinkedIn, GitHub, Google Scholar, Overleaf, Gmail, Notion, Greenhouse, Workday, Lever) into controllable, schema-validated, risk-tiered tools using `personal-core-chrome-devtools` (`chrome-devtools-mcp --autoConnect`) and safe Isolated-World JavaScript recipes.

## Two-Layer Architecture

```text
+-----------------------------------------------------------------------------+
| LAYER 1: live-chrome-tool-factory (Reusable Platform Skill)                 |
|  - Live Chrome attach: chrome-devtools-mcp --autoConnect (Chrome 144+/158)  |
|  - Classic IIFE DOM recipes + 3-tier SDUI-resilient selectors + gate check  |
|  - Governance CLI: scripts/chrome_tool_factory.py (scaffold/validate/list)  |
+--------------------------------------+--------------------------------------+
                                       | emits validated spec.json + handler.js
                                       v
+-----------------------------------------------------------------------------+
| LAYER 2: Site Product MCPs (e.g., linkedin-copilot, github-ops, ats-assist) |
|  Exposes 100+ governed actions behind 5 compact Meta-Tools (no token bloat) |
|   1. action_catalog_search    - Discover actions by intent/pack/risk tier   |
|   2. action_catalog_describe  - Load exact input_schema + safety invariants |
|   3. action_catalog_run       - Enforce host/risk policy & run recipe       |
|   4. tool_creator_build       - Scaffold + security-validate new actions    |
|   5. tool_creator_manage      - Enable, pause, audit, or retire actions     |
+-----------------------------------------------------------------------------+
```

## Prerequisites

- Enable remote debugging in the active logged-in Chrome profile via `chrome://inspect/#remote-debugging` (Chrome 144+/158 `--autoConnect` mode — reuses the user's real session without touching cookies or credentials).
- Ensure `personal-core_personal-core-chrome-devtools` MCP tools (`list_pages`, `select_page`, `take_snapshot`, `evaluate_script`) are reachable.

## End-to-End Tool Authoring Workflow

### Step 1: Attach to the Live Target Tab
1. Call `list_pages` via `personal-core_personal-core-chrome-devtools` to enumerate open tabs and locate the target `pageId`.
2. Call `select_page(pageId=<id>, bringToFront=false)` to bind context without stealing window focus (use `bringToFront=true` only when visual debugging or layout rendering requires focus).

### Step 2: Inspect the Live DOM Safely
1. Prefer `take_snapshot(pageId=<id>)` for quick accessibility tree discovery and `evaluate_script(pageId=<id>, waitForStableDom=false, ...)` for read-only DOM probes.
2. For reusable recipes, pass `format="script"` and `sourcePath="<abs-path-to-handler.js>"` (classic IIFE, zero ESM `import`/`export`).
3. For large DOM dumps or multi-card harvests, always pass `filePath="<local-json-path>"` so payloads stream to disk instead of overflowing the LLM context window.
4. Apply the 2026 live DOM resilience patterns in [references/chrome_devtools_patterns.md](./references/chrome_devtools_patterns.md) (3-tier SDUI selectors, visual CSS checks instead of `aria-hidden`, inner scroll container detection, passive `0x0` reCAPTCHA anchor filtering, Shadow-DOM `[data-pos-ignore="1"]` isolation).

### Step 3: Classify Execution Mode & Risk Tier
Choose the lowest-privilege `risk_tier` and cleanest `execution_mode` defined in [references/action_manifest_schema.md](./references/action_manifest_schema.md):

| Risk Tier | Permitted Behavior | Mandatory Controls |
| :--- | :--- | :--- |
| `read` | Non-mutating DOM extraction, link unwrapping, form schema inspection, bounded pagination | `waitForStableDom: false`, `detectGate()` first, human-paced throttling, zero DOM writes |
| `preview` | Non-destructive highlights, Shadow-DOM HUD overlays, reversible draft form fills | Undo stack, `isForbiddenSubmitTarget()`, never overwrites user text by default, zero submission |
| `write_hitl` | Explicit user-approved local draft mutations or staged UI actions | Dry-run diff preview, `hitl_confirmation_required: true`, explicit human confirmation token, still blocks final Submit/Send/Apply |

Supported `execution_mode` values: `chrome_devtools_recipe` (browser IIFE), `local_pipeline` (declarative composition of verified actions/transforms), `local_python` (offline post-processor), `bridge_queue` (loopback-only queue handoff).

### Step 4: Scaffold & Security-Validate the Tool
Use [scripts/chrome_tool_factory.py](./scripts/chrome_tool_factory.py) to generate a compliant tool bundle (`spec.json`, classic IIFE `handler.js`, `test_fixture.html`) and enforce static security + `node --check` syntax validation:

```powershell
# 1. Scaffold a Chrome DevTools recipe tool
python ${PLUGIN_ROOT}\skills\live-chrome-tool-factory\scripts\chrome_tool_factory.py scaffold `
  --out-dir <registry-dir>/<tool-id> `
  --tool-id linkedin.saved-posts.extract `
  --site www.linkedin.com `
  --pack linkedin `
  --risk-tier read `
  --title "Extract LinkedIn Saved Posts" `
  --description "Extract saved post cards using 3-tier SDUI selectors with gate halt." `
  --url-pattern "https://www.linkedin.com/my-items/saved-posts/*"

# 2. Scaffold a declarative local pipeline (no JS handler required)
python ${PLUGIN_ROOT}\skills\live-chrome-tool-factory\scripts\chrome_tool_factory.py scaffold `
  --out-dir <registry-dir>/linkedin.saved-posts.dedupe `
  --tool-id linkedin.saved-posts.dedupe `
  --site www.linkedin.com `
  --pack linkedin `
  --risk-tier read `
  --execution-mode local_pipeline `
  --title "Deduplicate Saved Posts" `
  --description "Normalize and deduplicate extracted saved post items locally."

# 3. Validate manifest schema, security guardrails, and JS syntax (node --check)
python ${PLUGIN_ROOT}\skills\live-chrome-tool-factory\scripts\chrome_tool_factory.py validate `
  <registry-dir>/<tool-id> --json

# 4. List all registered tools in a registry directory
python ${PLUGIN_ROOT}\skills\live-chrome-tool-factory\scripts\chrome_tool_factory.py list `
  --registry-dir <registry-dir> --format markdown
```

### Step 5: Test Against Mock & Live DOM
1. Verify deterministic behavior against the generated `test_fixture.html` (confirming extraction accuracy, `[data-pos-ignore="1"]` HUD exclusion, and zero false-positive gate trips on passive `0x0` telemetry iframes).
2. Run a read-only dry run on the attached live Chrome tab via `evaluate_script(pageId=<id>, format="script", sourcePath=".../handler.js", waitForStableDom=false)`.
3. Confirm `detectGate()` returns `{ gated: true, gate_type, reason }` and halts immediately when tested against an authwall or challenge fixture.

### Step 6: Register in the Layer 2 Product MCP Catalog
1. Place the validated tool directory inside the target product MCP's action registry directory.
2. Confirm `list --registry-dir <dir> --validate` reports clean pass status.
3. Expose the tool exclusively through the product MCP's 5 compact meta-tools (`action_catalog_search` -> `action_catalog_describe` -> `action_catalog_run`) rather than bloating the top-level MCP tool schema list.

## Strict Non-Negotiable Safety Guardrails

Every generated and registered tool MUST obey all six invariants — `chrome_tool_factory.py validate` rejects any violation:

1. **Zero Gate / CAPTCHA Bypass:** NEVER click through, wait out, solve, or defeat CAPTCHAs, Cloudflare Turnstile, hCaptcha, reCAPTCHA, Altcha, proof-of-work challenges, or login authwalls. Always run `detectGate()` first and return `{ status: "skipped_gate", gate_type, reason }` cleanly.
2. **Zero Cookie Access:** NEVER read, write, or export `document.cookie`, `chrome.cookies`, or `cookieStore`. Rely strictly on the user's already-authenticated Chrome tab.
3. **Zero Final Auto-Submission:** NEVER call `.submit()`, `.requestSubmit()`, dispatch synthetic `submit` events, or auto-click final Submit / Send / Apply / Publish / Confirm buttons. Draft fills and previews always stop short of submission so the human performs the final click.
4. **Zero Bulk Social Engagement:** NEVER automate bulk likes, follows, connection requests, endorsements, comments, reposts, or mass DMs (`auto_like`, `mass_connect`, `bulk_dm`, etc.).
5. **Zero Unsafe DOM / Code Execution:** NEVER assign untrusted page text to `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or `document.write()` (build UI via `textContent` and DOM nodes inside Shadow DOM). NEVER invoke JS `eval()`, `new Function()`, string timers, or Python `eval()`/`exec()`.
6. **Zero Unauthorized Remote Exfiltration:** NEVER call `fetch()`, `XMLHttpRequest`, `sendBeacon()`, or `WebSocket` toward external non-loopback hosts, and never hardcode tokens, PATs, or secrets in specs or handlers.

## Supporting References & Tooling

- [references/chrome_devtools_patterns.md](./references/chrome_devtools_patterns.md) — Live-tested 2026 Chrome 144+/158 DevTools `--autoConnect`, SDUI 3-tier selectors, DOM quirks, React/Vue value setters, Shadow-DOM HUD, and human-paced throttling patterns.
- [references/action_manifest_schema.md](./references/action_manifest_schema.md) — Canonical Action Manifest JSON Schema, risk-tier policy matrix, and the 5-Meta-Tool Action Registry pattern.
- [scripts/chrome_tool_factory.py](./scripts/chrome_tool_factory.py) — Stdlib-only CLI for `scaffold`, `validate` (security + schema + `node --check`), and `list`.
- [scripts/test_chrome_tool_factory.py](./scripts/test_chrome_tool_factory.py) — Pytest regression suite verifying clean scaffolding, every blocked security pattern, syntax checks, and registry listing.
