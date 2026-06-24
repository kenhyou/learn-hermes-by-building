import ast
import importlib
from pathlib import Path

TOOLS_DIR = Path(__file__).parent
_SKIP = {"__init__", "registry", "discovery"}


def _has_toplevel_register_call(path: Path) -> bool:
    try:
        tree = ast.parse(path.read_text(), filename=str(path))
    except SyntaxError:
        return False

    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            func = node.value.func
            name = (
                func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
            )
            if name == "register":
                return True
    return False


def discover_tools() -> list[str]:
    imported = []
    for py in sorted(TOOLS_DIR.glob("*.py")):
        if py.stem in _SKIP or not _has_toplevel_register_call(py):
            continue
        importlib.import_module(f"tools.{py.stem}")
        imported.append(py.stem)
    return imported
