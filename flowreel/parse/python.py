"""Python AST extraction: imports, defs, classified call sites.

M1 is Python-only via stdlib ast; tree-sitter multi-language lands in M4.
"""

import ast

from flowreel.ir import CallSite, EdgeKind, ModuleInfo

# ponytail: keyword heuristics, not type inference. Wrong on exotic clients;
# widen the sets (or hand to the LLM stage) when real repos miss edges.
# Shared with the tree-sitter extractors.
HTTP_ROOTS = {"requests", "httpx", "aiohttp", "urllib", "urllib3", "http", "fetch", "axios", "got"}
DB_ATTRS = {
    "execute", "executemany", "fetchone", "fetchall", "query",
    "insert_one", "insert_many", "find_one", "update_one", "delete_one",
}
PUBLISH_ATTRS = {"publish", "basic_publish", "send_message", "emit", "xadd"}
CONSUME_ATTRS = {"consume", "subscribe", "basic_consume", "xread"}
ROUTE_ATTRS = {"route", "get", "post", "put", "delete", "patch", "websocket"}


def classify(callee: str) -> EdgeKind:
    root, last = callee.split(".")[0], callee.split(".")[-1]
    if root in HTTP_ROOTS:
        return "http"
    if last in DB_ATTRS:
        return "db"
    if last in PUBLISH_ATTRS:
        return "publish"
    if last in CONSUME_ATTRS:
        return "consume"
    return "call"


def _dotted(node: ast.expr) -> str | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


class _Extractor(ast.NodeVisitor):
    def __init__(self, module: str, path: str):
        self.module = module
        self.path = path
        self.package = module.rsplit(".", 1)[0] if "." in module else ""
        self.imports: dict[str, str] = {}
        self.defs: list[str] = []
        self.calls: list[CallSite] = []
        self.routes: list[str] = []
        self._scope: list[str] = []

    def visit_Import(self, node: ast.Import) -> None:
        for a in node.names:
            self.imports[a.asname or a.name.split(".")[0]] = a.name

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        base = node.module or ""
        if node.level:  # relative import: resolve against this module's package
            anchor = self.module.split(".")[: -(node.level)] or []
            base = ".".join(anchor + ([base] if base else []))
        for a in node.names:
            self.imports[a.asname or a.name] = f"{base}.{a.name}" if base else a.name

    def _visit_def(self, node) -> None:
        self.defs.append(node.name)
        for dec in getattr(node, "decorator_list", []):
            self._maybe_route(dec)
        self._scope.append(node.name)
        self.generic_visit(node)
        self._scope.pop()

    def _maybe_route(self, dec: ast.expr) -> None:
        """@app.route("/x"), @app.get("/x"), @router.post("/x") -> "GET /x"."""
        if not (isinstance(dec, ast.Call) and dec.args):
            return
        name = _dotted(dec.func)
        arg = dec.args[0]
        if (
            name
            and name.split(".")[-1] in ROUTE_ATTRS
            and isinstance(arg, ast.Constant)
            and isinstance(arg.value, str)
        ):
            method = name.split(".")[-1]
            self.routes.append(f"{'ANY' if method == 'route' else method.upper()} {arg.value}")

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _visit_def

    def visit_Call(self, node: ast.Call) -> None:
        callee = _dotted(node.func)
        if callee:
            root = callee.split(".")[0]
            if root in self.imports:
                callee = self.imports[root] + callee[len(root):]
            detail = ""
            if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                detail = node.args[0].value
            caller = ".".join([self.module] + self._scope[:1])
            self.calls.append(
                CallSite(
                    file=self.path,
                    line=node.lineno,
                    caller=caller,
                    callee=callee,
                    kind=classify(callee),
                    detail=detail,
                )
            )
        self.generic_visit(node)


def extract_python(source: str, module: str, path: str) -> ModuleInfo | None:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    ex = _Extractor(module, path)
    ex.visit(tree)
    return ModuleInfo(
        path=path,
        module=module,
        imports=ex.imports,
        defs=ex.defs,
        calls=ex.calls,
        routes=ex.routes,
    )
