"""Baysöz Labs <baysozlabs@proton.me> — Supreme Grand Jury Tribunal (MIT license).

Five independent justices replay the adversarial corpus, compatibility scenarios,
reproducibility checks, evidence checks and input-containment checks against the
built package. Release is allowed only on a unanimous PASS.
"""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .corpus import VENDOR, adversarial_cases, run_scenario, scenarios
from .diff import diff_snapshots
from .loader import load_sources
from .model import WitError
from .parser import build_snapshot
from .rules import RULES
from .sarif import render_sarif

STUB_MARKERS = ("TODO", "FIXME", "NotImplementedError", "raise NotImplemented", "# stub")
PUBLIC_FILES = (
    "README.md",
    "LICENSE",
    "SECURITY.md",
    "CHANGELOG.md",
    "PLAN.md",
    "pyproject.toml",
    ".github/workflows/ci.yml",
    "docs/MARKET_RESEARCH.md",
    "docs/ARCHITECTURE.md",
)


@dataclass(frozen=True, slots=True)
class Verdict:
    justice: str
    passed: bool
    detail: str


def _lexer_justice() -> Verdict:
    checked = 0
    for case in adversarial_cases():
        checked += 1
        try:
            build_snapshot((("adversarial.wit", case.source),))
        except WitError as exc:
            if case.expectation == "accepted" or exc.kind != case.expectation:
                return Verdict(
                    "Lexer Justice",
                    False,
                    f"{case.name}: expected {case.expectation}, "
                    f"rejected as {exc.kind}: {exc.message}",
                )
            continue
        if case.expectation != "accepted":
            return Verdict(
                "Lexer Justice",
                False,
                f"{case.name}: expected rejection ({case.expectation}) but input was accepted",
            )
    return Verdict("Lexer Justice", True, f"{checked} adversarial inputs classified correctly")


def _semantics_justice() -> tuple[Verdict, set[str]]:
    covered: set[str] = set()
    for scenario in scenarios():
        findings = run_scenario(scenario)
        observed = {item.rule_id for item in findings}
        covered.update(observed)
        missing = scenario.expected_rules - observed
        if missing:
            return (
                Verdict(
                    "Semantics Justice",
                    False,
                    f"{scenario.name}: missing rules {sorted(missing)}; "
                    f"observed {sorted(observed)}",
                ),
                covered,
            )
    return (
        Verdict(
            "Semantics Justice",
            True,
            f"{len(scenarios())} scenarios produced every expected rule finding",
        ),
        covered,
    )


def _reproducibility_justice() -> Verdict:
    scenario = scenarios()[3]
    baseline = build_snapshot((("baseline.wit", scenario.baseline),))
    candidate = build_snapshot((("candidate.wit", scenario.candidate),))
    first = render_sarif(diff_snapshots(baseline, candidate), __version__)
    second = render_sarif(diff_snapshots(baseline, candidate), __version__)
    if first != second:
        return Verdict("Reproducibility Justice", False, "SARIF output is not byte-identical")
    if '"version": "2.1.0"' not in first:
        return Verdict("Reproducibility Justice", False, "SARIF version marker missing")
    return Verdict(
        "Reproducibility Justice",
        True,
        "two independent SARIF renders are byte-identical (SHA-256 evidence fingerprints)",
    )


def _evidence_justice(covered: set[str]) -> Verdict:
    root = Path(__file__).resolve().parents[2]
    for source in sorted((root / "src" / "baysoz_witlattice").glob("*.py")):
        text = source.read_text(encoding="utf-8")
        for line in text.splitlines():
            if "STUB_MARKERS" in line:
                continue
            for marker in STUB_MARKERS:
                if marker in line:
                    return Verdict(
                        "Evidence Justice", False, f"stub marker {marker!r} in {source.name}"
                    )
    for relative in PUBLIC_FILES:
        path = root / relative
        if not path.is_file():
            return Verdict("Evidence Justice", False, f"missing public file {relative}")
        text = path.read_text(encoding="utf-8")
        if "Baysöz Labs" not in text or "baysozlabs@proton.me" not in text:
            return Verdict("Evidence Justice", False, f"attribution missing in {relative}")
    missing_rules = {rule.id for rule in RULES} - covered
    if missing_rules:
        return Verdict(
            "Evidence Justice", False, f"uncovered rule catalog entries: {sorted(missing_rules)}"
        )
    return Verdict(
        "Evidence Justice",
        True,
        f"no stubs in {len(list((root / 'src' / 'baysoz_witlattice').glob('*.py')))} modules; "
        f"{len(RULES)} rules exercised; {len(PUBLIC_FILES)} public files attributed",
    )


def _safety_justice() -> Verdict:
    with tempfile.TemporaryDirectory(prefix="witlattice-tribunal-") as workspace:
        root = Path(workspace)
        inside = root / "safe"
        outside = root / "outside"
        inside.mkdir()
        outside.mkdir()
        (outside / "external.wit").write_text("package demo:api;\n", encoding="utf-8")
        (inside / "link.wit").symlink_to(outside / "external.wit")
        try:
            load_sources(inside)
        except WitError as exc:
            if exc.kind != "path":
                return Verdict(
                    "Safety Justice", False, f"symlink rejected with wrong kind {exc.kind}"
                )
        else:
            return Verdict("Safety Justice", False, "symlink escape was accepted")
        (inside / "huge.wit").write_text("// " + "A" * 600_000, encoding="utf-8")
        try:
            load_sources(inside / "huge.wit")
        except WitError as exc:
            if exc.kind != "input-limit":
                return Verdict("Safety Justice", False, f"oversized file produced {exc.kind}")
        else:
            return Verdict("Safety Justice", False, "oversized file was accepted")
    return Verdict(
        "Safety Justice",
        True,
        "symlink escape and oversized input rejected before parsing",
    )


def convene() -> dict[str, object]:
    """Run all justices and return a machine-readable tribunal record."""
    lexer = _lexer_justice()
    semantics, covered = _semantics_justice()
    verdicts = [
        lexer,
        semantics,
        _reproducibility_justice(),
        _evidence_justice(covered),
        _safety_justice(),
    ]
    return {
        "vendor": VENDOR,
        "tool": "baysoz-witlattice",
        "version": __version__,
        "unanimous": all(item.passed for item in verdicts),
        "verdicts": [
            {
                "justice": item.justice,
                "verdict": "PASS" if item.passed else "FAIL",
                "detail": item.detail,
            }
            for item in verdicts
        ],
        "rules_covered": sorted(covered),
        "cases_checked": len(adversarial_cases()),
        "scenarios_checked": len(scenarios()),
    }


def render_text(record: dict[str, object]) -> str:
    """Render a tribunal record as a compact human-readable table."""
    lines = [
        "Supreme Grand Jury Tribunal — baysoz-witlattice",
        f"Vendor: {VENDOR}",
        f"Version: {__version__}",
        "",
    ]
    for verdict in record["verdicts"]:
        lines.append(f"  {verdict['verdict']:<4}  {verdict['justice']:<21} {verdict['detail']}")
    lines.extend(
        [
            "",
            f"Cases: {record['cases_checked']} adversarial inputs, "
            f"{record['scenarios_checked']} rule scenarios, "
            f"{len(record['rules_covered'])} rules",
            f"UNANIMOUS: {'PASS' if record['unanimous'] else 'FAIL'}",
        ]
    )
    return "\n".join(lines) + "\n"


def render_json(record: dict[str, object]) -> str:
    """Render the tribunal record as deterministic JSON."""
    return json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
