"""Baysöz Labs <baysozlabs@proton.me> — lexer tests (MIT license)."""

from __future__ import annotations

import pytest

from baysoz_witlattice.lexer import tokenize
from baysoz_witlattice.model import WitError


def test_tokenize_tracks_spans() -> None:
    tokens = tokenize("package demo:api;\ninterface core { ping: func() -> u32; }", "api.wit")
    assert tokens[0].value == "package"
    assert tokens[0].span == type(tokens[0].span)("api.wit", 1, 1)
    assert any(token.value == "->" for token in tokens)
    assert any(token.value == "u32" and token.span.line == 2 for token in tokens)


def test_comments_are_skipped_and_nesting_is_bounded() -> None:
    tokens = tokenize("package demo:api; /* outer /* inner */ done */", "api.wit")
    assert [token.value for token in tokens] == ["package", "demo", ":", "api", ";"]
    with pytest.raises(WitError) as exc:
        tokenize("package demo:api;\n" + "/*" * 40 + "*/" * 40, "deep.wit")
    assert exc.value.kind == "input-limit"


@pytest.mark.parametrize(
    ("source", "kind"),
    [
        ("\ufeffpackage demo:api;", "encoding"),
        ("package demo:api;\x00", "encoding"),
        ("package demo:api;\ninterface ī {}", "encoding"),
        ("package demo:api;\ninterface i { use ../secret.{x}; }", "path"),
        ("package demo:api;\n/* unterminated", "syntax"),
        ("package demo:api;\n// " + "A" * 600_000, "input-limit"),
        ('package demo:api;\ninterface i { f: func(s: "a\\nb"); }', "syntax"),
    ],
)
def test_hostile_inputs_are_rejected(source: str, kind: str) -> None:
    with pytest.raises(WitError) as exc:
        tokenize(source, "hostile.wit")
    assert exc.value.kind == kind
    assert exc.value.render().startswith("hostile.wit:")
