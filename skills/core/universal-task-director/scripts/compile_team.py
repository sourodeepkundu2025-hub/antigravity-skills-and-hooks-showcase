#!/usr/bin/env python3
"""Propose only the roles justified by canonical intent/risk routing; no dispatch."""
import argparse
import json
import os
import sys
from pathlib import Path

# Prefer personal-core/hooks/workflow_policy.py; fall back to CODEX_HOME/tools.
_CORE_HOOKS = Path(__file__).resolve().parents[3] / "hooks"
_CODEX_TOOLS = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "tools"
if (_CORE_HOOKS / "workflow_policy.py").is_file():
    sys.path.insert(0, str(_CORE_HOOKS))
else:
    sys.path.insert(0, str(_CODEX_TOOLS))
from workflow_policy import Context, classify as classify_policy


def compile_team(prompt, context=None):
    route = classify_policy(prompt, context)
    return {"profiles": [route.primary_workflow], "proposed_roles": route.agents,
            "interaction_mode": route.mode, "project": route.project,
            "intent": route.intent, "risk": route.risk, "gates": route.gates,
            "policy_version": route.policy_version, "advisory_only": True,
            "note": "Optional role proposal, not dispatch or external-write authorization."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--project")
    parser.add_argument("--risk", default="routine", choices=["routine", "consequential", "regulated", "critical"])
    parser.add_argument("--scope", default="bounded")
    args = parser.parse_args()
    print(json.dumps(compile_team(args.prompt, Context(project=args.project, risk=args.risk, scope=args.scope)), indent=2))


if __name__ == "__main__":
    main()
