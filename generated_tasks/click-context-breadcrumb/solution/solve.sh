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
