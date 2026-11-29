"""Baysöz Labs <baysozlabs@proton.me> — parser and ABI tests (MIT license)."""

from __future__ import annotations

import pytest

from baysoz_witlattice.abi import abi_shape, flatten_shape
from baysoz_witlattice.corpus import BASE_WIT
from baysoz_witlattice.model import TypeExpr, WitError
from baysoz_witlattice.parser import MAX_DEPTH, build_snapshot, parse_file


def test_parse_full_wit_surface() -> None:
    snapshot = build_snapshot((("api.wit", BASE_WIT),))
    assert snapshot.package == "demo:api"
    assert snapshot.version == "1.0.0"
    assert set(snapshot.interfaces) == {"types", "core"}
    assert set(snapshot.worlds) == {"runner", "app"}
    core = snapshot.interfaces["core"]
    assert core.uses[0].items == (("label", "label"),)
    assert "user" in core.types and "event" in core.types
    assert "store" in core.resources
    assert set(core.resources["store"].methods) == {"get", "put"}
    assert core.funcs["ping"].params == (TypeExpr("u32"),)
    assert snapshot.worlds["app"].includes[0].path == "runner"


def test_world_inline_function_and_include_renames() -> None:
    source = (
        "package demo:api;\n"
        "world w {\n"
        "  import ping: func(x: u32) -> u32;\n"
        "  export core;\n"
        "  include base with { item as renamed };\n"
        "}\n"
    )
    world = parse_file(source, "inline.wit").worlds[0]
    assert world.imports["ping"].func is not None
    assert world.imports["ping"].func.params == (TypeExpr("u32"),)
    assert world.includes[0].renames == (("item", "renamed"),)


def test_duplicate_declarations_are_rejected() -> None:
    with pytest.raises(WitError) as exc:
        parse_file("package demo:api;\ninterface i {}\ninterface i {}", "dup.wit")
    assert exc.value.kind == "duplicate"
    with pytest.raises(WitError) as exc:
        parse_file("package demo:api;\ninterface i { record r { a: u8, a: u8 } }", "dup.wit")
    assert exc.value.kind == "duplicate"


def test_deep_type_nesting_is_bounded() -> None:
    depth = MAX_DEPTH + 20
    source = "package demo:api;\ntype deep = " + "list<" * depth + "u8" + ">" * depth + ";"
    with pytest.raises(WitError) as exc:
        parse_file(source, "deep.wit")
    assert exc.value.kind == "input-limit"


def test_mixed_package_identity_is_rejected() -> None:
    files = (("a.wit", "package demo:api;\ninterface a {}"), ("b.wit", "package demo:other;\n"))
    with pytest.raises(WitError) as exc:
        build_snapshot(files)
    assert exc.value.kind == "identity"


def test_abi_lowering_resolves_aliases() -> None:
    snapshot = build_snapshot((("api.wit", BASE_WIT),))
    assert abi_shape(TypeExpr("bytes"), snapshot) == "ptr32+len32<u8>"
    assert abi_shape(TypeExpr("u32"), snapshot) != abi_shape(TypeExpr("i32"), snapshot)
    assert abi_shape(TypeExpr("perm"), snapshot) == "flags[32bits]"
    assert abi_shape(TypeExpr("borrow", (TypeExpr("store"),)), snapshot) == "handle32:borrow<store>"
    assert flatten_shape(TypeExpr("pair"), snapshot) == "tuple[2:u8,u16]"
    assert (
        flatten_shape(TypeExpr("option", (TypeExpr("string"),)), snapshot)
        == "option<ptr32+len32-utf8>"
    )
