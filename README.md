# EigenAgent — Deterministic AST-Driven Coding Task Factory

**Track:** Track 1: Coding Task Factory (Innodata AI Hackathon)  
**Author:** Dibyajyoti Sahoo (Team EigenAgent)  
**Target Repository:** [`pallets/click`](https://github.com/pallets/click)  
**Compliance:** Harbor v0.25.x (`task.toml`, `instruction.md`, `environment/Dockerfile`, `solution/solve.sh`, `tests/test.sh`, `tests/test_feature.py`)

---

## Architecture Overview

EigenAgent replaces brittle LLM-guessed diffs with a deterministic, AST-anchored pipeline:

1. **AST Seam Scanner (`factory/seam_scanner.py`):** Parses `pallets/click` source modules (`types.py`, `core.py`, `decorators.py`, `formatting.py`, `parser.py`) via Python's `ast` module and extracts 75 structural seams (classes, methods, arguments, and line ranges) into `validation_logs/ast_seams.json`.
2. **Anti-Leakage Task Generator (`factory/task_generator.py`):** Produces 5 orthogonal, Harbor-compliant feature tasks. Each `instruction.md` is statically audited against forbidden internal symbol tokens and raw code leaks before generation. Each `solution/solve.sh` applies AST-anchored patches resilient to formatting drift.
3. **Dual-Mode 4-Gate Validator (`factory/validator.py` & `factory/mutation_audit.py`):** Automatically executes via `harbor run` (Docker) when Docker is available, or via an isolated local Python sandbox fallback, enforcing:
   - **Gate 1 (NOP Baseline):** Unmodified repository must **FAIL** the new feature tests (`reward = 0.0`).
   - **Gate 2 (Oracle Solution):** Patched repository must **PASS** all new feature tests (`reward = 1.0`).
   - **Gate 3 (Regression Suite):** Patched repository must **PASS** Click's full existing test suite (`2,543` tests per task, `0` regressions).
   - **Gate 4 (Mutation Audit):** Deliberate fault injection into each patched feature must be caught by `test_feature.py` (`reward = 0.0`, mutant killed).

---

## Generated Task Suite & Validation Results

| Task ID | Target Symbol | Difficulty | Anti-Leakage | Gate 1 (NOP) | Gate 2 (Oracle) | Gate 3 (Regression) | Gate 4 (Mutation) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `click-intrange-step` | `click.IntRange` | Medium | PASS | `0.0` (PASS) | `1.0` (PASS) | 2,543 passed | Killed (PASS) |
| `click-option-mutex` | `click.Option` | Hard | PASS | `0.0` (PASS) | `1.0` (PASS) | 2,543 passed | Killed (PASS) |
| `click-choice-aliases` | `click.Choice` | Medium | PASS | `0.0` (PASS) | `1.0` (PASS) | 2,543 passed | Killed (PASS) |
| `click-context-breadcrumb` | `click.Context` | Easy | PASS | `0.0` (PASS) | `1.0` (PASS) | 2,543 passed | Killed (PASS) |
| `click-envvar-prefix-order` | `click.Parameter` | Medium | PASS | `0.0` (PASS) | `1.0` (PASS) | 2,543 passed | Killed (PASS) |

**Aggregate Accuracy:** **100% (5/5 tasks)** across all 4 validation gates (`12,715 / 12,715` regression tests passed, `5 / 5` mutants killed).

---

## Reproducing the Pipeline

```bash
# 1. Extract AST seams from base_click
python factory/seam_scanner.py

# 2. Generate all 5 Harbor v0.25.x task packages + run static anti-leakage checks
python factory/task_generator.py

# 3. Run Gates 1–3 (NOP, Oracle, Regression) — uses Harbor Docker if available, else local isolated sandbox
python factory/validator.py

# 4. Run Gate 4 (Mutation Audit)
python factory/mutation_audit.py