# Live Chrome DevTools Patterns (2026 Production Reference)

Concrete, live-tested patterns verified on Chrome 144+/158 (`chrome://inspect/#remote-debugging` + `chrome-devtools-mcp --autoConnect`) and production 2025–2026 SDUI web apps (LinkedIn, GitHub, Google Scholar, Overleaf, Gmail, Notion, Greenhouse, Workday, Lever).

---

## 1. Live Session Attachment (`--autoConnect`)

Prefer attaching to the user's real, already logged-in Chrome browser over headless automation or credential replay:

1. User enables remote debugging once at `chrome://inspect/#remote-debugging`.
2. MCP server runs `chrome-devtools-mcp --autoConnect` (no password handling, no cookie export, zero bot-browser fingerprint drift).
3. Always discover and target pages explicitly:
   - `list_pages()` -> pick target `pageId` by URL/title.
   - `select_page(pageId=N, bringToFront=false)` -> attach quietly without disrupting user focus.
   - `evaluate_script(pageId=N, waitForStableDom=false, ...)` -> pass `waitForStableDom: false` for all read-only probes so background hydration timers do not stall calls.

---

## 2. Reusable Classic IIFE Modules & Context Overflow Prevention

`evaluate_script` supports two mutually exclusive source inputs (`function` vs `sourcePath`) and two execution modes (`format: "function"` vs `format: "script"`):

- **Classic IIFE recipes via `sourcePath`:**
  ```json
  {
    "pageId": 1,
    "format": "script",
    "sourcePath": "C:/path/to/handler.js",
    "waitForStableDom": false,
    "filePath": "C:/path/to/out/result.json"
  }
  ```
- **Zero ESM syntax:** `format: "script"` evaluates classic JavaScript and rejects top-level `import` / `export`. Wrap every handler in `"use strict";` inside an IIFE `(function () { ... })();`, register reusable helpers idempotently on a scoped `globalThis` namespace (`if (globalThis.__NS__) return;`), and return a JSON-serializable object as the final expression.
- **Passing runtime arguments:** `format: "script"` does **not** accept `args`. Either:
  1. Load the reusable library file once with `format: "script"` + `sourcePath`, then invoke it with `format: "function"` passing parameters, or
  2. Write a self-contained single-shot classic IIFE that reads optional `globalThis.__LCTF_ARGS__` (set via a tiny prior `format: "function"` call) and returns JSON.
- **Prevent LLM context bloat with `filePath`:** Whenever an extraction or snapshot exceeds a few kilobytes (multi-card feeds, full job descriptions, large DOM tables), ALWAYS pass `filePath` so `chrome-devtools-mcp` writes the JSON payload directly to local disk and returns a compact confirmation instead of flooding context tokens.

---

## 3. 3-Tier SDUI-Resilient Selector Strategy

Modern web applications ship Server-Driven UI (SDUI) with hashed CSS class names and mixed legacy + new component subtrees on the exact same page. Never rely on a single brittle CSS class. Combine three tiers and deduplicate cleanly:

1. **Tier 1 — Legacy semantic classes & explicit entity attributes:**
   - e.g. `div.feed-shared-update-v2`, `li.reusable-search__result-container`, `[data-urn^="urn:li:activity:"]`, `[data-chameleon-result-urn]`.
2. **Tier 2 — Modern SDUI / ARIA / test hooks:**
   - e.g. `[data-view-name="feed-full-update"]`, `[data-view-name*="entity-result"]`, `[data-test-id*="commentary"]`, `[role="article"]`, `[role="listitem"]`.
3. **Tier 3 — Class-agnostic anchor-upward clustering:**
   - Query stable canonical link anchors (`a[href*="/feed/update/"]`, `a[href*="/posts/"]`, `a[href*="/pull/"]`, `a[href*="/issues/"]`) not already covered by Tier 1/2 cards.
   - Walk `parentElement` upward, stopping before structural non-card tags (`HTML`, `BODY`, `MAIN`, `UL`, `OL`, `NAV`, `HEADER`, `FOOTER`, `ASIDE`) or whenever the ancestor contains **more than one distinct entity ID/URN** (`collectDistinctUrns(cur).size > 1`).
   - Prefer `LI`, `ARTICLE`, `[role="listitem"]`, or `[role="article"]`, or the tightest container with reasonable bounding height (`40px <= height <= 4000px`).
