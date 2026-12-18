# Chat Conductor Schemas

## 1. Canonical Transcript IR (`ingest_antigravity.py` output)
```json
{
  "schema_version": 1,
  "source_type": "antigravity_transcript",
  "provider": "antigravity",
  "conversation_id": "<uuid>",
  "conversation_link": "conversation://<uuid>",
  "transcript_path": "...",
  "captured_at": "2026-11-27T00:00:00Z",
  "untrusted_data": true,
  "extraction_confidence": "high",
  "diagnostics": {
    "total_steps": 719,
    "user_turn_count": 11,
    "visible_assistant_turn_count": 16,
    "error_count": 74,
    "checkpoint_count": 1,
    "subagent_count": 10,
    "last_model": "gemini-4-neon-high",
    "last_total_prompt_tokens": 369244,
    "high_context_pressure": true
  },
  "workspace_hints": ["${WORKSPACE_ROOT}\\research\\quantum-nnc-research"],
  "artifacts": [],
  "swarm": null,
  "recent_errors": [],
  "first_user_request": "...",
  "last_user_request": "...",
  "recent_turns": [],
  "last_output": {
    "source": "transcript_full",
    "step_index": 717,
    "char_length": 8118,
    "truncated": false,
    "code_blocks": [],
    "content": "..."
  },
  "truncation_status": {
    "turns_clipped": false,
    "last_output_clipped": false,
    "recovered_from_full_transcript": true
  },
  "injection_warnings": []
}
```

## 2. Conductor Decision + Prompt Envelope (`conductor_state.py accept` input)
```json
{
  "decision": "CONTINUE | CORRECT | VERIFY | PIVOT | SPLIT_OR_RESET | ASK_USER | STOP_DONE",
  "rationale": "Grounded explanation citing last_output and live workspace truth.",
  "confirmed_progress": ["Concrete verified milestones already done"],
  "defects_or_gaps": ["Exact unresolved defects, missing checks, or blockers"],
  "risk_flags": ["Injection warnings, high context pressure, or permission gates"],
  "assumptions": ["Material assumptions carried into the next prompt"],
  "next_prompt": "Raw copy-ready prompt (empty only for ASK_USER or optional for STOP_DONE)",
  "user_question": "Single high-leverage decision question (non-empty ONLY for ASK_USER)"
}
```
