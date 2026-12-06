import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = {
    "click-intrange-step": (
        "src/click/types.py",
        "if (rv - anchor) % self.step != 0:",
        "if False:",
    ),
   "click-option-mutex": (
        "src/click/core.py",
        "if getattr(self, 'mutually_exclusive', ()) and self.name is not None:",
        "if False:  # MUTATED",
    ),
    "click-choice-aliases": (
        "src/click/types.py",
        "return self.aliases[alias_key]",
        "return choice  # MUTATED",
    ),
    "click-context-breadcrumb": (
        "src/click/core.py",
        "return sep.join(chain)",
        "return 'MUTATED'",
    ),
    "click-envvar-prefix-order": (
        "src/click/core.py",
        "for prefix in ctx.envvar_prefixes:",
        "for prefix in ():  # MUTATED",
    ),
}


def extract_python(solve_sh: Path) -> str:
    raw = solve_sh.read_text(encoding="utf-8")
    m = re.search(r"python3\s+-\s+<<'PY'\s*\n(.*?)\nPY", raw, flags=re.DOTALL)
    if not m:
        raise ValueError(f"Could not extract Python block from {solve_sh}")
    return m.group(1)


def run_mutation_audit(root: Path) -> list[dict]:
    base_click = root / "base_click"
    tasks_dir = root / "generated_tasks"
    results = []

    for task_id, (rel_file, target, replacement) in MUTATIONS.items():
        task_dir = tasks_dir / task_id
        with tempfile.TemporaryDirectory(prefix=f"ea_mut_{task_id}_") as tmp:
            sandbox = Path(tmp) / "app"
            shutil.copytree(base_click, sandbox, ignore=shutil.ignore_patterns(".git"))

            # Apply oracle patch
            patch_code = extract_python(task_dir / "solution" / "solve.sh")
            subprocess.run([sys.executable, "-c", patch_code], cwd=str(sandbox), check=True)

            # Inject deliberate mutation into patched code
            mod_path = sandbox / rel_file
            text = mod_path.read_text(encoding="utf-8")
            if target not in text:
                raise AssertionError(f"Mutation target not found in {task_id}: {target}")
            mod_path.write_text(text.replace(target, replacement, 1), encoding="utf-8", newline="\n")

            # Run feature tests — MUST FAIL (mutant killed)
            env = {**os.environ, "PYTHONPATH": str(sandbox / "src")}
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", str(task_dir / "tests" / "test_feature.py"), "-q"],
                cwd=str(sandbox),
                env=env,
                capture_output=True,
                text=True,
            )
            killed = proc.returncode != 0
            results.append({
                "task_id": task_id,
                "mutated_file": rel_file,
                "mutant_killed": killed,
                "gate_4_reward": 0.0 if killed else 1.0,
            })
            print(f"[EigenAgent] Mutation {task_id} -> mutant_killed={killed} (reward={0.0 if killed else 1.0})")

    return results


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    report = run_mutation_audit(root)
    out = root / "validation_logs" / "mutation_report.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8", newline="\n")
    killed_count = sum(1 for r in report if r["mutant_killed"])
    print(f"[EigenAgent] Gate 4 Mutation Audit complete: {killed_count}/{len(report)} mutants killed (100% if 5/5).")