4. **Nested Wrapper Deduplication & DOM Ordering:**
   - Drop wrapper candidates containing `>= 2` mutually disjoint child candidates (or matching list-wrapper `data-view-name` like `*list`, `*container`, `*section`).
   - Among remaining single-card nested pairs (e.g., `li > div.entity-result`), keep the outer card container so author/header/footer metadata is not clipped.
   - Sort final cards in exact document order with `a.compareDocumentPosition(b)`.

---

## 4. Real 2026 DOM Quirks Caught Live

### 4.1 Clickable Buttons Carrying `aria-hidden="true"`
2026 SDUI feeds routinely attach `aria-hidden="true"` to **visible, clickable controls and inner label spans** (for example, inline `"see more"` toggles or actor titles wrapped in `<span aria-hidden="true">`).
- **DO NOT** filter out interactive targets or visible text purely because `aria-hidden="true"` is set.
- **DO** check computed visual CSS visibility instead:
  ```js
  function isElementVisible(el) {
    if (!el || !el.isConnected) return false;
    const style = window.getComputedStyle(el);
    if (!style) return true;
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") {
      return false;
    }
    if (el.hasAttribute("hidden")) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 || rect.height > 0 || el.getClientRects().length > 0;
  }
  ```

### 4.2 Invisible `0x0` `recaptcha/enterprise/anchor` Telemetry Iframes vs Real CAPTCHAs
Logged-in web apps (LinkedIn, SaaS portals, ATS pages) routinely mount passive background `iframe[src*="/recaptcha/enterprise/anchor"]` or `/recaptcha/api2/anchor` frames sized `0x0` or `< 10x10` px on completely healthy pages.
- **Rule:** Skip `iframe[src*="recaptcha"]` / `iframe[src*="hcaptcha"]` ONLY when `!isElementVisible(match)` OR when `/recaptcha/(enterprise|api2)/anchor` has bounding box `< 10px` in width or height.
- **Always halt immediately (`{ status: "skipped_gate", gate_type, reason }`)** on:
  - Visible reCAPTCHA / hCaptcha / Cloudflare Turnstile (`.cf-turnstile`, `iframe[src*="challenges.cloudflare.com"]`, `iframe[src*="turnstile"]`, `#challenge-running`, `[id*="cf-chl-"]`, `altcha-widget`).
  - Gate URLs (`/checkpoint/challenge`, `/cdn-cgi/challenge-platform`, `/authwall`, `/uas/login`, `accounts.google.com/.../signin`).
  - Authwall forms (`.authwall-join-form`, `form[action*="/uas/login-submit"]`, `form[action*="/checkpoint/"]`).
  - Low-content challenge body text (`visibleText.length < 700` matching `verify you are human`, `just a moment`, `checking your browser`, `sign in to continue`, `security verification`).

### 4.3 Inner Scroll Containers When `window.scrollY === 0`
Many 2026 SPAs lock `html`/`body` to viewport height and scroll content inside an inner `<main id="workspace">`, `.scaffold-finite-scroll`, or `.scaffold-layout__main` element. Calling `window.scrollBy(...)` leaves `window.scrollY === 0` and triggers zero lazy loading.
- **Rule:** Probe candidate scroll containers in priority order before falling back to `document.scrollingElement`:
  ```js
  function detectScrollContainer() {
    const docScroll = document.scrollingElement || document.documentElement || document.body;
    const candidates = [
      document.querySelector("main#workspace"),
      document.querySelector(".scaffold-finite-scroll"),
      document.querySelector(".scaffold-layout__main"),
      document.querySelector("main"),
      docScroll,
    ];
    for (const el of candidates) {
      if (!el) continue;
      if (el === docScroll) return el;
      const oy = window.getComputedStyle(el).overflowY;
      if ((oy === "auto" || oy === "scroll" || oy === "overlay") && el.scrollHeight > el.clientHeight + 50) {
        return el;
      }
    }
    return docScroll;
  }
  ```

