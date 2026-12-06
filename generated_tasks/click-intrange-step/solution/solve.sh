#!/bin/bash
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
