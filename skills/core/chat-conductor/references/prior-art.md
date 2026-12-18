# Verified Prior Art & Scope Ledger (Snapshot: 2026-11-27)

Live GitHub inspection informed this original local implementation. No upstream code was copied.

| Source | License | Verified Pattern Studied | Decision for Milestone 1 |
|---|---|---|---|
| `anthropics/skills` (`skills/skill-creator`) | Apache-2.0 | `SKILL.md` + `agents/{grader,comparator,analyzer}.md` + `scripts/` + `eval-viewer/` + parallel `with_skill` vs baseline A/B + held-out trigger tuning | **Adopted architecturally** via local `skill-creator` + `chat-conductor` eval harness |
| `vl3c/ChatPeek` | MIT | Pure-HTTP Tier 1 public share parsing (`chatgpt.com/share`, `claude.ai/share`) | **Deferred to Milestone 2** (Milestone 1 focuses exclusively on Antigravity conversations) |
| `Dicklesworthstone/chat_shared_conversation_to_file` | MIT + OpenAI/Anthropic Rider | Multi-platform share-link Markdown conversion | **Study only; do not copy code** (license rider); deferred |
| `YosefHayim/ai-browser-bridge` | MIT | Live signed-in Chrome CDP bridge + documented DOM selector brittleness & approximate token limits | **Deferred to Milestone 2** (reuse existing `browser` / `chrome-devtools-mcp` when web chats are added) |
| `NousResearch/hermes-agent-self-evolution` | MIT | Trace-driven GEPA reflective prompt evolution | **Reference only** (bounded manual eval loop preferred over autonomous background mutation) |
| `linshenkx/prompt-optimizer` | AGPL-3.0 | Prompt comparison / MCP / skill packaging pattern | **Do not copy code** (copyleft) |
| `meta-prompting/meta-prompting` | MIT | Structural/functor/monad meta-prompting (Zhang et al., ICLR 2024; distinct from conductor/fresh-expert loops) | **Reference only** |
| Local `prompt-workbench` | Local | Offline bounded JSON state machine, atomic writes, `--preserve` literals, raw-prompt contract | **Reused design pattern & direct interop** |
