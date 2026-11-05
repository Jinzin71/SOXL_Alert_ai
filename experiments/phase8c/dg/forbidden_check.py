"""Static check of the DG package: forbidden imports, data paths and label sampling."""

import ast
from pathlib import Path

FORBIDDEN_MODULE_PREFIXES = ("soxl", "socket", "urllib", "http", "requests", "pandas")
FORBIDDEN_STRINGS = ("data/raw", "sync-store", "experiments/S2", "soxl_alert_store", "access_log")
FORBIDDEN_CALL_ATTRS = ("binomial", "bernoulli")
FORBIDDEN_NAMES = ("newey_west", "hac_", "bootstrap_ci", "decide", "se_win")


def check_file(path):
    errors = []
    tree = ast.parse(Path(path).read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0].lower().startswith(FORBIDDEN_MODULE_PREFIXES):
                    errors.append(f"{path}:{node.lineno} import {a.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0].lower()
            if mod.startswith(FORBIDDEN_MODULE_PREFIXES):
                errors.append(f"{path}:{node.lineno} from {node.module}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if any(s in node.value for s in FORBIDDEN_STRINGS) and not _is_rule_table(path):
                errors.append(f"{path}:{node.lineno} forbidden string")
        elif isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_CALL_ATTRS:
            errors.append(f"{path}:{node.lineno} attribute {node.attr}")
        elif isinstance(node, ast.FunctionDef) and node.name.lower().startswith(FORBIDDEN_NAMES):
            errors.append(f"{path}:{node.lineno} function {node.name}")
    return errors


def _is_rule_table(path):
    return Path(path).name == "forbidden_check.py"


def check_package(root=None):
    root = Path(root) if root else Path(__file__).resolve().parent
    errors = []
    for p in sorted(root.rglob("*.py")):
        if "tests" in p.parts:
            continue
        errors.extend(check_file(p))
    return errors


if __name__ == "__main__":
    errs = check_package()
    print("FORBIDDEN_CHECK", "PASS" if not errs else "FAIL", len(errs))
    for e in errs:
        print(e)
    raise SystemExit(1 if errs else 0)
