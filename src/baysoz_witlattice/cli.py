"""Baysöz Labs <baysozlabs@proton.me> — production CLI (MIT license)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import __version__
from .corpus import VENDOR, adversarial_cases
from .diff import check_snapshot, diff_snapshots, enforce_threshold, parse_finding
from .loader import load_sources
from .model import Finding, WitError
from .parser import build_snapshot
from .rules import RULES, RULES_BY_ID
from .sarif import render_sarif
from .tribunal import convene, render_json, render_text

SEVERITY_ORDER = ("critical", "high", "medium", "low", "info")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="witlattice",
        description=(
            "Offline WIT interface compatibility oracle with canonical-ABI diffing "
            "and SARIF CI gates. Baysöz Labs <baysozlabs@proton.me>"
        ),
        epilog="Baysöz Labs <baysozlabs@proton.me> — MIT license. No network, no services.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"baysoz-witlattice {__version__} — Baysöz Labs <baysozlabs@proton.me>",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    diff_cmd = sub.add_parser(
        "diff",
        help="diff a baseline WIT snapshot against a candidate",
        epilog="Baysöz Labs <baysozlabs@proton.me> — MIT license.",
    )
    diff_cmd.add_argument("baseline", help="baseline .wit file or directory")
    diff_cmd.add_argument("candidate", help="candidate .wit file or directory")
    _add_gate_args(diff_cmd)
    diff_cmd.set_defaults(handler=_diff_command)

    check_cmd = sub.add_parser(
        "check",
        help="validate one WIT snapshot for structural defects",
        epilog="Baysöz Labs <baysozlabs@proton.me> — MIT license.",
    )
    check_cmd.add_argument("path", help=".wit file or directory to validate")
    _add_gate_args(check_cmd)
    check_cmd.set_defaults(handler=_check_command)

    rules_cmd = sub.add_parser(
        "rules",
        help="list the published rule catalog",
        epilog="Baysöz Labs <baysozlabs@proton.me> — MIT license.",
    )
    rules_cmd.add_argument("--format", choices=("text", "json"), default="text")
    rules_cmd.set_defaults(handler=_rules_command)

    explain_cmd = sub.add_parser(
        "explain",
        help="explain one rule by id",
        epilog="Baysöz Labs <baysozlabs@proton.me> — MIT license.",
    )
    explain_cmd.add_argument("rule_id", help="rule id, e.g. WIT004")
    explain_cmd.set_defaults(handler=_explain_command)

    corpus_cmd = sub.add_parser(
        "corpus",
        help="materialize the adversarial WIT corpus",
        epilog="Baysöz Labs <baysozlabs@proton.me> — MIT license.",
    )
    corpus_cmd.add_argument("--out", required=True, help="output directory")
    corpus_cmd.set_defaults(handler=_corpus_command)

    tribunal_cmd = sub.add_parser(
        "tribunal",
        help="convene the Supreme Grand Jury Tribunal",
        epilog="Baysöz Labs <baysozlabs@proton.me> — MIT license.",
    )
    tribunal_cmd.add_argument("--format", choices=("text", "json"), default="text")
    tribunal_cmd.add_argument("--json-out", help="optional tribunal JSON output path")
    tribunal_cmd.set_defaults(handler=_tribunal_command)
    return parser


def _add_gate_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--format", choices=("text", "json", "sarif"), default="text")
    parser.add_argument("--json-out", help="optional JSON report output path")
    parser.add_argument("--sarif-out", help="optional SARIF 2.1.0 output path")
    parser.add_argument(
        "--fail-on",
        choices=(*SEVERITY_ORDER, "none"),
        default="high",
        help="minimum severity that blocks CI (default: high)",
    )
    parser.add_argument("--quiet", action="store_true", help="suppress stdout report")


def _write(path: str | None, text: str) -> None:
    if path is None:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _render_findings(findings: list[Finding], verdict: str) -> str:
    lines: list[str] = []
    for finding in sorted(findings, key=lambda item: item.sort_key()):
        location = finding.span.render() if finding.span else "unknown-location"
        lines.append(
            f"[{finding.severity.upper():<8}] {finding.rule_id} {finding.subject} "
            f"{location} :: {finding.message}"
        )
    counts = {level: 0 for level in SEVERITY_ORDER}
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    summary = " ".join(f"{level}={counts.get(level, 0)}" for level in SEVERITY_ORDER)
    lines.append(f"FINDINGS: {len(findings)} ({summary}) — {verdict}")
    lines.append(f"Vendor: {VENDOR} — MIT license")
    return "\n".join(lines) + "\n"


def _render_json(findings: list[Finding], verdict: str) -> str:
    payload = {
        "vendor": VENDOR,
        "version": __version__,
        "verdict": verdict,
        "findings": [
            {
                "ruleId": item.rule_id,
                "severity": item.severity,
                "subject": item.subject,
                "message": item.message,
                "location": item.span.render() if item.span else "unknown-location",
                "expected": item.expected,
                "actual": item.actual,
            }
            for item in sorted(findings, key=lambda finding: finding.sort_key())
        ],
    }
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def _emit(args: argparse.Namespace, findings: list[Finding], blocked: bool) -> int:
    verdict = "BLOCK" if blocked else "PASS"
    _write(args.json_out, _render_json(findings, verdict))
    _write(args.sarif_out, render_sarif(findings, __version__))
    if not args.quiet:
        if args.format == "json":
            print(_render_json(findings, verdict), end="")
        elif args.format == "sarif":
            print(render_sarif(findings, __version__), end="")
        else:
            print(_render_findings(findings, verdict), end="")
    return 1 if blocked else 0


def _diff_command(args: argparse.Namespace) -> int:
    baseline = build_snapshot(load_sources(args.baseline))
    candidate = build_snapshot(load_sources(args.candidate))
    findings = check_snapshot(candidate) + diff_snapshots(baseline, candidate)
    return _emit(args, findings, enforce_threshold(findings, args.fail_on))


def _check_command(args: argparse.Namespace) -> int:
    snapshot = build_snapshot(load_sources(args.path))
    findings = check_snapshot(snapshot)
    return _emit(args, findings, enforce_threshold(findings, args.fail_on))


def _rules_command(args: argparse.Namespace) -> int:
    if args.format == "json":
        print(
            json.dumps(
                [
                    {
                        "id": rule.id,
                        "title": rule.title,
                        "severity": rule.severity,
                        "rationale": rule.rationale,
                        "remedy": rule.remedy,
                        "vendor": VENDOR,
                    }
                    for rule in RULES
                ],
                indent=2,
                sort_keys=True,
                ensure_ascii=False,
            )
        )
        return 0
    for rule in RULES:
        print(
            f"{rule.id} [{rule.severity:<8}] {rule.title}: {rule.rationale} Remedy: {rule.remedy}"
        )
    print(f"Vendor: {VENDOR} — MIT license")
    return 0


def _explain_command(args: argparse.Namespace) -> int:
    rule = RULES_BY_ID.get(args.rule_id.upper())
    if rule is None:
        print(f"unknown rule: {args.rule_id}")
        return 2
    print(f"{rule.id} [{rule.severity}] {rule.title}")
    print(f"Rationale: {rule.rationale}")
    print(f"Remedy: {rule.remedy}")
    print(f"Vendor: {VENDOR} — MIT license")
    return 0


def _corpus_command(args: argparse.Namespace) -> int:
    target = Path(args.out)
    target.mkdir(parents=True, exist_ok=True)
    cases = adversarial_cases()
    for case in cases:
        (target / f"{case.name}.wit").write_text(case.source, encoding="utf-8")
    manifest = {
        "vendor": VENDOR,
        "license": "MIT",
        "cases": [
            {"name": case.name, "file": f"{case.name}.wit", "expectation": case.expectation}
            for case in cases
        ],
    }
    (target / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(cases)} adversarial WIT inputs to {target} — {VENDOR}")
    return 0


def _tribunal_command(args: argparse.Namespace) -> int:
    record = convene()
    _write(args.json_out, render_json(record))
    print(render_text(record) if args.format == "text" else render_json(record), end="")
    return 0 if record["unanimous"] else 1


def main(argv: list[str] | None = None) -> int:
    """CLI entry point returning a POSIX exit status."""
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        return int(args.handler(args))
    except WitError as exc:
        finding = parse_finding(exc, "<input>")
        print(f"ERROR: {finding.message} [{VENDOR}]")
        return 2
    except OSError as exc:
        print(f"ERROR: filesystem operation failed: {exc.strerror} [{VENDOR}]")
        return 2
