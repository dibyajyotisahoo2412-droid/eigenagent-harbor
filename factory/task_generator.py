import json
import re
from pathlib import Path
from typing import Any
from pydantic import BaseModel


class TaskBlueprint(BaseModel):
    task_id: str
    category: str
    difficulty: str
    difficulty_explanation: str
    target_module: str
    target_symbol: str
    tags: list[str]
    forbidden_leak_tokens: list[str]
    instruction_md: str
    solve_sh: str
    test_feature_py: str


def validate_no_leakage(bp: TaskBlueprint) -> None:
    lower_inst = bp.instruction_md.lower()
    for token in bp.forbidden_leak_tokens:
        if re.search(rf"\b{re.escape(token.lower())}\b", lower_inst):
            raise ValueError(
                f"Anti-leakage check failed for {bp.task_id}: forbidden token '{token}' found in instruction.md"
            )
    if "def " in bp.instruction_md or "assert " in bp.instruction_md:
        raise ValueError(f"Anti-leakage check failed for {bp.task_id}: raw code block leak detected")


TASK_BLUEPRINTS: list[TaskBlueprint] = [
    TaskBlueprint(
        task_id="click-intrange-step",
        category="feature-development",
        difficulty="medium",
        difficulty_explanation="Extend IntRange parameter type with step divisibility validation and descriptive BadParameter error messaging.",
        target_module="src/click/types.py",
        target_symbol="IntRange",
        tags=["python", "click", "types", "validation"],
        forbidden_leak_tokens=["_number_range_base", "convert", "self.fail"],
        instruction_md="""# Feature Request: Step Validation Support in `click.IntRange`

## Context
`click.IntRange` currently validates lower (`min`) and upper (`max`) bounds for integer CLI options and arguments, with optional open-bound semantics (`min_open`, `max_open`). Many CLI tools also require integers to align with a fixed increment step (e.g., batch sizes divisible by 8, or port offsets starting at 8000 in increments of 10).

## Requirements
1. Update `click.IntRange.__init__` so it accepts an optional keyword/positional parameter `step: int | None = None` (default `None`).
2. Validate `step` at initialization time: if `step is not None` and `step <= 0`, raise `ValueError("step must be a positive integer")`.
3. During value conversion/validation:
   - First preserve all existing `min`, `max`, `min_open`, `max_open`, and `clamp` behavior.
   - If `step is not None`, determine the anchor offset: use `self.min` if `self.min is not None`, otherwise `0`.
   - Check that `(value - anchor) % self.step == 0`.
   - If the value does not satisfy the step constraint, fail validation using Click's standard parameter error mechanism with a clear message mentioning the required step size (e.g., `is not a valid step of {step}`).
4. Do not break any existing `IntRange` or `FloatRange` behavior.
""",
        solve_sh=r"""#!/bin/bash
set -euo pipefail
cd /app

python3 - <<'PY'
import ast
from pathlib import Path

path = Path("src/click/types.py")
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
tree = ast.parse("".join(lines))

target_cls = next(
    n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "IntRange"
)
clamp_fn = next(
    m for m in target_cls.body if isinstance(m, ast.FunctionDef) and m.name == "_clamp"
)

added_methods = [
    "\n",
    "    def __init__(\n",
    "        self,\n",
    "        min: int | None = None,\n",
    "        max: int | None = None,\n",
    "        min_open: bool = False,\n",
    "        max_open: bool = False,\n",
    "        clamp: bool = False,\n",
    "        step: int | None = None,\n",
    "    ) -> None:\n",
    "        if step is not None and step <= 0:\n",
    "            raise ValueError('step must be a positive integer')\n",
    "        self.step = step\n",
    "        super().__init__(\n",
    "            min=min, max=max, min_open=min_open, max_open=max_open, clamp=clamp\n",
    "        )\n",
    "\n",
    "    def convert(\n",
    "        self,\n",
    "        value: t.Any,\n",
    "        param: Parameter | None,\n",
    "        ctx: Context | None,\n",
    "    ) -> t.Any:\n",
    "        rv = super().convert(value, param, ctx)\n",
    "        if self.step is not None and rv is not None:\n",
    "            anchor = self.min if self.min is not None else 0\n",
    "            if (rv - anchor) % self.step != 0:\n",
    "                self.fail(\n",
    "                    f'{rv} is not a valid step of {self.step} from {anchor}.',\n",
    "                    param,\n",
    "                    ctx,\n",
    "                )\n",
    "        return rv\n",
]

lines[clamp_fn.end_lineno : clamp_fn.end_lineno] = added_methods
path.write_text("".join(lines), encoding="utf-8", newline="\n")
PY
""",
        test_feature_py="""import pytest
import click
from click.testing import CliRunner


def test_intrange_step_without_min():
    runner = CliRunner()

    @click.command()
    @click.option("--workers", type=click.IntRange(step=4))
    def cli(workers):
        click.echo(f"workers={workers}")

    ok = runner.invoke(cli, ["--workers", "12"])
    assert ok.exit_code == 0
    assert "workers=12" in ok.output

    bad = runner.invoke(cli, ["--workers", "10"])
    assert bad.exit_code == 2
    assert "step of 4" in bad.output


def test_intrange_step_with_min_anchor():
    runner = CliRunner()

    @click.command()
    @click.option("--port", type=click.IntRange(min=8000, max=8050, step=10))
    def cli(port):
        click.echo(f"port={port}")

    assert runner.invoke(cli, ["--port", "8030"]).exit_code == 0
    bad = runner.invoke(cli, ["--port", "8025"])
    assert bad.exit_code == 2
    assert "step of 10" in bad.output


def test_intrange_invalid_step_raises():
    with pytest.raises(ValueError, match="positive integer"):
        click.IntRange(min=0, max=10, step=0)
    with pytest.raises(ValueError, match="positive integer"):
        click.IntRange(min=0, max=10, step=-2)
""",
    ),
    TaskBlueprint(
        task_id="click-option-mutex",
        category="feature-development",
        difficulty="hard",
        difficulty_explanation="Implement mutually_exclusive parameter group validation on click.Option during command invocation.",
        target_module="src/click/core.py",
        target_symbol="Option",
        tags=["python", "click", "options", "cli-validation"],
        forbidden_leak_tokens=["process_value", "ParameterSource"],
        instruction_md="""# Feature Request: Mutually Exclusive Option Groups in `click.Option`

## Context
When building complex command-line interfaces, certain options cannot be used together in the same invocation (for example, `--json` and `--yaml` output format flags, or `--local` and `--remote` execution modes). Currently, Click developers must manually write mutual-exclusion checks inside every command body.

## Requirements
1. Extend `click.Option.__init__` (and support passing it through `@click.option(...)`) to accept an optional parameter `mutually_exclusive: cabc.Sequence[str] | None = None`.
2. Store the configured sequence of conflicting parameter names (matching Click's internal parameter names, e.g., `"json_output"` for `--json-output`) on the `Option` instance.
3. During option parsing/resolution on a `Context`:
   - Only treat an option as explicitly provided by the user if its value came from the command line, environment variable, or prompt (do **not** trigger false conflicts merely because another option has a static `default` value!).
   - If the current option was explicitly provided and at least one parameter named in `mutually_exclusive` was also explicitly provided in the same context, raise a `click.UsageError` clearly identifying both conflicting options.
4. Preserve all existing `Option` flags, defaults, `is_flag`, `multiple`, and `required` behaviors.
""",
        solve_sh=r"""#!/bin/bash
set -euo pipefail
cd /app

python3 - <<'PY'
import ast
from pathlib import Path

path = Path("src/click/core.py")
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
tree = ast.parse("".join(lines))

opt_cls = next(
    n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Option"
)
init_fn = next(
    m for m in opt_cls.body if isinstance(m, ast.FunctionDef) and m.name == "__init__"
)
pv_fn = next(
    m for m in opt_cls.body if isinstance(m, ast.FunctionDef) and m.name == "process_value"
)

# Patch 1 (bottom-up): Enforce mutually_exclusive inside Option.process_value
pv_lines = lines[pv_fn.lineno - 1 : pv_fn.end_lineno]
ret_idx = next(
    i for i in range(len(pv_lines) - 1, -1, -1) if pv_lines[i].lstrip().startswith("return ")
)
mutex_guard = [
    "        if getattr(self, 'mutually_exclusive', ()) and self.name is not None:\n",
    "            my_src = ctx.get_parameter_source(self.name)\n",
    "            if my_src not in (None, ParameterSource.DEFAULT, ParameterSource.DEFAULT_MAP):\n",
    "                for other_name in self.mutually_exclusive:\n",
    "                    other_src = ctx.get_parameter_source(other_name)\n",
    "                    if other_src not in (None, ParameterSource.DEFAULT, ParameterSource.DEFAULT_MAP):\n",
    "                        raise UsageError(\n",
    "                            f\"Illegal usage: '{self.name}' is mutually exclusive with '{other_name}'.\",\n",
    "                            ctx=ctx,\n",
    "                        )\n",
]
pv_lines[ret_idx:ret_idx] = mutex_guard
lines[pv_fn.lineno - 1 : pv_fn.end_lineno] = pv_lines

# Patch 2: Extend Option.__init__ signature & store mutually_exclusive
init_end = init_fn.end_lineno
lines[init_end:init_end] = [
    "        self.mutually_exclusive = tuple(mutually_exclusive) if mutually_exclusive else ()\n"
]
sig_insert_idx = next(
    i
    for i in range(init_fn.lineno - 1, init_fn.body[0].lineno)
    if "param_decls:" in lines[i]
) + 1
lines[sig_insert_idx:sig_insert_idx] = [
    "        mutually_exclusive: cabc.Sequence[str] | None = None,\n"
]

path.write_text("".join(lines), encoding="utf-8", newline="\n")
PY
""",
        test_feature_py="""import click
from click.testing import CliRunner


def test_mutually_exclusive_flags_conflict():
    runner = CliRunner()

    @click.command()
    @click.option("--json", "fmt_json", is_flag=True, mutually_exclusive=["fmt_yaml"])
    @click.option("--yaml", "fmt_yaml", is_flag=True, mutually_exclusive=["fmt_json"])
    def export(fmt_json, fmt_yaml):
        click.echo(f"json={fmt_json},yaml={fmt_yaml}")

    res_single = runner.invoke(export, ["--json"])
    assert res_single.exit_code == 0
    assert "json=True,yaml=False" in res_single.output

    res_conflict = runner.invoke(export, ["--json", "--yaml"])
    assert res_conflict.exit_code == 2
    assert "mutually exclusive" in res_conflict.output


def test_mutually_exclusive_ignores_static_defaults():
    runner = CliRunner()

    @click.command()
    @click.option("--mode-a", default="alpha", mutually_exclusive=["mode_b"])
    @click.option("--mode-b", default=None, mutually_exclusive=["mode_a"])
    def run(mode_a, mode_b):
        click.echo(f"{mode_a}:{mode_b}")

    res = runner.invoke(run, ["--mode-b", "beta"])
    assert res.exit_code == 0
    assert "alpha:beta" in res.output
""",
    ),
    TaskBlueprint(
        task_id="click-choice-aliases",
        category="feature-development",
        difficulty="medium",
        difficulty_explanation="Add canonical alias resolution to click.Choice while respecting case_sensitive settings.",
        target_module="src/click/types.py",
        target_symbol="Choice",
        tags=["python", "click", "choice", "types"],
        forbidden_leak_tokens=["normalize_choice"],
        instruction_md="""# Feature Request: Canonical Option Aliases in `click.Choice`

## Context
CLI users frequently type shorthand aliases for verbose choice values (e.g., `"pg"` for `"postgres"`, or `"prod"` for `"production"`). Right now, `click.Choice` requires listing aliases as separate choices—which forces command functions to handle every alias manually and clutters `--help` output.

## Requirements
1. Extend `click.Choice.__init__` to accept an optional `aliases: cabc.Mapping[str, str] | None = None` parameter mapping alias strings to canonical choice strings.
2. Validate at initialization time that every canonical target value in `aliases.values()` exists in `self.choices` (respecting `case_sensitive`); if any target is not a valid choice, raise `ValueError`.
3. During conversion:
   - If the input matches a canonical choice directly, return the canonical choice as usual.
   - If the input matches a key in `aliases` (respecting `case_sensitive` when `case_sensitive=False`), resolve and return the corresponding canonical choice string.
   - Otherwise, fail with Click's standard invalid-choice message.
4. Keep `Choice.choices` and `--help` choice display clean (showing only the canonical choices, not duplicating every alias).
""",
        solve_sh=r"""#!/bin/bash
set -euo pipefail
cd /app

python3 - <<'PY'
import ast
from pathlib import Path

path = Path("src/click/types.py")
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
tree = ast.parse("".join(lines))

choice_cls = next(
    n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Choice"
)
init_fn = next(
    m for m in choice_cls.body if isinstance(m, ast.FunctionDef) and m.name == "__init__"
)
norm_fn = next(
    m for m in choice_cls.body if isinstance(m, ast.FunctionDef) and m.name == "normalize_choice"
)

# Patch 1 (bottom-up): Intercept alias lookup in Choice.normalize_choice
norm_lines = lines[norm_fn.lineno - 1 : norm_fn.end_lineno]
alias_hook = [
    "        if getattr(self, 'aliases', None) and isinstance(choice, str):\n",
    "            alias_key = choice if self.case_sensitive else choice.casefold()\n",
    "            if alias_key in self.aliases:\n",
    "                return self.aliases[alias_key]\n",
]
insert_idx = norm_fn.body[0].lineno - norm_fn.lineno
norm_lines[insert_idx:insert_idx] = alias_hook
lines[norm_fn.lineno - 1 : norm_fn.end_lineno] = norm_lines

# Patch 2: Extend Choice.__init__ signature and validate aliases
init_sig_end = init_fn.body[0].lineno - 1
sig_block = "".join(lines[init_fn.lineno - 1 : init_sig_end])
sig_block = sig_block.replace(
    ") -> None:",
    ", aliases: cabc.Mapping[str, str] | None = None) -> None:",
    1,
)
init_end = init_fn.end_lineno
alias_init = [
    "        self.aliases: dict[str, str] = {}\n",
    "        if aliases:\n",
    "            valid_lookup = (\n",
    "                {str(c): c for c in self.choices}\n",
    "                if self.case_sensitive\n",
    "                else {str(c).casefold(): c for c in self.choices}\n",
    "            )\n",
    "            for alias_key, target in aliases.items():\n",
    "                norm_target = target if self.case_sensitive else target.casefold()\n",
    "                if norm_target not in valid_lookup:\n",
    "                    raise ValueError(\n",
    "                        f\"Alias '{alias_key}' points to unknown choice '{target}'.\"\n",
    "                    )\n",
    "                norm_alias = alias_key if self.case_sensitive else alias_key.casefold()\n",
    "                self.aliases[norm_alias] = valid_lookup[norm_target]\n",
]
lines[init_end:init_end] = alias_init
lines[init_fn.lineno - 1 : init_sig_end] = [sig_block]

path.write_text("".join(lines), encoding="utf-8", newline="\n")
PY
""",
        test_feature_py="""import pytest
import click
from click.testing import CliRunner


def test_choice_aliases_resolve_to_canonical():
    runner = CliRunner()

    @click.command()
    @click.option(
        "--env",
        type=click.Choice(
            ["development", "staging", "production"],
            case_sensitive=False,
            aliases={"dev": "development", "prod": "production"},
        ),
        required=True,
    )
    def deploy(env):
        click.echo(f"deploying={env}")

    res1 = runner.invoke(deploy, ["--env", "prod"])
    assert res1.exit_code == 0
    assert "deploying=production" in res1.output

    res2 = runner.invoke(deploy, ["--env", "DEV"])
    assert res2.exit_code == 0
    assert "deploying=development" in res2.output

    help_res = runner.invoke(deploy, ["--help"])
    assert "[development|staging|production]" in help_res.output


def test_choice_alias_unknown_target_raises():
    with pytest.raises(ValueError, match="unknown choice"):
        click.Choice(["a", "b"], aliases={"x": "z"})
""",
    ),
    TaskBlueprint(
        task_id="click-context-breadcrumb",
        category="feature-development",
        difficulty="easy",
        difficulty_explanation="Add Context.command_breadcrumb() helper to traverse parent contexts and format the active command path.",
        target_module="src/click/core.py",
        target_symbol="Context",
        tags=["python", "click", "context", "introspection"],
        forbidden_leak_tokens=["find_root", "info_name"],
        instruction_md="""# Feature Request: Command Hierarchy Breadcrumb Helper on `click.Context`

## Context
In nested multi-command CLI applications (such as `app db migrate up`), subcommands often need a clean string representation of the full invocation path from the root command down to the currently executing subcommand for structured logging, telemetry, or error banners.

## Requirements
1. Add a method `command_breadcrumb(self, sep: str = " > ") -> str` on `click.Context`.
2. Traverse the `Context.parent` chain from the current context up to the root context.
3. Collect each context's display name (falling back to `"<unknown>"` if a context has no name) in root-to-leaf order and join them using `sep`.
4. Ensure calling `ctx.command_breadcrumb()` on a standalone root command returns just that command's name without any separator, and calling it inside nested `click.Group` subcommands returns the full path joined by `sep`.
""",
        solve_sh=r"""#!/bin/bash
set -euo pipefail
cd /app

python3 - <<'PY'
import ast
from pathlib import Path

path = Path("src/click/core.py")
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
tree = ast.parse("".join(lines))

ctx_cls = next(
    n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Context"
)
fr_fn = next(
    m for m in ctx_cls.body if isinstance(m, ast.FunctionDef) and m.name == "find_root"
)

method_lines = [
    "\n",
    "    def command_breadcrumb(self, sep: str = ' > ') -> str:\n",
    "        chain: list[str] = []\n",
    "        node: Context | None = self\n",
    "        while node is not None:\n",
    "            chain.append(node.info_name or '<unknown>')\n",
    "            node = node.parent\n",
    "        chain.reverse()\n",
    "        return sep.join(chain)\n",
]
lines[fr_fn.end_lineno : fr_fn.end_lineno] = method_lines
path.write_text("".join(lines), encoding="utf-8", newline="\n")
PY
""",
        test_feature_py="""import click
from click.testing import CliRunner


def test_context_command_breadcrumb_nested():
    runner = CliRunner()

    @click.group()
    def app():
        pass

    @app.group()
    def db():
        pass

    @db.command()
    @click.pass_context
    def migrate(ctx):
        click.echo(ctx.command_breadcrumb())
        click.echo(ctx.command_breadcrumb(sep="/"))

    res = runner.invoke(app, ["db", "migrate"], prog_name="mycli")
    assert res.exit_code == 0
    lines = res.output.strip().splitlines()
    assert lines[0] == "mycli > db > migrate"
    assert lines[1] == "mycli/db/migrate"


def test_context_command_breadcrumb_root():
    runner = CliRunner()

    @click.command()
    @click.pass_context
    def single(ctx):
        click.echo(ctx.command_breadcrumb())

    res = runner.invoke(single, [], prog_name="tool")
    assert res.exit_code == 0
    assert res.output.strip() == "tool"
""",
    ),
    TaskBlueprint(
        task_id="click-envvar-prefix-order",
        category="feature-development",
        difficulty="medium",
        difficulty_explanation="Support ordered fallback prefixes when resolving parameter values from environment variables.",
        target_module="src/click/core.py",
        target_symbol="Parameter",
        tags=["python", "click", "envvar", "configuration"],
        forbidden_leak_tokens=["resolve_envvar_value", "allow_from_autoenv"],
        instruction_md="""# Feature Request: Ordered Environment Variable Fallback Prefixes

## Context
During application migrations or multi-tenant deployments, organizations often transition from legacy environment variable prefixes (e.g., `LEGACY_APP_`) to modern prefixes (e.g., `NEW_APP_`). Currently, Click supports only a single automatic environment-variable prefix per context.

## Requirements
1. Extend `click.Context.__init__` to accept an optional `envvar_prefixes: cabc.Sequence[str] | None = None` parameter (default `None`).
2. When resolving an automatic environment variable for a parameter (when automatic environment lookup is enabled and no explicit `envvar` matched):
   - If `ctx.envvar_prefixes` is configured, check `<PREFIX>_<PARAM_NAME>` (uppercased, hyphens replaced by underscores) in the exact order given in `ctx.envvar_prefixes`, returning the first matching non-empty environment variable value.
   - If none of `ctx.envvar_prefixes` match (or `ctx.envvar_prefixes` is not set), fall back to the existing single-prefix automatic lookup behavior.
3. Preserve explicit `envvar=...` priority over automatic prefix lookups and do not alter existing automatic prefix behavior when `envvar_prefixes` is `None`.
""",
        solve_sh=r"""#!/bin/bash
set -euo pipefail
cd /app

python3 - <<'PY'
import ast
from pathlib import Path

path = Path("src/click/core.py")
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
tree = ast.parse("".join(lines))

ctx_cls = next(
    n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Context"
)
ctx_init = next(
    m for m in ctx_cls.body if isinstance(m, ast.FunctionDef) and m.name == "__init__"
)
param_cls = next(
    n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Parameter"
)
rev_fn = next(
    m for m in param_cls.body if isinstance(m, ast.FunctionDef) and m.name == "resolve_envvar_value"
)

# Patch 1 (bottom-up): Parameter.resolve_envvar_value
insert_idx = rev_fn.body[0].lineno - 1
prefix_hook = [
    "        if getattr(ctx, 'envvar_prefixes', ()) and getattr(self, 'allow_from_autoenv', False) and self.name is not None:\n",
    "            clean_name = self.name.upper().replace('-', '_')\n",
    "            for prefix in ctx.envvar_prefixes:\n",
    "                rv = os.environ.get(f'{prefix}_{clean_name}')\n",
    "                if rv:\n",
    "                    return rv\n",
]
lines[insert_idx:insert_idx] = prefix_hook

# Patch 2: Context.__init__ signature (appended at end to preserve positional args) & attribute
init_end = ctx_init.end_lineno
lines[init_end:init_end] = [
    "        self.envvar_prefixes = tuple(envvar_prefixes) if envvar_prefixes else ()\n"
]
sig_insert_idx = next(
    i
    for i in range(ctx_init.body[0].lineno - 1, ctx_init.lineno - 1, -1)
    if ") -> None:" in lines[i]
)
lines[sig_insert_idx:sig_insert_idx] = [
    "        envvar_prefixes: cabc.Sequence[str] | None = None,\n"
]

path.write_text("".join(lines), encoding="utf-8", newline="\n")
PY
""",
        test_feature_py="""import click
from click.testing import CliRunner


def test_envvar_prefixes_priority_and_fallback():
    runner = CliRunner()

    @click.command()
    @click.option("--host", default="localhost")
    def serve(host):
        click.echo(f"host={host}")

    res1 = runner.invoke(
        serve,
        [],
        env={"APP_V2_HOST": "v2.internal", "APP_V1_HOST": "v1.internal"},
        envvar_prefixes=["APP_V2", "APP_V1"],
    )
    assert res1.exit_code == 0
    assert "host=v2.internal" in res1.output

    res2 = runner.invoke(
        serve,
        [],
        env={"APP_V1_HOST": "v1.internal"},
        envvar_prefixes=["APP_V2", "APP_V1"],
    )
    assert res2.exit_code == 0
    assert "host=v1.internal" in res2.output
""",
    ),
]


