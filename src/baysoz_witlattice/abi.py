"""Baysöz Labs <baysozlabs@proton.me> — canonical ABI shape analysis (MIT license).

A WIT change is dangerous when it changes the wire/ABI contract of a component,
not merely when the source spelling changes. This module lowers WIT type
expressions to stable canonical-ABI shape strings used by the diff engine.
"""

from __future__ import annotations

from .model import Snapshot, TypeExpr, TypeDecl

PRIMITIVES = {
    "bool": "bool1",
    "u8": "u8",
    "i8": "i8",
    "u16": "u16",
    "i16": "i16",
    "u32": "u32",
    "i32": "i32",
    "u64": "u64",
    "i64": "i64",
    "f32": "f32",
    "f64": "f64",
    "char": "u32-unicode-scalar",
    "string": "ptr32+len32-utf8",
}
CONTAINERS = {"list", "option", "result", "tuple", "own", "borrow", "future", "stream"}


def _resolve(name: str, snapshot: Snapshot) -> TypeDecl | None:
    types = snapshot.all_types()
    direct = types.get(name)
    if direct is not None:
        return direct
    suffix = "." + name
    for key, decl in types.items():
        if key.endswith(suffix):
            return decl
    return None


def abi_shape(
    expr: TypeExpr,
    snapshot: Snapshot,
    seen: frozenset[str] = frozenset(),
) -> str:
    """Lower a type expression to a deterministic canonical-ABI shape string."""
    name = expr.name
    if name in PRIMITIVES:
        return PRIMITIVES[name]
    if name in CONTAINERS and expr.args:
        lowered = tuple(abi_shape(arg, snapshot, seen) for arg in expr.args)
        if name == "list":
            return f"ptr32+len32<{lowered[0]}>"
        if name in {"own", "borrow"}:
            return f"handle32:{name}<{expr.args[0].name}>"
        if name == "stream":
            return f"stream32<{','.join(lowered)}>"
        return f"{name}<{','.join(lowered)}>"
    if name in seen:
        return "opaque:recursive"
    decl = _resolve(name, snapshot)
    if decl is None:
        return f"named:{name}"
    next_seen = seen | {name}
    if decl.kind == "alias" and decl.target is not None:
        return abi_shape(decl.target, snapshot, next_seen)
    if decl.kind == "record":
        fields = ",".join(
            abi_shape(field_type, snapshot, next_seen) for _, field_type in decl.fields
        )
        return f"record[{fields}]"
    if decl.kind == "variant":
        payloads = [
            abi_shape(payload, snapshot, next_seen)
            for _, payload in decl.cases
            if payload is not None
        ]
        return f"variant[tag32|{','.join(sorted(payloads))}]"
    if decl.kind == "enum":
        return f"enum[tag32:{len(decl.cases)}]"
    if decl.kind == "flags":
        words = max(1, (len(decl.cases) + 31) // 32)
        return f"flags[{words * 32}bits]"
    return f"{decl.kind}:{decl.name}"


def flatten_shape(expr: TypeExpr, snapshot: Snapshot) -> str:
    """Return both layout and value-domain information for change detection."""
    resolved = expr
    decl = _resolve(expr.name, snapshot)
    if decl is not None and decl.kind == "alias" and decl.target is not None:
        resolved = decl.target
    if resolved.name == "tuple" and resolved.args:
        lowered = ",".join(abi_shape(arg, snapshot) for arg in resolved.args)
        return f"tuple[{len(resolved.args)}:{lowered}]"
    return abi_shape(expr, snapshot)
