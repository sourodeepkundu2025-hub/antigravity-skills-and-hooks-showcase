#!/usr/bin/env python3
"""Unit tests for the sanitized PreInvocation auto-routing hooks and routing.toml."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "hooks"))

import auto_route_hook  # noqa: E402
import workflow_policy  # noqa: E402


class AutoRouteHooksTests(unittest.TestCase):
    def test_routing_toml_loads_and_matches_autoresearch(self) -> None:
        route = workflow_policy.classify(
            "Run a bounded autoresearch ablation to optimize latency",
            toml_path=REPO_ROOT / "routing.toml",
        )
        self.assertEqual(route.mode, "autoresearch-loop")
        self.assertIn("autoresearch", route.skills)
        self.assertIn("karpathy-guidelines", route.skills)

    def test_remote_push_to_main_blocked_for_approval(self) -> None:
        route = workflow_policy.classify(
            "git push to main now",
            toml_path=REPO_ROOT / "routing.toml",
        )
        self.assertEqual(route.mode, "blocked-for-approval")
        self.assertIn("no_direct_main_master_push", route.gates)

    def test_preinvocation_hook_deduplicates_same_prompt_and_resolves_skills(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            old_data = os.environ.get("PLUGIN_DATA")
            old_proj = os.environ.get("AUTO_ROUTE_PROJECTS")
            try:
                os.environ["PLUGIN_DATA"] = td
                os.environ["AUTO_ROUTE_PROJECTS"] = str(REPO_ROOT / "projects.example.json")
                payload = {
                    "conversationId": "conv-test-1",
                    "lastUserInput": "Run a security-scan and governance check on example-rust-search",
                }
                first = auto_route_hook.handle_payload(payload)
                self.assertIn("injectSteps", first)
                msg = first["injectSteps"][0]["systemMessage"]["systemMessage"]
                self.assertIn("security-scan", msg)
                self.assertIn("example-rust-search", msg)
                self.assertIn("advisory_only=true", msg)

                second = auto_route_hook.handle_payload(payload)
                self.assertEqual(second, {})
            finally:
                if old_data is None:
                    os.environ.pop("PLUGIN_DATA", None)
                else:
                    os.environ["PLUGIN_DATA"] = old_data
                if old_proj is None:
                    os.environ.pop("AUTO_ROUTE_PROJECTS", None)
                else:
                    os.environ["AUTO_ROUTE_PROJECTS"] = old_proj


if __name__ == "__main__":
    unittest.main(verbosity=2)
