"""Baysöz Labs <baysozlabs@proton.me> — recursive-descent WIT parser (MIT license).

Implements the production-relevant WIT surface: package identity, interfaces,
worlds, use/include wiring, records, variants, enums, flags, resources and
function signatures. Inputs are bounded and all failures are deterministic.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .lexer import Token, tokenize
from .model import (
    FuncDecl,
    IncludeDecl,
    InterfaceDecl,
    ResourceDecl,
    Snapshot,
    Span,
    TypeDecl,
    TypeExpr,
    UseDecl,
    WitError,
    WorldDecl,
    WorldItem,
)

MAX_DEPTH = 64
VERSION_RE = re.compile(r"^[A-Za-z0-9._+\-]+$")
PATH_SYMBOLS = {":", "/", "."}


def _is_path_token(token: Token) -> bool:
    if token.kind in {"IDENT", "NUMBER"}:
        return True
    return token.kind == "SYMBOL" and token.value in PATH_SYMBOLS


@dataclass(frozen=True, slots=True)
class ParsedFile:
    package: str
    version: str
    interfaces: tuple[InterfaceDecl, ...]
    worlds: tuple[WorldDecl, ...]
    types: tuple[TypeDecl, ...]


class Parser:
    def __init__(self, tokens: tuple[Token, ...], filename: str) -> None:
        self.tokens = tokens
        self.filename = filename
        self.pos = 0

    def peek(self, offset: int = 0) -> Token | None:
        index = self.pos + offset
        if index >= len(self.tokens):
            return None
        return self.tokens[index]

    def at(self, value: str) -> bool:
        token = self.peek()
        return token is not None and token.value == value and token.kind != "STRING"

    def take(self) -> Token:
        token = self.peek()
        if token is None:
            raise WitError("unexpected end of input", self.last_span(), "syntax")
        self.pos += 1
        return token

    def expect(self, value: str) -> Token:
        token = self.peek()
        if token is None or token.value != value or token.kind == "STRING":
            found = token.value if token else "end-of-input"
            raise WitError(f"expected {value!r}, found {found!r}", token.span if token else None)
        return self.take()

    def last_span(self) -> Span:
        if self.tokens:
            return self.tokens[-1].span
        return Span(self.filename, 1, 1)

    def parse(self) -> ParsedFile:
        self.expect("package")
        parts: list[str] = []
        while True:
            token = self.peek()
            if token is None or self.at("@") or self.at(";"):
                break
            if not _is_path_token(token):
                raise WitError("invalid package name", token.span)
            parts.append(self.take().value)
        package = "".join(parts)
        if ":" not in package or package.startswith(":") or package.endswith(":"):
            raise WitError("package name must use namespace:name form", self.last_span())
        version = ""
        if self.at("@"):
            self.take()
            chunks: list[str] = []
            while self.peek() is not None and not self.at(";"):
                chunks.append(self.take().value)
            version = "".join(chunks)
            if not VERSION_RE.fullmatch(version):
                raise WitError(f"invalid package version {version!r}", self.last_span())
        self.expect(";")
        interfaces: list[InterfaceDecl] = []
        worlds: list[WorldDecl] = []
        types: list[TypeDecl] = []
        seen: set[str] = set()
        while self.peek() is not None:
            token = self.peek()
            if token is None:
                break
            if token.value == "interface":
                item = self.parse_interface()
                self.register(seen, "interface", item.name, token.span)
                interfaces.append(item)
            elif token.value == "world":
                item = self.parse_world()
                self.register(seen, "world", item.name, token.span)
                worlds.append(item)
            elif token.value == "type":
                item = self.parse_type_alias()
                self.register(seen, "type", item.name, token.span)
                types.append(item)
            elif token.value in {"use", "include", "import", "export", "func"}:
                raise WitError(
                    f"unexpected top-level item {token.value!r}",
                    token.span,
                )
            else:
                raise WitError(f"unexpected top-level token {token.value!r}", token.span)
        return ParsedFile(package, version, tuple(interfaces), tuple(worlds), tuple(types))

    @staticmethod
    def register(seen: set[str], kind: str, name: str, span: Span) -> None:
        key = f"{kind}:{name}"
        if key in seen:
            raise WitError(f"duplicate {kind} declaration {name!r}", span, "duplicate")
        seen.add(key)

    def parse_use(self) -> UseDecl:
        start = self.expect("use")
        chunks: list[str] = []
        while self.peek() is not None and not self.at("{"):
            token = self.take()
            if not _is_path_token(token):
                raise WitError("invalid use path", token.span)
            chunks.append(token.value)
        if not chunks:
            raise WitError("use path cannot be empty", start.span)
        self.expect("{")
        items: list[tuple[str, str]] = []
        while not self.at("}"):
            original = self.take()
            if original.kind != "IDENT":
                raise WitError("expected imported item name", original.span)
            alias = original.value
            if self.at("as"):
                self.take()
                renamed = self.take()
                if renamed.kind != "IDENT":
                    raise WitError("expected alias name", renamed.span)
                alias = renamed.value
            items.append((original.value, alias))
            if self.at(","):
                self.take()
            else:
                break
        self.expect("}")
        self.expect(";")
        return UseDecl("".join(chunks), tuple(items), start.span)

    def parse_interface(self) -> InterfaceDecl:
        start = self.expect("interface")
        name_token = self.take()
        if name_token.kind != "IDENT":
            raise WitError("expected interface name", name_token.span)
        self.expect("{")
        uses: list[UseDecl] = []
        types: dict[str, TypeDecl] = {}
        funcs: dict[str, FuncDecl] = {}
        resources: dict[str, ResourceDecl] = {}
        local: set[str] = set()
        while not self.at("}"):
            token = self.peek()
            if token is None:
                raise WitError("unterminated interface body", start.span)
            if token.value == "use":
                uses.append(self.parse_use())
                continue
            if token.value == "type":
                decl = self.parse_type_alias()
                self.register(local, "type", decl.name, decl.span)
                types[decl.name] = decl
                continue
            if token.value in {"record", "flags", "variant", "enum"}:
                decl = self.parse_named_type()
                self.register(local, "type", decl.name, decl.span)
                types[decl.name] = decl
                continue
            if token.value == "resource":
                decl = self.parse_resource()
                self.register(local, "resource", decl.name, decl.span)
                resources[decl.name] = decl
                continue
            func = self.parse_func()
            self.register(local, "func", func.name, func.span)
            funcs[func.name] = func
        self.expect("}")
        return InterfaceDecl(
            name_token.value,
            name_token.span,
            types=types,
            funcs=funcs,
            resources=resources,
            uses=tuple(uses),
        )

    def parse_world(self) -> WorldDecl:
        start = self.expect("world")
        name_token = self.take()
        if name_token.kind != "IDENT":
            raise WitError("expected world name", name_token.span)
        self.expect("{")
        uses: list[UseDecl] = []
        includes: list[IncludeDecl] = []
        world = WorldDecl(name_token.value, name_token.span)
        while not self.at("}"):
            token = self.peek()
            if token is None:
                raise WitError("unterminated world body", start.span)
            if token.value == "use":
                uses.append(self.parse_use())
                continue
            if token.value == "include":
                includes.append(self.parse_include())
                continue
            if token.value in {"import", "export"}:
                self.parse_world_item(world)
                continue
            raise WitError(f"unexpected world item {token.value!r}", token.span)
        self.expect("}")
        return WorldDecl(
            name_token.value,
            name_token.span,
            imports=world.imports,
            exports=world.exports,
            includes=tuple(includes),
            uses=tuple(uses),
        )

    def parse_include(self) -> IncludeDecl:
        start = self.expect("include")
        path = self.read_path(frozenset({"with"}))
        renames: list[tuple[str, str]] = []
        if self.at("with"):
            self.take()
            self.expect("{")
            while not self.at("}"):
                original = self.take()
                if original.kind != "IDENT":
                    raise WitError("expected included item name", original.span)
                self.expect("as")
                alias = self.take()
                if alias.kind != "IDENT":
                    raise WitError("expected include alias", alias.span)
                renames.append((original.value, alias.value))
                if self.at(","):
                    self.take()
                else:
                    break
            self.expect("}")
        self.expect(";")
        return IncludeDecl(path, tuple(renames), start.span)

    def read_path(self, stop_at: frozenset[str] = frozenset()) -> str:
        chunks: list[str] = []
        while True:
            token = self.peek()
            if token is None or not _is_path_token(token) or token.value in stop_at:
                break
            chunks.append(self.take().value)
        if not chunks:
            raise WitError("expected interface path", self.last_span())
        path = "".join(chunks)
        if ".." in path:
            raise WitError("parent path segments are not permitted")
        if path.startswith("/") or path.endswith("."):
            raise WitError("malformed interface path")
        return path

    def parse_world_item(self, world: WorldDecl) -> None:
        direction = self.take().value
        func_span = self.peek().span if self.peek() else self.last_span()
        marker = self.peek(2)
        inline_func = self.peek(1) is not None and self.peek(1).value == ":" and marker is not None
        if inline_func and marker is not None and marker.value in {"func", "async", "static"}:
            func = self.parse_func()
            item = WorldItem(func.name, "func", func.signature(), func.span, func)
        else:
            path = self.read_path()
            self.expect(";")
            name = path.rsplit("/", 1)[-1].rsplit(".", 1)[-1]
            item = WorldItem(name, "interface", path, func_span)
        target = world.imports if direction == "import" else world.exports
        if item.name in target:
            raise WitError(
                f"conflicting world item {item.name!r}",
                item.span,
                "duplicate",
            )
        target[item.name] = item

    def parse_func(self) -> FuncDecl:
        name_token = self.take()
        if name_token.kind == "[":
            if self.at("method"):
                self.take()
            else:
                self.expect("constructor")
            self.expect("]")
            name_token = self.take()
        if name_token.kind != "IDENT":
            raise WitError("expected function name", name_token.span)
        self.expect(":")
        is_async = False
        is_static = False
        if self.at("async"):
            self.take()
            is_async = True
        if self.at("static"):
            self.take()
            is_static = True
        self.expect("func")
        self.expect("(")
        params: list[TypeExpr] = []
        while not self.at(")"):
            param_name = self.take()
            if param_name.kind != "IDENT":
                raise WitError("expected parameter name", param_name.span)
            self.expect(":")
            params.append(self.parse_type(1))
            if self.at(","):
                self.take()
            else:
                break
        self.expect(")")
        result: TypeExpr | None = None
        if self.at("->"):
            self.take()
            if self.at("(") and self.peek(1) is not None and self.peek(1).value == ")":
                self.take()
                self.take()
            else:
                result = self.parse_type(1)
        self.expect(";")
        return FuncDecl(
            name_token.value,
            tuple(params),
            result,
            is_async,
            is_static,
            name_token.span,
        )

    def parse_type_alias(self) -> TypeDecl:
        self.expect("type")
        name = self.take()
        if name.kind != "IDENT":
            raise WitError("expected type name", name.span)
        self.expect("=")
        target = self.parse_type(1)
        self.expect(";")
        return TypeDecl(name.value, "alias", name.span, target=target)

    def parse_named_type(self) -> TypeDecl:
        start = self.take()
        kind = start.value
        name = self.take()
        if name.kind != "IDENT":
            raise WitError(f"expected {kind} name", name.span)
        self.expect("{")
        fields: list[tuple[str, TypeExpr]] = []
        cases: list[tuple[str, TypeExpr | None]] = []
        seen: set[str] = set()
        while not self.at("}"):
            item_name = self.take()
            if item_name.kind != "IDENT":
                raise WitError(f"expected {kind} member name", item_name.span)
            if item_name.value in seen:
                raise WitError(
                    f"duplicate {kind} member {item_name.value!r}",
                    item_name.span,
                    "duplicate",
                )
            seen.add(item_name.value)
            if kind == "record":
                self.expect(":")
                fields.append((item_name.value, self.parse_type(1)))
            elif kind == "variant" and self.at("("):
                self.take()
                payload = self.parse_type(1)
                self.expect(")")
                cases.append((item_name.value, payload))
            else:
                cases.append((item_name.value, None))
            if self.at(","):
                self.take()
            else:
                break
        self.expect("}")
        if kind == "record" and not fields:
            raise WitError("record must declare at least one field", name.span)
        if kind in {"enum", "flags", "variant"} and not cases:
            raise WitError(f"{kind} must declare at least one case", name.span)
        return TypeDecl(name.value, kind, name.span, fields=tuple(fields), cases=tuple(cases))

    def parse_resource(self) -> ResourceDecl:
        self.expect("resource")
        name = self.take()
        if name.kind != "IDENT":
            raise WitError("expected resource name", name.span)
        resource = ResourceDecl(name.value, span=name.span)
        if self.at(";"):
            self.take()
            return resource
        self.expect("{")
        while not self.at("}"):
            func = self.parse_func()
            if func.name in resource.methods:
                raise WitError(f"duplicate resource method {func.name!r}", func.span, "duplicate")
            resource.methods[func.name] = func
        self.expect("}")
        return resource

    def parse_type(self, depth: int) -> TypeExpr:
        if depth > MAX_DEPTH:
            raise WitError(f"type nesting exceeds {MAX_DEPTH}", self.last_span(), "input-limit")
        token = self.take()
        if token.kind not in {"IDENT", "NUMBER"}:
            raise WitError("expected type expression", token.span)
        name = token.value
        while self.at(".") and self.peek(1) is not None and self.peek(1).kind == "IDENT":
            self.take()
            name += "." + self.take().value
        args: list[TypeExpr] = []
        if self.at("<"):
            self.take()
            while not self.at(">"):
                args.append(self.parse_type(depth + 1))
                if self.at(","):
                    self.take()
                else:
                    break
            self.expect(">")
        return TypeExpr(name, tuple(args))


def parse_file(text: str, filename: str = "<input>") -> ParsedFile:
    """Parse a single WIT file into validated declarations."""
    return Parser(tokenize(text, filename), filename).parse()


def build_snapshot(files: tuple[tuple[str, str], ...]) -> Snapshot:
    """Combine several parsed files into one package snapshot."""
    if not files:
        raise WitError("no WIT files supplied", kind="input")
    parsed = [parse_file(text, name) for name, text in files]
    identities = {(item.package, item.version) for item in parsed}
    if len(identities) != 1:
        raise WitError("all WIT files must declare the same package identity", kind="identity")
    first = parsed[0]
    snapshot = Snapshot(first.package, first.version, files=tuple(name for name, _ in files))
    for item in parsed:
        for iface in item.interfaces:
            if iface.name in snapshot.interfaces:
                raise WitError(
                    f"interface {iface.name!r} declared in multiple files",
                    iface.span,
                    "duplicate",
                )
            snapshot.interfaces[iface.name] = iface
        for world in item.worlds:
            if world.name in snapshot.worlds:
                raise WitError(
                    f"world {world.name!r} declared in multiple files",
                    world.span,
                    "duplicate",
                )
            snapshot.worlds[world.name] = world
        for type_decl in item.types:
            if type_decl.name in snapshot.root_types:
                raise WitError(
                    f"type {type_decl.name!r} declared in multiple files",
                    type_decl.span,
                    "duplicate",
                )
            snapshot.root_types[type_decl.name] = type_decl
    return snapshot
