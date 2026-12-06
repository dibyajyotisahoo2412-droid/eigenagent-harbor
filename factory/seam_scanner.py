import ast
import json
from pathlib import Path
from typing import Any

TARGET_MODULES = ["types.py", "core.py", "decorators.py", "formatting.py", "parser.py"]


def extract_seams(click_src_dir: Path) -> list[dict[str, Any]]:
    seams: list[dict[str, Any]] = []

    for mod_name in TARGET_MODULES:
        file_path = click_src_dir / mod_name
        if not file_path.exists():
            continue

        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(file_path))

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                methods = []
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        args = [arg.arg for arg in item.args.args]
                        methods.append({
                            "name": item.name,
                            "args": args,
                            "lineno": item.lineno,
                            "end_lineno": item.end_lineno,
                        })
                seams.append({
                    "module": f"src/click/{mod_name}",
                    "kind": "class",
                    "name": node.name,
                    "lineno": node.lineno,
                    "end_lineno": node.end_lineno,
                    "docstring": (ast.get_docstring(node) or "")[:200],
                    "methods": methods,
                })
            elif isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                args = [arg.arg for arg in node.args.args]
                seams.append({
                    "module": f"src/click/{mod_name}",
                    "kind": "function",
                    "name": node.name,
                    "lineno": node.lineno,
                    "end_lineno": node.end_lineno,
                    "docstring": (ast.get_docstring(node) or "")[:200],
                })

    return seams


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    src_dir = root / "base_click" / "src" / "click"
    out_dir = root / "validation_logs"
    out_dir.mkdir(parents=True, exist_ok=True)

    seams = extract_seams(src_dir)
    out_file = out_dir / "ast_seams.json"
    out_file.write_text(json.dumps(seams, indent=2), encoding="utf-8", newline="\n")
    print(f"[EigenAgent] Extracted {len(seams)} AST seams -> {out_file}")