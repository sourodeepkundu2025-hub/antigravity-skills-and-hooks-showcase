# Runtime Artifact Contracts

These fields are executable gates, not optional prose.

- `qa/untrusted_input_audit.json`: `status=passed`, `instructions_quarantined=true`, `active_content_inventory_complete=true`, `credentials_exposed=false`, and `execution_mode=not_executed` or isolated execution with denied network and no inherited credentials.
- `qa/source_quality_audit.json`: `status=passed`, `unverified_material_sources=0`, `material_sources_without_locator=0`.
- `work/research_gap_ledger.json`: non-empty `gaps`; each has `id`, `evidence_ids`, `counter_evidence_ids`, `boundary`, `persistence_cause`, and `confidence`.
- `work/idea_portfolio.json`: non-empty `ideas`; each has `id`, `gap_ids`, `mechanism`, `technical_effect`, `differentiators`, `counter_evidence_ids`, `experiment_id`, and `kill_criteria`.
- `qa/idea_stress_test.json`: `status=passed`, `open_high_or_critical=0`.
- `plan/validation_blueprint.json`: non-empty `experiments`; each has `id`, `hypothesis_ids`, `baselines`, `metrics`, `seeds`, and `failure_criteria`.
- `work/proof_of_concept_manifest.json`: `status=passed` with non-empty provenance-linked `runs` and `results`, or `status=not_applicable`.
- `qa/research_result_validation.json`: `status=passed`, `unlinked_results=0`, `negative_findings_preserved=true`.
- `qa/research_handoff_audit.json`: `status=passed`, `open_high_or_critical=0`, `material_traceability_coverage=1.0`.
- `work/research_innovation_manifest.json`: conform to `patent_handoff_schema.json`; referenced relative paths must exist and their SHA-256 hashes must match.

The untrusted-input audit, source-quality audit, idea stress test, result validation, handoff audit, and final handoff are non-waivable.
