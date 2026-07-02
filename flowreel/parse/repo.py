"""Repo walking + per-language dispatch. All extractors emit the same ModuleInfo IR."""

from pathlib import Path

from flowreel.ir import ModuleInfo

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", ".tox", "build", "dist"}
PY_EXTS = {".py"}
JS_EXTS = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}


def module_name(path: Path, root: Path) -> str:
    parts = list(path.relative_to(root).with_suffix("").parts)
    if parts[0] == "src":
        parts = parts[1:]
    if parts and parts[-1] in ("__init__", "index"):
        parts = parts[:-1]
    return ".".join(parts)


def parse_repo(root: Path) -> list[ModuleInfo]:
    root = root.resolve()
    mods = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix not in PY_EXTS | JS_EXTS:
            continue
        rel_parts = p.relative_to(root).parts
        if any(part in SKIP_DIRS or part.startswith(".") for part in rel_parts):
            continue
        mod = module_name(p, root)
        if not mod:
            continue
        source = p.read_text(encoding="utf-8", errors="replace")
        rel_path = str(p.relative_to(root))
        if p.suffix in PY_EXTS:
            from flowreel.parse.python import extract_python

            info = extract_python(source, mod, rel_path)
        else:
            from flowreel.parse.treesitter import extract_js

            info = extract_js(source, mod, rel_path, p.suffix)
        if info:
            mods.append(info)
    return mods
