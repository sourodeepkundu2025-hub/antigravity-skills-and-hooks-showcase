#!/usr/bin/env python3
"""Static HTML review viewer wrapper delegating to skill-creator's generator."""
import subprocess
import sys
from pathlib import Path

SKILL_CREATOR_VIEWER = (
    Path(__file__).resolve().parents[2]
    / "skill-creator"
    / "eval-viewer"
    / "generate_review.py"
)


def main() -> int:
    if not SKILL_CREATOR_VIEWER.exists():
        print(f"[ERROR] Missing shared viewer at {SKILL_CREATOR_VIEWER}", file=sys.stderr)
        return 2
    proc = subprocess.run([sys.executable, str(SKILL_CREATOR_VIEWER), *sys.argv[1:]])
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
