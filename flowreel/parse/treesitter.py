"""JS/TS extraction via tree-sitter, emitting the same ModuleInfo IR as python.py.

Covers ES imports, require(), call sites, and Express-style route
registrations (app.get("/x", ...)). Other languages: add a LANG entry and an
extractor walk — tree-sitter-language-pack ships the grammars.
"""

import posixpath

from flowreel.ir import CallSite, ModuleInfo
from flowreel.parse.python import HTTP_ROOTS, ROUTE_ATTRS, classify

LANG = {
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
}


def extract_js(source: str, module: str, path: str, suffix: str) -> ModuleInfo | None:
    from tree_sitter_language_pack import get_parser  # deferred: py-only repos skip it

    tree = get_parser(LANG[suffix]).parse(source)
    ex = _JSExtractor(module, path, source.encode())
    ex.walk(tree.root_node())
    return ModuleInfo(
        path=path, module=module, imports=ex.imports, defs=ex.defs, calls=ex.calls, routes=ex.routes
    )


def _named_children(node) -> list:
    return [node.named_child(i) for i in range(node.named_child_count())]


class _JSExtractor:
    def __init__(self, module: str, path: str, src: bytes):
        self.module = module
        self.path = path
        self.src = src
        self.imports: dict[str, str] = {}
        self.defs: list[str] = []
        self.calls: list[CallSite] = []
        self.routes: list[str] = []

    def _text(self, node) -> str:
        br = node.byte_range()
        return self.src[br.start : br.end].decode("utf-8", errors="replace")

    def _string_value(self, node) -> str | None:
        if node is not None and node.kind() in ("string", "template_string"):
            return self._text(node)[1:-1]
        return None

    def _dotted(self, node) -> str | None:
        if node is None:
            return None
        if node.kind() == "identifier":
            return self._text(node)
        if node.kind() == "member_expression":
            obj = self._dotted(node.child_by_field_name("object"))
            prop = node.child_by_field_name("property")
            return f"{obj}.{self._text(prop)}" if obj and prop is not None else None
        return None

    def _first_arg(self, call_node) -> str | None:
        args = call_node.child_by_field_name("arguments")
        named = _named_children(args) if args is not None else []
        return self._string_value(named[0]) if named else None

    def _resolve_source(self, src: str) -> str:
        """'./db' relative to this file -> dotted repo module; bare names stay."""
        if not src.startswith("."):
            return src
        norm = posixpath.normpath(posixpath.join(posixpath.dirname(self.path), src))
        norm = posixpath.splitext(norm)[0].removeprefix("src/")
        return norm.replace("/", ".")

    def walk(self, node) -> None:
        handler = getattr(self, f"_on_{node.kind()}", None)
        if handler:
            handler(node)
        for i in range(node.child_count()):
            self.walk(node.child(i))

    def _on_import_statement(self, node) -> None:
        src = self._string_value(node.child_by_field_name("source"))
        if not src:
            return
        target = self._resolve_source(src)
        clause = next((c for c in _named_children(node) if c.kind() == "import_clause"), None)
        if clause is None:
            return
        for c in _named_children(clause):
            if c.kind() == "identifier":  # default import
                self.imports[self._text(c)] = target
            elif c.kind() == "namespace_import":
                name = next((g for g in _named_children(c) if g.kind() == "identifier"), None)
                if name is not None:
                    self.imports[self._text(name)] = target
            elif c.kind() == "named_imports":
                for spec in _named_children(c):
                    if spec.kind() == "import_specifier":
                        imported = spec.child_by_field_name("name")
                        local = spec.child_by_field_name("alias") or imported
                        if local is not None and imported is not None:
                            self.imports[self._text(local)] = f"{target}.{self._text(imported)}"

    def _on_variable_declarator(self, node) -> None:
        """const x = require('./y')  /  const {a, b} = require('./y')"""
        value = node.child_by_field_name("value")
        if not (
            value is not None
            and value.kind() == "call_expression"
            and self._dotted(value.child_by_field_name("function")) == "require"
        ):
            return
        src = self._first_arg(value)
        if not src:
            return
        target = self._resolve_source(src)
        name = node.child_by_field_name("name")
        if name is None:
            return
        if name.kind() == "identifier":
            self.imports[self._text(name)] = target
        elif name.kind() == "object_pattern":
            for c in _named_children(name):
                if c.kind() == "shorthand_property_identifier_pattern":
                    self.imports[self._text(c)] = f"{target}.{self._text(c)}"

    def _on_function_declaration(self, node) -> None:
        name = node.child_by_field_name("name")
        if name is not None:
            self.defs.append(self._text(name))

    _on_class_declaration = _on_function_declaration

    def _on_call_expression(self, node) -> None:
        callee = self._dotted(node.child_by_field_name("function"))
        if not callee or callee == "require":
            return
        root = callee.split(".")[0]
        if root in self.imports:
            callee = self.imports[root] + callee[len(root):]
        detail = self._first_arg(node) or ""

        last = callee.split(".")[-1]
        if callee.split(".")[0] not in HTTP_ROOTS and last in ROUTE_ATTRS and detail.startswith("/"):
            method = "ANY" if last == "route" else last.upper()
            self.routes.append(f"{method} {detail}")
            return
        self.calls.append(
            CallSite(
                file=self.path,
                line=node.start_position().row + 1,
                caller=self.module,
                callee=callee,
                kind=classify(callee),
                detail=detail,
            )
        )
