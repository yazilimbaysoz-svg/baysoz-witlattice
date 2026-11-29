"""Baysöz Labs <baysozlabs@proton.me> — deterministic WIT lexer (MIT license).

The lexer is deliberately strict: only ASCII identifiers, bounded input size and
bounded comments are accepted. Adversarial encodings are rejected before parsing
so that a CI gate can never silently interpret two different texts as one WIT API.
"""

from __future__ import annotations

from dataclasses import dataclass

from .model import Span, WitError

MAX_INPUT_BYTES = 512 * 1024
MAX_TOKENS = 100_000
MAX_STRING_BYTES = 4096
MAX_COMMENT_DEPTH = 32

PUNCTUATION = set("{}()[]<>,:;=*@/.")
IDENT_START = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_")
IDENT_BODY = IDENT_START | set("0123456789-")
DIGITS = set("0123456789")


@dataclass(frozen=True, slots=True)
class Token:
    kind: str
    value: str
    span: Span

    def is_(self, value: str) -> bool:
        return self.value == value and self.kind != "STRING"


def tokenize(text: str, filename: str = "<input>") -> tuple[Token, ...]:
    """Convert WIT source text into a bounded token stream."""
    encoded = text.encode("utf-8")
    if len(encoded) > MAX_INPUT_BYTES:
        raise WitError(
            f"input exceeds {MAX_INPUT_BYTES} byte limit ({len(encoded)} bytes)",
            Span(filename, 1, 1),
            "input-limit",
        )
    if text.startswith("\ufeff"):
        raise WitError("byte-order mark is not permitted", Span(filename, 1, 1), "encoding")
    tokens: list[Token] = []
    index = 0
    line = 1
    column = 1
    length = len(text)

    def advance(count: int = 1) -> None:
        nonlocal index, line, column
        for _ in range(count):
            if index >= length:
                return
            if text[index] == "\n":
                line += 1
                column = 1
            else:
                column += 1
            index += 1

    while index < length:
        char = text[index]
        here = Span(filename, line, column)
        if char in " \t\r\n":
            advance()
            continue
        if ord(char) < 32 or ord(char) == 127:
            raise WitError(
                f"control character U+{ord(char):04X} is not permitted",
                here,
                "encoding",
            )
        if ord(char) > 127:
            raise WitError(
                f"non-ASCII character U+{ord(char):04X} is not a valid WIT identifier",
                here,
                "encoding",
            )
        if text.startswith("//", index):
            while index < length and text[index] != "\n":
                advance()
            continue
        if text.startswith("/*", index):
            depth = 1
            advance(2)
            while depth and index < length:
                if text.startswith("/*", index):
                    depth += 1
                    if depth > MAX_COMMENT_DEPTH:
                        raise WitError("block comment nesting too deep", here, "input-limit")
                    advance(2)
                elif text.startswith("*/", index):
                    depth -= 1
                    advance(2)
                else:
                    advance()
            if depth:
                raise WitError("unterminated block comment", here, "syntax")
            continue
        if char == '"':
            advance()
            value: list[str] = []
            while index < length and text[index] != '"':
                if text[index] == "\\":
                    raise WitError("string escapes are not supported", here, "syntax")
                if text[index] == "\n":
                    raise WitError("unterminated string literal", here, "syntax")
                value.append(text[index])
                advance()
            if index >= length or text[index] != '"':
                raise WitError("unterminated string literal", here, "syntax")
            advance()
            if len(value) > MAX_STRING_BYTES:
                raise WitError("string literal too long", here, "input-limit")
            tokens.append(Token("STRING", "".join(value), here))
            continue
        if char in IDENT_START:
            start = index
            while index < length and text[index] in IDENT_BODY:
                advance()
            tokens.append(Token("IDENT", text[start:index], here))
            continue
        if char in DIGITS:
            start = index
            while index < length and (text[index] in DIGITS or text[index] in ".-+"):
                nxt = text[index]
                if nxt in ".+-" and index + 1 < length and text[index + 1] not in DIGITS:
                    break
                advance()
            tokens.append(Token("NUMBER", text[start:index], here))
            continue
        if text.startswith("->", index):
            advance(2)
            tokens.append(Token("SYMBOL", "->", here))
            continue
        if text.startswith("..", index):
            raise WitError("parent path segments are not permitted", here, "path")
        if char in PUNCTUATION:
            advance()
            tokens.append(Token("SYMBOL", char, here))
            continue
        raise WitError(f"unexpected character {char!r}", here, "syntax")
        # pragma: no cover - unreachable, kept for exhaustiveness of future edits

    if len(tokens) > MAX_TOKENS:
        raise WitError(f"token count exceeds {MAX_TOKENS}", Span(filename, 1, 1), "input-limit")
    return tuple(tokens)
