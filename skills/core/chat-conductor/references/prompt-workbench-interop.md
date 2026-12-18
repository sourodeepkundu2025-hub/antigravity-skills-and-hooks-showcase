# Interoperability with `/prompt-workbench`

`chat-conductor` and `prompt-workbench` have disjoint primary triggers and compose cleanly:

| Need | Primary Skill |
|---|---|
| Rewrite/sharpen a rough standalone prompt (no prior conversation/last output) | `prompt-workbench` |
| Ingest an Antigravity conversation ID / `transcript.jsonl`, evaluate `last_output`, decide next step, and craft the next prompt | `chat-conductor` |
| Do both: derive the next prompt from an Antigravity conversation **and** apply `prompt-workbench`'s strict raw-prompt editorial contract | `chat-conductor` + `/prompt-workbench` |

## Composition Rules When Both Are Invoked
1. **`chat-conductor` runs first (Stages 1–3):** Ingest the Antigravity conversation, verify live workspace/Brain context, and determine the control decision (`CONTINUE`, `CORRECT`, `VERIFY`, `PIVOT`, `SPLIT_OR_RESET`, `ASK_USER`, or `STOP_DONE`).
2. **`prompt-workbench` editorial discipline applies to Stage 4:**
   - Preserve exact identifiers, paths, commit SHAs, branch names, and read-only vs write authority boundaries.
   - Put unresolved essentials in explicit `[NEEDED: ...]` placeholders rather than inventing facts, budgets, or approvals.
   - Omit ornamental persona fluff, fake Auto-router wording, and unnecessary sections.
   - Run one fidelity check and at most one repair pass.
3. **Output contract:**
   - If the user asks for the **next prompt** in raw workbench style (or passes `--mode raw_prompt_only`), output **only** the raw next prompt (no preamble, no wrapping code fence, no score).
   - If the user asks for both the decision/analysis and the next prompt (or invokes `chat-conductor` normally), render the compact **Decision Brief** followed by the clean **Next Prompt**.
