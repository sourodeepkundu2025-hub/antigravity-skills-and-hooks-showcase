> Current routing receipts: new manifests bind expected_reasoning_effort. Both the run receipt and hashed raw runtime receipt must record matching reasoning_effort (routine Luna/max, substantive Sol 6.1/medium, frontier Sol/max, rare Astra/medium). Missing or mismatched effort fails closed. The current copyable examples below use Sol 6.1/medium; always copy actual values from the runtime receipt.

# Pilot artifact schemas

Use these only for the measured pilot. The router generates the route manifest; do not hand-author it.

## Runtime run receipt

First normalize the exported Codex/provider usage record into this raw receipt schema using a trusted adapter or a reviewed manual export:

```json
{
  "schema": "codex-runtime-receipt/v1",
  "run_id": "provider or Codex run identifier",
  "actual_model": "gpt-6.1-sol",
  "reasoning_effort": "medium",
  "completed_at": "2026-08-25T12:00:00+05:30",
  "credits": 12.5,
  "input_tokens": 4200,
  "output_tokens": 900,
  "provider_receipt_reference": "safe task or usage locator"
}
```

Then create the route-bound run receipt:

```json
{
  "route_id": "copied from route manifest",
  "route_manifest_sha256": "SHA-256 of the complete route manifest file",
  "run_id": "same run identifier as the raw receipt",
  "executor_id": "executor agent and run identifier",
  "actual_model": "gpt-6.1-sol",
  "reasoning_effort": "medium",
  "completed_at": "2026-08-25T12:00:00+05:30",
  "credits": 12.5,
  "input_tokens": 4200,
  "output_tokens": 900,
  "provider_receipt_reference": "safe task or usage locator",
  "raw_runtime_receipt_path": "C:\\absolute\\path\\usage-export.json",
  "raw_runtime_receipt_sha256": "64 hex characters"
}
```

For a deep-review route, add the role and hash-bound output artifact. The critic must also bind the exact primary artifact it reviewed:

```json
{
  "reviewer_role": "low-token-quantum-results-reviewer",
  "result_artifact_path": "C:\\absolute\\path\\primary-review.json",
  "result_artifact_sha256": "64 hex characters",
  "reviewed_primary_artifact_sha256": "empty for primary; primary hash for critic"
}
```

`record-run --provenance-out <new-file>` rejects a wrong route ID, model, timestamp, route-file hash, raw-receipt hash, negative usage, or any semantic mismatch between the normalized raw receipt and the route-bound receipt. It creates a `low-token-run-provenance/v1` artifact with `pilot_eligible: true`; the evaluator accepts this artifact, not a hand-authored executor summary. Local hashing proves artifact linkage and detects later modification; it does not authenticate the provider itself.

`verify-review-bundle` then requires the route manifest, both provenance artifacts, the original task card, and the final result. It validates the deep-result schema, task/route match, distinct executors, exact reviewer roles, critic-to-primary hash binding, final-to-primary/critic hash binding, and aggregate spend.

## regulated-workspace delta manifest

```json
{
  "connector_success": true,
  "coverage_complete": true,
  "pagination_complete": true,
  "checked_at": "2026-08-25T12:00:00+05:30",
  "scope": "project:regulated-workspace/scope",
  "delta_result": "no-change",
  "raw_evidence_locator": "tracker://safe-locator",
  "raw_evidence_path": "C:\\absolute\\path\\raw-delta.json",
  "raw_evidence_sha256": "64 hex characters"
}
```

## Evaluator artifact

```json
{
  "task_id": "pilot-task-001",
  "independent_evaluator": "low-token-quality-gate/run-id",
  "executor_provenance_sha256": "SHA-256 of the record-run provenance file",
  "accepted": true
}
```

The candidate comparison row must carry `executor_provenance_path`, `executor_provenance_sha256`, and the evaluator artifact path/hash. The evaluator identifier must differ from the author, and the evaluator artifact must bind the exact task and executor provenance.
