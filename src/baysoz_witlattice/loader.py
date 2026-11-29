"""Baysöz Labs <baysozlabs@proton.me> — bounded WIT source loader (MIT license).

Never follows symlinks outside the requested root and never reads oversized
files: hostile CI inputs fail closed instead of exhausting the gate process.
"""

from __future__ import annotations

from pathlib import Path

from .lexer import MAX_INPUT_BYTES
from .model import WitError


def load_sources(path: str | Path) -> tuple[tuple[str, str], ...]:
    """Load WIT files from a file or directory into deterministic name/text pairs."""
    requested = Path(path)
    if not requested.exists():
        raise WitError(f"path does not exist: {requested}", kind="input")
    root = requested.resolve()
    if requested.is_file():
        if requested.is_symlink() and not root.is_relative_to(requested.parent.resolve()):
            raise WitError("symlink escapes the input root", kind="path")
        if root.suffix != ".wit":
            raise WitError(f"not a .wit file: {requested}", kind="input")
        candidates = [root]
        base = root.parent
    elif requested.is_dir():
        candidates = []
        base = root
        for candidate in sorted(root.rglob("*.wit")):
            resolved = candidate.resolve()
            if not resolved.is_relative_to(root):
                raise WitError(f"symlink escapes the input root: {candidate}", kind="path")
            candidates.append(resolved)
    else:
        raise WitError(f"unsupported input path: {requested}", kind="input")
    if not candidates:
        raise WitError(f"no .wit files found under {requested}", kind="input")
    sources: list[tuple[str, str]] = []
    for candidate in candidates:
        try:
            size = candidate.stat().st_size
            if size > MAX_INPUT_BYTES:
                raise WitError(
                    f"file exceeds {MAX_INPUT_BYTES} byte limit: {candidate}", kind="input-limit"
                )
            text = candidate.read_text(encoding="utf-8")
        except OSError as exc:
            raise WitError(f"cannot read {candidate}: {exc.strerror}", kind="input") from exc
        except UnicodeDecodeError as exc:
            raise WitError(f"non-UTF-8 input: {candidate}", kind="encoding") from exc
        name = str(candidate.relative_to(base))
        sources.append((name, text))
    return tuple(sorted(sources))
