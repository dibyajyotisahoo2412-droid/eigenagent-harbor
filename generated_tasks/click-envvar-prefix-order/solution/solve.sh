#!/bin/bash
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
