#!/bin/bash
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
