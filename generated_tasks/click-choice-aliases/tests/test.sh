#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
cd /app

# 1. Regression gate: if any existing Click test fails, reward is 0.0
if ! pytest tests/ -q; then
    echo "0.0" > /logs/verifier/reward.txt
    exit 1
fi

# 2. Feature gate: compute exact fraction of passing feature tests
python3 - <<'PY'
import re, subprocess, sys
from pathlib import Path

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "/tests/test_feature.py", "-v"],
    capture_output=True,
    text=True,
)
out = proc.stdout + "\n" + proc.stderr
passed = len(re.findall(r" PASSED\b", out))
failed = len(re.findall(r" (?:FAILED|ERROR)\b", out))
total = passed + failed
reward = (passed / total) if total > 0 else 0.0
Path("/logs/verifier/reward.txt").write_text(f"{reward:.4f}\n", encoding="utf-8")
sys.exit(0 if reward == 1.0 else 1)
PY