### 4.4 Short-Link & Redirect Interstitial Unwrapping (`lnkd.in`)
Social and SaaS apps wrap outbound links in redirectors (`/redir/redirect?url=...`, `/safety/go?url=...`) or shorteners (`https://lnkd.in/...`).
- Strip trailing sentence punctuation (`[),.;:!?]+$`) from bare URLs parsed out of body text.
- Unwrap `?url=` query targets on `/redir/redirect` and `/safety/go` paths when the decoded target starts with `http://` or `https://`.
- Treat `lnkd.in` as an external link rather than an internal site link; resolve interstitial targets only via single-tab controlled inspection or safe server-side resolution (never blind parallel scraping).

### 4.5 React 16–19 / Vue / ARIA Controlled Inputs (`setNativeValue` + `_valueTracker`)
Directly mutating `el.value = "..."` on React or Vue controlled inputs leaves internal framework state stale so the form reverts or submits empty values.
- Use the native prototype setter, reset React's `_valueTracker`, and dispatch bubbling + composed events:
  ```js
  function setNativeValue(el, value) {
    const strVal = value == null ? "" : String(value);
    const prevVal = el.value;
    const proto =
      el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype :
      el instanceof HTMLSelectElement ? HTMLSelectElement.prototype :
      HTMLInputElement.prototype;
    const desc = Object.getOwnPropertyDescriptor(proto, "value");
    if (desc && typeof desc.set === "function") desc.set.call(el, strVal);
    else el.value = strVal;
    if (el._valueTracker && typeof el._valueTracker.setValue === "function") {
      try { el._valueTracker.setValue(prevVal); } catch {}
    }
    el.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    el.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    el.dispatchEvent(new FocusEvent("blur", { bubbles: true }));
  }
  ```
- Apply the same prototype descriptor pattern to `HTMLInputElement.prototype` `"checked"` for checkboxes/radios.
- Always pair preview/draft fills with:
  - `isForbiddenSubmitTarget(el)` blocking `input[type=submit|image|reset]`, default `<button>` inside `<form>`, and any button/link matching `submit|apply now|send application|confirm and send|publish`.
  - Sensitive input exclusion (`password`, `hidden`, `file`, `autocomplete` matching `cc-*`, `*-password`, `one-time-code`).
  - An in-memory undo stack restoring previous values in one click.

### 4.6 Shadow-DOM HUD Isolation (`[data-pos-ignore="1"]`)
Any preview badge, highlight bar, or progress HUD injected into a live page MUST:
1. Mount on a dedicated host container carrying `data-pos-ignore="1"` (e.g., `<div id="personal-os-copilot-hud" data-pos-ignore="1">`).
2. Attach an open Shadow DOM root (`host.attachShadow({ mode: "open" })`) with `:host { all: initial; z-index: 2147483647; }` so host CSS never breaks the HUD and HUD styles never leak onto the host page.
3. Construct all HUD text nodes via `document.createElement` + `textContent` (never `innerHTML` with untrusted page text).
4. Ensure every selector, extractor, and gate detector skips `el.closest('[data-pos-ignore="1"]')`.

### 4.7 Human-Paced Randomized Throttling & Single-Tab Discipline
To behave respectfully inside the user's live session and avoid rate limits or UI thrashing:
- **Scroll cadence:** Randomized `1200–2600 ms` delay between scroll/pagination steps, implemented as interruptible `50 ms` slices so Pause/Stop responds instantaneously.
- **Tab study concurrency:** Strictly `concurrency = 1` when studying detail pages or resolving links sequentially.
- **Bounded termination:** Always enforce `maxScrollCycles` and stop after `N` consecutive zero-growth cycles (no new unique item IDs discovered).
- **Safe inline expansion:** When clicking inline `"see more"` toggles, require strict allow/deny regex matching (allow `see more` / `show more` / `read more`; deny `see less`, `show all`, `view all`, `load more results`, `more actions`) and NEVER click `<a href="https://...">` navigating anchors.
