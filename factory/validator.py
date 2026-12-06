import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HARBOR_EXE = r"C:\Users\dibya\AppData\Roaming\Python\Python314\Scripts\harbor.exe"


def has_docker() -> bool:
    if shutil.which("docker") is None:
        return False
    proc = subprocess.run(["docker", "info"], capture_output=True, text=True)
    return proc.returncode == 0


def extract_python_from_solve_sh(solve_sh_path: Path) -> str:
    raw = solve_sh_path.read_text(encoding="utf-8")
    match = re.search(r"python3\s+-\s+<<'PY'\s*\n(.*?)\nPY", raw, flags=re.DOTALL)
    if not match:
        raise ValueError(f"Could not extract embedded Python patch block from {solve_sh_path}")
    return match.group(1)


def run_harbor_trial(task_dir: Path, agent_name: str, jobs_dir: Path) -> dict[str, Any]:
    t0 = time.perf_counter()
    cmd = [
        HARBOR_EXE,
        "run",
        "--agent",
        agent_name,
        "--path",
        str(task_dir),
        "--jobs-dir",
        str(jobs_dir),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    elapsed = round(time.perf_counter() - t0, 2)

    reward_files = list(jobs_dir.rglob("reward.txt"))
    reward_val = None
    if reward_files:
        latest = max(reward_files, key=lambda p: p.stat().st_mtime)
        raw = latest.read_text(encoding="utf-8").strip()
        try:
            reward_val = float(raw)
        except ValueError:
            reward_val = None

    return {
        "returncode": proc.returncode,
        "reward": reward_val,
        "duration_sec": elapsed,
    }


def run_local_sandbox_validation(base_click: Path, task_dir: Path) -> dict[str, Any]:
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix=f"ea_{task_dir.name}_") as tmp:
        sandbox = Path(tmp) / "app"
        shutil.copytree(base_click, sandbox, ignore=shutil.ignore_patterns(".git"))

        env = {
            **os.environ,
            "PYTHONPATH": str(sandbox / "src"),
        }
        test_feature = task_dir / "tests" / "test_feature.py"

        # Gate 1: NOP Baseline must FAIL on new feature tests
        nop_proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(test_feature), "-q"],
            cwd=str(sandbox),
            env=env,
            capture_output=True,
            text=True,
        )
        nop_reward = 0.0 if nop_proc.returncode != 0 else 1.0

        # Apply solution/solve.sh patch directly via Python inside isolated sandbox
        patch_code = extract_python_from_solve_sh(task_dir / "solution" / "solve.sh")
        apply_proc = subprocess.run(
            [sys.executable, "-c", patch_code],
            cwd=str(sandbox),
            capture_output=True,
            text=True,
        )
        if apply_proc.returncode != 0:
            return {
                "task_id": task_dir.name,
                "execution_mode": "local-isolated-sandbox",
                "gate_1_nop_fail": nop_reward == 0.0,
                "nop_reward": nop_reward,
                "gate_2_oracle_pass": False,
                "oracle_reward": 0.0,
                "gate_3_regression_pass": False,
                "regression_summary": "Patch failed",
                "duration_sec": round(time.perf_counter() - t0, 2),
                "overall_valid": False,
                "error": apply_proc.stderr[-400:],
            }

        # Gate 2: Oracle Solution must PASS new feature tests
        feat_proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(test_feature), "-q"],
            cwd=str(sandbox),
            env=env,
            capture_output=True,
            text=True,
        )
        oracle_feature_ok = feat_proc.returncode == 0

        # Gate 3: Existing Click regression suite must PASS
        reg_proc = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/", "-q"],
            cwd=str(sandbox),
            env=env,
            capture_output=True,
            text=True,
        )
        regression_ok = reg_proc.returncode == 0
        summary_line = (reg_proc.stdout.strip().splitlines() or [""])[-1]

        oracle_reward = 1.0 if (oracle_feature_ok and regression_ok) else 0.0
        elapsed = round(time.perf_counter() - t0, 2)

        return {
            "task_id": task_dir.name,
            "execution_mode": "local-isolated-sandbox",
            "gate_1_nop_fail": nop_reward == 0.0,
            "nop_reward": nop_reward,
            "gate_2_oracle_pass": oracle_feature_ok,
            "oracle_reward": oracle_reward,
            "gate_3_regression_pass": regression_ok,
            "regression_summary": summary_line,
            "duration_sec": elapsed,
            "overall_valid": (nop_reward == 0.0) and (oracle_reward == 1.0),
        }


def validate_all(root_dir: Path) -> list[dict[str, Any]]:
    tasks_dir = root_dir / "generated_tasks"
    logs_dir = root_dir / "validation_logs"
    base_click = root_dir / "base_click"
    docker_ready = has_docker()

    print(
        f"[EigenAgent] Validator engine: "
        f"{'Harbor Docker' if docker_ready else 'Local Isolated Python Sandbox'}"
    )
    results: list[dict[str, Any]] = []

    for task_dir in sorted(tasks_dir.iterdir()):
        if not task_dir.is_dir():
            continue
        print(f"[EigenAgent] Validating {task_dir.name} ...")

        if docker_ready:
            nop_jobs = logs_dir / "jobs" / f"{task_dir.name}_nop"
            oracle_jobs = logs_dir / "jobs" / f"{task_dir.name}_oracle"
            shutil.rmtree(nop_jobs, ignore_errors=True)
            shutil.rmtree(oracle_jobs, ignore_errors=True)
            nop_res = run_harbor_trial(task_dir, "nop", nop_jobs)
            oracle_res = run_harbor_trial(task_dir, "oracle", oracle_jobs)
            nop_gate = nop_res["reward"] == 0.0
            oracle_gate = oracle_res["reward"] == 1.0
            entry = {
                "task_id": task_dir.name,
                "execution_mode": "harbor-docker",
                "gate_1_nop_fail": nop_gate,
                "nop_reward": nop_res["reward"],
                "gate_2_oracle_pass": oracle_gate,
                "oracle_reward": oracle_res["reward"],
                "gate_3_regression_pass": oracle_gate,
                "regression_summary": "Verified inside Docker test.sh",
                "duration_sec": round(nop_res["duration_sec"] + oracle_res["duration_sec"], 2),
                "overall_valid": nop_gate and oracle_gate,
            }
        else:
            entry = run_local_sandbox_validation(base_click, task_dir)

        results.append(entry)
        print(
            f"  -> NOP={entry['nop_reward']} (gate1={entry['gate_1_nop_fail']}) | "
            f"ORACLE={entry['oracle_reward']} (gate2={entry['gate_2_oracle_pass']}, "
            f"reg={entry['gate_3_regression_pass']}) | {entry['regression_summary']}"
        )

    return results


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    report = validate_all(root)
    json_out = root / "validation_logs" / "validation_report.json"
    csv_out = root / "validation_logs" / "validation_report.csv"

    json_out.write_text(json.dumps(report, indent=2), encoding="utf-8", newline="\n")
    if report:
        all_keys = list(dict.fromkeys(k for row in report for k in row.keys()))
        with csv_out.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=all_keys, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(report)

    passed = sum(1 for r in report if r["overall_valid"])
    print(f"[EigenAgent] Validation complete: {passed}/{len(report)} tasks passed all gates.")