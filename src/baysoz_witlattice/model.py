"""Baysöz Labs <baysozlabs@proton.me> — core WIT semantic model (MIT license).

Immutable data structures shared by the lexer, parser, diff engine and reporters.
Every declaration carries a source span so SARIF findings point at real evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Span:
    file: str
    line: int
    column: int

    def render(self) -> str:
        return f"{self.file}:{self.line}:{self.column}"


@dataclass(frozen=True, slots=True)
class TypeExpr:
    name: str
    args: tuple[TypeExpr, ...] = ()

    def render(self) -> str:
        if not self.args:
            return self.name
        return f"{self.name}<{', '.join(arg.render() for arg in self.args)}>"


@dataclass(frozen=True, slots=True)
class UseDecl:
    path: str
    items: tuple[tuple[str, str], ...]
    span: Span


@dataclass(frozen=True, slots=True)
class IncludeDecl:
    path: str
    renames: tuple[tuple[str, str], ...]
    span: Span


@dataclass(frozen=True, slots=True)
class FuncDecl:
    name: str
    params: tuple[TypeExpr, ...]
    result: TypeExpr | None
    is_async: bool
    is_static: bool
    span: Span

    def signature(self) -> str:
        params = ", ".join(param.render() for param in self.params)
        result = self.result.render() if self.result is not None else "()"
        prefix = "async " if self.is_async else ""
        static = "static " if self.is_static else ""
        return f"{prefix}{static}func({params}) -> {result}"


@dataclass(frozen=True, slots=True)
class TypeDecl:
    name: str
    kind: str
    span: Span
    target: TypeExpr | None = None
    fields: tuple[tuple[str, TypeExpr], ...] = ()
    cases: tuple[tuple[str, TypeExpr | None], ...] = ()

    def summary(self) -> str:
        if self.kind == "alias" and self.target is not None:
            return f"type {self.name} = {self.target.render()}"
        if self.kind == "record":
            body = ", ".join(f"{n}: {t.render()}" for n, t in self.fields)
            return f"record {self.name} {{{body}}}"
        if self.kind == "flags":
            return f"flags {self.name} {{{', '.join(n for n, _ in self.cases)}}}"
        if self.kind == "enum":
            return f"enum {self.name} {{{', '.join(n for n, _ in self.cases)}}}"
        if self.kind == "variant":
            body = ", ".join(
                n if payload is None else f"{n}({payload.render()})" for n, payload in self.cases
            )
            return f"variant {self.name} {{{body}}}"
        return f"{self.kind} {self.name}"


@dataclass(frozen=True, slots=True)
class ResourceDecl:
    name: str
    methods: dict[str, FuncDecl] = field(default_factory=dict)
    span: Span | None = None


@dataclass(frozen=True, slots=True)
class InterfaceDecl:
    name: str
    span: Span
    types: dict[str, TypeDecl] = field(default_factory=dict)
    funcs: dict[str, FuncDecl] = field(default_factory=dict)
    resources: dict[str, ResourceDecl] = field(default_factory=dict)
    uses: tuple[UseDecl, ...] = ()


@dataclass(frozen=True, slots=True)
class WorldItem:
    name: str
    kind: str
    target: str
    span: Span
    func: FuncDecl | None = None


@dataclass(frozen=True, slots=True)
class WorldDecl:
    name: str
    span: Span
    imports: dict[str, WorldItem] = field(default_factory=dict)
    exports: dict[str, WorldItem] = field(default_factory=dict)
    includes: tuple[IncludeDecl, ...] = ()
    uses: tuple[UseDecl, ...] = ()


@dataclass(frozen=True, slots=True)
class Snapshot:
    package: str
    version: str
    interfaces: dict[str, InterfaceDecl] = field(default_factory=dict)
    worlds: dict[str, WorldDecl] = field(default_factory=dict)
    root_types: dict[str, TypeDecl] = field(default_factory=dict)
    files: tuple[str, ...] = ()

    def all_types(self) -> dict[str, TypeDecl]:
        result = dict(self.root_types)
        for iface in self.interfaces.values():
            for name, type_decl in iface.types.items():
                result.setdefault(f"{iface.name}.{name}", type_decl)
                result.setdefault(name, type_decl)
        return result


@dataclass(frozen=True, slots=True)
class Finding:
    rule_id: str
    severity: str
    message: str
    subject: str
    span: Span | None
    expected: str = ""
    actual: str = ""

    def sort_key(self) -> tuple[str, str, str, int, int]:
        file = self.span.file if self.span else ""
        line = self.span.line if self.span else 0
        column = self.span.column if self.span else 0
        return (self.rule_id, file, self.subject, line, column)


class WitError(Exception):
    """Deterministic, user-facing parse or input-validation failure."""

    def __init__(self, message: str, span: Span | None = None, kind: str = "syntax") -> None:
        super().__init__(message)
        self.message = message
        self.span = span
        self.kind = kind

    def render(self) -> str:
        location = self.span.render() if self.span else "unknown-location"
        return f"{location}: {self.kind}: {self.message}"
