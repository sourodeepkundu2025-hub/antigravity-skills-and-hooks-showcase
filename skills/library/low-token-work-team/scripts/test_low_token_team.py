import json
import hashlib
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from compile_task_card import compile_card
from compare_routes import compare
from low_token_router import classify_prompt
from low_token_router import BUDGET_WINDOW_ID, HARD_LIMIT_USD, OPERATING_USD, RESERVE_USD
from validate_result import validate


ROUTER = SCRIPT_DIR / "low_token_router.py"


class LowTokenTeamTests(unittest.TestCase):
    def fresh_state(self, root: Path, used: float = 0.0):
        source_artifact = root / "billing-export.json"
        source_artifact.write_text(json.dumps({"used_credits": used}), encoding="utf-8")
        reconciliation = root / "reconciliation.json"
        reconciliation.write_text(json.dumps({
            "reconciled_at": datetime.now().astimezone().isoformat(),
            "month": BUDGET_WINDOW_ID,
            "billing_used_credits": used,
            "credits_per_usd": 25,
            "source_reference": "billing-fixture",
            "source_artifact_path": str(source_artifact),
            "source_artifact_sha256": hashlib.sha256(source_artifact.read_bytes()).hexdigest(),
        }), encoding="utf-8")
        return root / "ledger.jsonl", reconciliation

    def run_route(self, root: Path, *args):
        ledger, reconciliation = self.fresh_state(root)
        routed_args = list(args)
        if "--route-manifest-out" not in routed_args:
            routed_args.extend(["--route-manifest-out", str(root / "route-manifest.json")])
        result = subprocess.run([
            sys.executable, str(ROUTER), "--ledger", str(ledger), "--reconciliation", str(reconciliation),
            "route", *routed_args,
        ], text=True, capture_output=True, check=False)
        return result, json.loads(result.stdout)

    def evidence_packet(self, root: Path, text: str = "bounded evidence") -> Path:
        path = root / "evidence.md"
        path.write_text(text, encoding="utf-8")
        return path

    def delta_manifest(self, root: Path, result: str = "no-change") -> Path:
        raw = root / "raw-delta.json"
        raw.write_text('{"items":[]}', encoding="utf-8")
        path = root / "delta-manifest.json"
        path.write_text(json.dumps({
            "connector_success": True,
            "coverage_complete": True,
            "pagination_complete": True,
            "checked_at": datetime.now().astimezone().isoformat(),
            "scope": "project:regulated-workspace/scope",
            "delta_result": result,
            "raw_evidence_locator": "tracker://fixture/raw.json",
            "raw_evidence_path": str(raw),
            "raw_evidence_sha256": hashlib.sha256(raw.read_bytes()).hexdigest(),
        }), encoding="utf-8")
        return path

    def recorded_provenance(self, root: Path, task_id: str, credits: float = 3.0, raw_actual_model: str = "gpt-6.1-sol"):
        result, _ = self.run_route(root, "--prompt", "Analyze the sample-app API architecture", "--source-reference", "repo://sample-app", "--estimated-credits", str(credits), "--actual-model", "gpt-6.1-sol")
        self.assertEqual(0, result.returncode)
        route_path = root / "route-manifest.json"
        route = json.loads(route_path.read_text(encoding="utf-8"))
        completed_at = datetime.now().astimezone().isoformat()
        provider_reference = f"codex://fixture/{task_id}"
        raw_receipt = root / "raw-runtime.json"
        raw_receipt.write_text(json.dumps({
            "schema": "codex-runtime-receipt/v1",
            "run_id": f"run-{task_id}",
            "actual_model": raw_actual_model,
            "reasoning_effort": "medium",
            "completed_at": completed_at,
            "credits": credits,
            "input_tokens": 1200,
            "output_tokens": 200,
            "provider_receipt_reference": provider_reference,
        }), encoding="utf-8")
        run_receipt = root / "run-receipt.json"
        run_receipt.write_text(json.dumps({
            "route_id": route["route_id"],
            "route_manifest_sha256": hashlib.sha256(route_path.read_bytes()).hexdigest(),
            "run_id": f"run-{task_id}",
            "executor_id": "sol61-executor",
            "actual_model": "gpt-6.1-sol", "reasoning_effort": "medium",
            "completed_at": completed_at,
            "credits": credits,
            "input_tokens": 1200,
            "output_tokens": 200,
            "provider_receipt_reference": provider_reference,
            "raw_runtime_receipt_path": str(raw_receipt),
            "raw_runtime_receipt_sha256": hashlib.sha256(raw_receipt.read_bytes()).hexdigest(),
        }), encoding="utf-8")
        provenance = root / "provenance.json"
        recorded = subprocess.run([
            sys.executable, str(ROUTER), "--ledger", str(root / "ledger.jsonl"), "record-run",
            "--task-id", task_id, "--route-manifest", str(route_path), "--run-receipt", str(run_receipt),
            "--provenance-out", str(provenance),
        ], text=True, capture_output=True, check=False)
        return recorded, provenance

    def test_delta_status_is_no_model(self):
        route = classify_prompt("regulated compliance daily status refresh")
        self.assertEqual("delta-sync", route["lane"])
        self.assertEqual("none", route["model"])
        self.assertFalse(route["requires_model_call"])

    def test_research_uses_economy_uplift(self):
        route = classify_prompt("Deep dive research on wound segmentation evidence")
        self.assertEqual("research-patent", route["category"])
        self.assertEqual("standard", route["lane"])
        self.assertEqual("economy-uplift", route["operating_mode"])

    def test_sample_app_research_keeps_engineering_project_profile(self):
        route = classify_prompt("Deep dive research and new technical ideas for sample-app")
        self.assertEqual("engineering", route["category"])
        self.assertEqual("sample-app-service", route["project"])
        self.assertEqual("research", route["task_type"])

    def test_quantum_publication_review_uses_two_deep_terra_reviewers(self):
        route = classify_prompt("Critique my QML quantum results, journal paper, figures, and presentation slides")
        self.assertEqual("quantum-research", route["project"])
        self.assertEqual("quantum-review", route["task_type"])
        self.assertEqual("verified", route["lane"])
        self.assertEqual("gpt-6.1-sol", route["model"])
        self.assertEqual("deep-review", route["output_depth"])
        self.assertEqual([
            "low-token-quantum-results-reviewer",
            "low-token-paper-presentation-critic",
        ], route["agents"])
        self.assertGreaterEqual(route["target_output_tokens"], 4000)
        self.assertEqual("sequential-gap-only", route["review_plan"]["mode"])
        self.assertEqual(2, route["review_plan"]["expected_run_count"])

    def test_quantum_creation_is_not_misrouted_to_deep_review(self):
        route = classify_prompt("Create a presentation explaining my QML results")
        self.assertEqual("quantum-research", route["task_type"])
        self.assertEqual("standard", route["lane"])
        self.assertEqual("gpt-6.1-sol", route["model"])
        self.assertNotEqual("deep-review", route["output_depth"])
        self.assertNotIn("low-token-paper-presentation-critic", route["agents"])

    def test_quantum_frontier_keeps_single_sol_judge(self):
        route = classify_prompt("Review this QML paper", mode="sol-surgical")
        self.assertEqual("frontier", route["lane"])
        self.assertEqual("gpt-6.1-sol", route["model"])
        self.assertEqual(["low-token-frontier-judge"], route["agents"])
        self.assertEqual("frontier-decision", route["output_depth"])

    def test_quantum_deep_review_card_preserves_substantive_coverage(self):
        card = compile_card(
            "Review my Qiskit experiment results, paper, figures, and slide deck",
            "artifact://quantum-package",
            "internal",
            "economy-uplift",
            False,
        )
        self.assertEqual("deep-review", card["output_contract"]["depth"])
        self.assertTrue(card["output_contract"]["thin_summary_prohibited"])
        self.assertGreaterEqual(len(card["output_contract"]["required_sections"]), 12)
        self.assertLessEqual(card["context_budget_tokens"], 5000)
        self.assertTrue(any("quantum advantage" in check for check in card["acceptance_checks"]))

    def test_emergency_budget_envelope_is_exact(self):
        self.assertEqual(100.0, HARD_LIMIT_USD)
        self.assertEqual(85.0, OPERATING_USD)
        self.assertEqual(15.0, RESERVE_USD)
        self.assertEqual(HARD_LIMIT_USD, OPERATING_USD + RESERVE_USD)

    def test_emergency_hard_ceiling_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger, reconciliation = self.fresh_state(root, used=2490)
            result = subprocess.run([
                sys.executable, str(ROUTER), "--ledger", str(ledger), "--reconciliation", str(reconciliation),
                "route", "--prompt", "Deep dive research on evidence",
                "--source-reference", "doi://fixture", "--attest", "search-scope-defined",
                "--estimated-credits", "20", "--actual-model", "gpt-6.1-sol",
                "--route-manifest-out", str(root / "blocked-route.json"),
            ], text=True, capture_output=True, check=False)
            payload = json.loads(result.stdout)
            self.assertEqual(2, result.returncode)
            self.assertFalse(payload["allowed"])
            self.assertTrue(any("hard ceiling" in reason for reason in payload["reasons"]))
            self.assertFalse((root / "blocked-route.json").exists())

    def test_reserve_requires_explicit_approval_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger, reconciliation = self.fresh_state(root, used=2125)
            result = subprocess.run([
                sys.executable, str(ROUTER), "--ledger", str(ledger), "--reconciliation", str(reconciliation),
                "route", "--prompt", "Resolve this critical month-end architecture decision",
                "--source-reference", "repo://fixture", "--estimated-credits", "5", "--risk", "critical",
                "--actual-model", "gpt-6.1-sol", "--reserve-reason", "month-end-decision",
                "--route-manifest-out", str(root / "blocked-reserve-route.json"),
            ], text=True, capture_output=True, check=False)
            payload = json.loads(result.stdout)
            self.assertEqual(2, result.returncode)
            self.assertFalse(payload["reserve_authorized"])
            self.assertTrue(any("reserve-approval" in reason for reason in payload["reasons"]))

    def test_public_month_override_is_not_available(self):
        result = subprocess.run([
            sys.executable, str(ROUTER), "--month", "2099-01", "status",
        ], text=True, capture_output=True, check=False)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("invalid choice", result.stderr)

    def test_sol_surgical_is_one_bounded_frontier_lane(self):
        route = classify_prompt("Resolve this unresolved architecture decision", mode="sol-surgical")
        self.assertEqual("frontier", route["lane"])
        self.assertEqual("sol-surgical", route["operating_mode"])
        self.assertEqual(["low-token-frontier-judge"], route["agents"])

    def test_sol_surgical_blocks_oversized_packet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packet = self.evidence_packet(root, "x" * 21001)
            result, payload = self.run_route(root, "--prompt", "Resolve unresolved architecture decision", "--mode", "sol-surgical", "--source-reference", "repo://fixture", "--estimated-credits", "20", "--risk", "critical", "--context-tokens", "100", "--actual-model", "gpt-6.1-sol", "--evidence-packet", str(packet), "--escalation-evidence", "Sol 6.1/medium verification failed")
            self.assertEqual(2, result.returncode)
            self.assertFalse(payload["allowed"])
            self.assertTrue(any("exceeds 6K" in reason for reason in payload["reasons"]))

    def test_sol_surgical_requires_escalation_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packet = self.evidence_packet(root)
            result, payload = self.run_route(root, "--prompt", "Resolve unresolved architecture decision", "--mode", "sol-surgical", "--source-reference", "repo://fixture", "--estimated-credits", "20", "--actual-model", "gpt-6.1-sol", "--evidence-packet", str(packet))
            self.assertEqual(2, result.returncode)
            self.assertTrue(any("requires failed-check" in reason for reason in payload["reasons"]))

    def test_controlled_deep_research_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, payload = self.run_route(Path(tmp), "--prompt", "Deep dive research on current literature", "--source-reference", "doi://fixture", "--attest", "search-scope-defined", "--data-classification", "controlled", "--fixed-feature", "deep-research", "--estimated-credits", "5", "--actual-model", "gpt-6.1-sol")
            self.assertEqual(2, result.returncode)
            self.assertFalse(payload["allow_web_search"])

    def test_current_literature_infers_web_requirement(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, payload = self.run_route(Path(tmp), "--prompt", "Deep research current literature for sample-app", "--source-reference", "repo://sample-app", "--attest", "search-scope-defined", "--estimated-credits", "5", "--actual-model", "gpt-6.1-sol")
            self.assertEqual(0, result.returncode)
            self.assertTrue(payload["external_search_required"])
            self.assertTrue(payload["allow_web_search"])

    def test_delta_no_change_requires_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, payload = self.run_route(Path(tmp), "--prompt", "regulated compliance delta status", "--source-reference", "tracker://fixture", "--delta-result", "no-change", "--estimated-credits", "0")
            self.assertEqual(2, result.returncode)
            self.assertIn("delta-manifest", " ".join(payload["reasons"]))

    def test_delta_no_change_accepts_valid_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = self.delta_manifest(root)
            result, payload = self.run_route(root, "--prompt", "regulated compliance delta status", "--source-reference", "tracker://fixture", "--delta-result", "no-change", "--delta-manifest", str(manifest), "--estimated-credits", "0")
            self.assertEqual(0, result.returncode)
            self.assertTrue(payload["delta_manifest"]["coverage_complete"])

    def test_model_lane_requires_matching_runtime_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, payload = self.run_route(Path(tmp), "--prompt", "Deep dive research on evidence", "--source-reference", "doi://fixture", "--estimated-credits", "5", "--actual-model", "gpt-5.6-luna")
            self.assertEqual(2, result.returncode)
            self.assertFalse(payload["model_enforced"])

    def test_record_run_binds_route_model_and_raw_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            recorded, provenance = self.recorded_provenance(root, "fixture-1")
            body = json.loads(recorded.stdout)
            self.assertEqual(0, recorded.returncode)
            self.assertTrue(body["pilot_eligible"])
            self.assertTrue(provenance.exists())
            self.assertTrue(json.loads(provenance.read_text(encoding="utf-8"))["pilot_eligible"])

    def test_record_run_rejects_raw_receipt_semantic_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            recorded, provenance = self.recorded_provenance(Path(tmp), "fixture-mismatch", raw_actual_model="gpt-5.6-sol")
            body = json.loads(recorded.stdout)
            self.assertEqual(2, recorded.returncode)
            self.assertFalse(provenance.exists())
            self.assertTrue(any("actual_model" in value for value in body["errors"]))

    def test_deep_review_bundle_requires_and_aggregates_both_roles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger, reconciliation = self.fresh_state(root)
            route_path = root / "deep-route.json"
            prompt = "Review my Qiskit results paper figures and slides"
            routed = subprocess.run([
                sys.executable, str(ROUTER), "--ledger", str(ledger), "--reconciliation", str(reconciliation),
                "route", "--prompt", prompt,
                "--source-reference", "artifact://quantum-package", "--attest", "search-scope-defined",
                "--estimated-credits", "10", "--actual-model", "gpt-6.1-sol",
                "--route-manifest-out", str(route_path),
            ], text=True, capture_output=True, check=False)
            self.assertEqual(0, routed.returncode, routed.stdout)
            route = json.loads(route_path.read_text(encoding="utf-8"))
            primary_result = root / "primary-review.json"
            primary_result.write_text(json.dumps({"result": "primary integrated review"}), encoding="utf-8")
            critic_result = root / "critic-addendum.json"
            critic_result.write_text(json.dumps({"result": "gap-only critic addendum"}), encoding="utf-8")
            primary_hash = hashlib.sha256(primary_result.read_bytes()).hexdigest()
            critic_hash = hashlib.sha256(critic_result.read_bytes()).hexdigest()
            provenances = []
            role_specs = [
                ("low-token-quantum-results-reviewer", "primary-executor", 3000, primary_result, primary_hash, ""),
                ("low-token-paper-presentation-critic", "critic-executor", 600, critic_result, critic_hash, primary_hash),
            ]
            for index, (role, executor, output_tokens, result_artifact, result_hash, reviewed_primary) in enumerate(role_specs, start=1):
                completed_at = datetime.now().astimezone().isoformat()
                raw = root / f"raw-{index}.json"
                raw_body = {
                    "schema": "codex-runtime-receipt/v1", "run_id": f"deep-{index}",
                    "actual_model": "gpt-6.1-sol", "reasoning_effort": "medium", "completed_at": completed_at, "credits": 4,
                    "input_tokens": 1000, "output_tokens": output_tokens,
                    "provider_receipt_reference": f"codex://deep/{index}",
                }
                raw.write_text(json.dumps(raw_body), encoding="utf-8")
                receipt = root / f"receipt-{index}.json"
                receipt.write_text(json.dumps({
                    "route_id": route["route_id"],
                    "route_manifest_sha256": hashlib.sha256(route_path.read_bytes()).hexdigest(),
                    "run_id": f"deep-{index}", "executor_id": executor, "reviewer_role": role,
                    "actual_model": "gpt-6.1-sol", "reasoning_effort": "medium", "completed_at": completed_at, "credits": 4,
                    "input_tokens": 1000, "output_tokens": output_tokens,
                    "provider_receipt_reference": f"codex://deep/{index}",
                    "raw_runtime_receipt_path": str(raw),
                    "raw_runtime_receipt_sha256": hashlib.sha256(raw.read_bytes()).hexdigest(),
                    "result_artifact_path": str(result_artifact),
                    "result_artifact_sha256": result_hash,
                    "reviewed_primary_artifact_sha256": reviewed_primary,
                }), encoding="utf-8")
                provenance = root / f"provenance-{index}.json"
                recorded = subprocess.run([
                    sys.executable, str(ROUTER), "--ledger", str(ledger), "record-run",
                    "--task-id", "deep-review-task", "--route-manifest", str(route_path),
                    "--run-receipt", str(receipt), "--provenance-out", str(provenance),
                ], text=True, capture_output=True, check=False)
                self.assertEqual(0, recorded.returncode, recorded.stdout)
                provenances.append(provenance)
            task_card_body = compile_card(prompt, "artifact://quantum-package", "internal", "economy-uplift", False)
            task_card = root / "task-card.json"
            task_card.write_text(json.dumps(task_card_body), encoding="utf-8")
            final_result_body = {
                "status": "passed",
                "outcome": "Integrated review completed with a major-revision verdict",
                "sources_or_changed_paths": ["artifact://quantum-package"],
                "checks": [{"name": "deep-review-contract", "status": "passed", "evidence": "all required sections and acceptance checks covered", "source": "artifact://quantum-package"}],
                "gaps": [],
                "lane": "verified",
                "task_type": "quantum-review",
                "actual_model": "gpt-6.1-sol", "reasoning_effort": "medium",
                "verdict": "major revision",
                "sections": {name: f"Substantive coverage for {name}" for name in task_card_body["output_contract"]["required_sections"]},
                "findings": [{"severity": "MAJOR", "statement": "Baseline parity requires repair", "source_locator": "artifact://quantum-package#results"}],
                "acceptance_coverage": [
                    {"name": name, "status": "passed", "evidence": f"Checked {name}", "source": "artifact://quantum-package"}
                    for name in task_card_body["acceptance_checks"]
                ],
                "primary_review_source_sha256": primary_hash,
                "critic_addendum_source_sha256": critic_hash,
            }
            final_result = root / "final-result.json"
            final_result.write_text(json.dumps(final_result_body), encoding="utf-8")
            bundle = root / "bundle.json"
            verified = subprocess.run([
                sys.executable, str(ROUTER), "verify-review-bundle", "--route-manifest", str(route_path),
                "--provenance", str(provenances[0]), "--provenance", str(provenances[1]),
                "--task-card", str(task_card), "--final-result", str(final_result),
                "--bundle-out", str(bundle),
            ], text=True, capture_output=True, check=False)
            self.assertEqual(0, verified.returncode, verified.stdout)
            body = json.loads(bundle.read_text(encoding="utf-8"))
            self.assertEqual(8.0, body["aggregate_credits"])
            self.assertEqual(3600, body["aggregate_output_tokens"])
            self.assertEqual(2, len(set(body["executor_ids"])))

    def test_direct_does_not_require_project_source(self):
        route = classify_prompt("What is a REST API?")
        self.assertEqual("direct", route["lane"])
        self.assertFalse(route["source_reference_required"])

    def test_task_compiler_adds_quality_contract(self):
        card = compile_card("Implement a sample-app API fix", "repo://sample-app", "internal", "economy-uplift", False)
        self.assertEqual("engineering", card["route"]["category"])
        self.assertEqual(1, card["execution_contract"]["repair_passes"])
        self.assertTrue(card["acceptance_checks"])
        self.assertLessEqual(card["context_budget_tokens"], 3000)

    def test_task_compiler_blocks_secret_payload(self):
        with self.assertRaises(ValueError):
            compile_card("secret work", "secret://fixture", "secret", "auto", False)

    def test_result_validator_accepts_evidenced_result(self):
        errors = validate({
            "status": "passed",
            "outcome": "Implemented and tested",
            "sources_or_changed_paths": ["repo/file.py"],
            "checks": [{"name": "tests", "status": "passed", "evidence": "12 passed"}],
            "gaps": [],
            "lane": "standard",
            "actual_model": "gpt-6.1-sol", "reasoning_effort": "medium",
        })
        self.assertEqual([], errors)

    def test_result_validator_rejects_false_completion(self):
        errors = validate({
            "status": "passed",
            "outcome": "Done",
            "sources_or_changed_paths": [],
            "checks": [{"name": "tests", "status": "failed", "evidence": "1 failed"}],
            "gaps": ["test failure"],
            "lane": "standard",
            "actual_model": "gpt-6.1-sol", "reasoning_effort": "medium",
        })
        self.assertGreaterEqual(len(errors), 3)

    def test_result_validator_rejects_blank_evidence(self):
        errors = validate({
            "status": "passed",
            "outcome": "Done",
            "sources_or_changed_paths": [""],
            "checks": [{"name": "tests", "status": "passed", "evidence": ""}],
            "gaps": [],
            "lane": "verified",
            "actual_model": "gpt-6.1-sol", "reasoning_effort": "medium",
        })
        self.assertGreaterEqual(len(errors), 3)

    def test_deep_review_validator_rejects_shallow_looks_good_payload(self):
        errors = validate({
            "status": "passed",
            "outcome": "Looks good",
            "sources_or_changed_paths": ["paper.pdf"],
            "checks": [{"name": "review", "status": "passed", "evidence": "read it", "source": "paper.pdf"}],
            "gaps": [],
            "lane": "verified",
            "task_type": "quantum-review",
            "actual_model": "gpt-6.1-sol", "reasoning_effort": "medium",
        })
        self.assertTrue(any("verdict" in error for error in errors))
        self.assertTrue(any("sections" in error for error in errors))
        self.assertTrue(any("findings" in error for error in errors))
        self.assertTrue(any("acceptance_coverage" in error for error in errors))

    def test_route_comparison_promotes_measured_equivalent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = {}
            candidate = {}
            for index in range(3):
                task_id = chr(ord("a") + index)
                task_root = root / task_id
                task_root.mkdir()
                credits = 20 + index
                recorded, provenance = self.recorded_provenance(task_root, task_id, credits)
                self.assertEqual(0, recorded.returncode)
                provenance_hash = hashlib.sha256(provenance.read_bytes()).hexdigest()
                evaluator = task_root / f"evaluator-{task_id}.json"
                evaluator.write_text(json.dumps({"task_id": task_id, "independent_evaluator": "sol61-gate", "executor_provenance_sha256": provenance_hash, "accepted": True}), encoding="utf-8")
                baseline[task_id] = {"project": "sample-app-service", "risk": "consequential", "credits": 100, "rework_credits": 0, "accepted": True, "critical_failures": 0}
                candidate[task_id] = {"project": "sample-app-service", "risk": "consequential", "credits": credits, "rework_credits": 5, "accepted": True, "critical_failures": 0, "evidence_locator": f"evidence://{task_id}", "author": "sol61-executor", "independent_evaluator": "sol61-gate", "executor_provenance_path": str(provenance), "executor_provenance_sha256": provenance_hash, "evaluator_artifact_path": str(evaluator), "evaluator_artifact_sha256": hashlib.sha256(evaluator.read_bytes()).hexdigest()}
            plan = {"id": "pilot-1", "preregistered_at": "2026-08-25T00:00:00+05:30", "task_ids": ["a", "b", "c"], "minimum_per_project_risk_class": 3}
            result = compare(baseline, candidate, plan)
            self.assertEqual("promoted", result["status"])
            self.assertTrue(all(result["promotion_rules"].values()))

    def test_route_comparison_rejects_missing_candidate_task(self):
        baseline = {"a": {"project": "x", "risk": "routine"}}
        candidate = {}
        plan = {"id": "pilot-2", "preregistered_at": "2026-08-25T00:00:00+05:30", "task_ids": ["a"], "minimum_per_project_risk_class": 3}
        with self.assertRaises(ValueError):
            compare(baseline, candidate, plan)

    def test_route_comparison_rejects_string_only_evaluator(self):
        baseline = {}
        candidate = {}
        for task_id in ("a", "b", "c"):
            baseline[task_id] = {"project": "x", "risk": "routine", "credits": 10, "rework_credits": 0, "accepted": True, "critical_failures": 0}
            candidate[task_id] = {"project": "x", "risk": "routine", "credits": 2, "rework_credits": 0, "accepted": True, "critical_failures": 0, "evidence_locator": "evidence://x", "author": "author", "independent_evaluator": "reviewer"}
        plan = {"id": "pilot-3", "preregistered_at": "2026-08-25T00:00:00+05:30", "task_ids": ["a", "b", "c"], "minimum_per_project_risk_class": 3}
        with self.assertRaises(ValueError):
            compare(baseline, candidate, plan)


if __name__ == "__main__":
    unittest.main()
