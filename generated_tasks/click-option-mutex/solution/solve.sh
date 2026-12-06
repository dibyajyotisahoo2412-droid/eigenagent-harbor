#!/bin/bash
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