def render_task_toml(bp: TaskBlueprint, baseline_sha: str) -> str:
    tags_toml = ", ".join(f'"{t}"' for t in bp.tags)
    return f"""version = "1.0"

[metadata]
author_name = "Dibyajyoti Sahoo (Team EigenAgent)"
author_email = "dibyajyoti@eigenagent.ai"
difficulty = "{bp.difficulty}"
difficulty_explanation = "{bp.difficulty_explanation}"
category = "{bp.category}"
tags = [{tags_toml}]
repository = "https://github.com/pallets/click"
base_commit = "{baseline_sha}"
license = "BSD-3-Clause"
target_module = "{bp.target_module}"
target_symbol = "{bp.target_symbol}"

[verifier]
timeout_sec = 300.0

[agent]
timeout_sec = 600.0

[environment]
build_timeout_sec = 600.0
cpus = 2
memory_mb = 2048
storage_mb = 4096
"""


def render_dockerfile(baseline_sha: str) -> str:
    return f"""FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

RUN git clone https://github.com/pallets/click.git /app && git checkout {baseline_sha}

RUN pip install --no-cache-dir -e . pytest
"""


def render_test_sh() -> str:
    return r"""#!/bin/bash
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
"""


def generate_all(root_dir: Path) -> list[dict[str, Any]]:
    baseline_sha = (root_dir / "baseline_commit.txt").read_text(encoding="utf-8").strip()
    out_base = root_dir / "generated_tasks"
    manifest: list[dict[str, Any]] = []

    for bp in TASK_BLUEPRINTS:
        validate_no_leakage(bp)
        task_dir = out_base / bp.task_id
        (task_dir / "environment").mkdir(parents=True, exist_ok=True)
        (task_dir / "solution").mkdir(parents=True, exist_ok=True)
        (task_dir / "tests").mkdir(parents=True, exist_ok=True)

        (task_dir / "task.toml").write_text(
            render_task_toml(bp, baseline_sha), encoding="utf-8", newline="\n"
        )
        (task_dir / "instruction.md").write_text(
            bp.instruction_md.strip() + "\n", encoding="utf-8", newline="\n"
        )
        (task_dir / "environment" / "Dockerfile").write_text(
            render_dockerfile(baseline_sha), encoding="utf-8", newline="\n"
        )
        (task_dir / "solution" / "solve.sh").write_text(
            bp.solve_sh.strip() + "\n", encoding="utf-8", newline="\n"
        )
        (task_dir / "tests" / "test.sh").write_text(
            render_test_sh(), encoding="utf-8", newline="\n"
        )
        (task_dir / "tests" / "test_feature.py").write_text(
            bp.test_feature_py.strip() + "\n", encoding="utf-8", newline="\n"
        )

        # SWE-bench-style fail_to_pass.json and pass_to_pass.json
        feature_test_names = re.findall(r"^def (test_\w+)\(", bp.test_feature_py, flags=re.M)
        (task_dir / "tests" / "fail_to_pass.json").write_text(
            json.dumps([f"tests/test_feature.py::{name}" for name in feature_test_names], indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        (task_dir / "tests" / "pass_to_pass.json").write_text(
            json.dumps(["tests/"], indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )

        manifest.append({
            "task_id": bp.task_id,
            "target_module": bp.target_module,
            "target_symbol": bp.target_symbol,
            "difficulty": bp.difficulty,
            "base_commit": baseline_sha,
            "anti_leakage_passed": True,
        })

    return manifest


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    manifest = generate_all(root)
    manifest_path = root / "validation_logs" / "generation_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")
    print(f"[EigenAgent] Generated {len(manifest)} Harbor task packages -> {manifest_path}")