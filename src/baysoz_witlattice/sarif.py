"""Baysöz Labs <baysozlabs@proton.me> — deterministic SARIF 2.1.0 reporter (MIT license)."""

from __future__ import annotations

import hashlib
import json

from .model import Finding
from .rules import RULES

LEVELS = {"critical": "error", "high": "error", "medium": "warning", "low": "note", "info": "note"}
VENDOR = "Baysöz Labs <baysozlabs@proton.me>"


def to_sarif(findings: list[Finding], version: str) -> dict[str, object]:
    """Build a SARIF 2.1.0 report with stable ordering and evidence fingerprints."""
    rule_index = {rule.id: index for index, rule in enumerate(RULES)}
    results: list[dict[str, object]] = []
    for finding in sorted(findings, key=lambda item: item.sort_key()):
        location: dict[str, object] = {
            "physicalLocation": {
                "artifactLocation": {"uri": finding.span.file if finding.span else "<unknown>"},
                "region": {
                    "startLine": max(1, finding.span.line if finding.span else 1),
                    "startColumn": max(1, finding.span.column if finding.span else 1),
                },
            }
        }
        evidence = "|".join(
            [finding.rule_id, finding.subject, finding.message, finding.expected, finding.actual]
        )
        digest = hashlib.sha256(evidence.encode("utf-8")).hexdigest()[:16]
        result: dict[str, object] = {
            "ruleId": finding.rule_id,
            "ruleIndex": rule_index.get(finding.rule_id, 0),
            "level": LEVELS.get(finding.severity, "error"),
            "message": {"text": finding.message},
            "locations": [location],
            "partialFingerprints": {"baysozWitLatticeEvidence": digest},
            "properties": {
                "vendor": VENDOR,
                "subject": finding.subject,
                "severity": finding.severity,
                "expected": finding.expected,
                "actual": finding.actual,
            },
        }
        results.append(result)
    report: dict[str, object] = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "properties": {"vendor": VENDOR, "tool": "baysoz-witlattice"},
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "baysoz-witlattice",
                        "version": version,
                        "fullName": f"baysoz-witlattice by {VENDOR}",
                        "informationUri": "https://github.com/yazilimbaysoz-svg",
                        "rules": [
                            {
                                "id": rule.id,
                                "name": rule.title.replace(" ", ""),
                                "shortDescription": {"text": rule.title},
                                "fullDescription": {"text": rule.rationale},
                                "defaultConfiguration": {"level": LEVELS[rule.severity]},
                                "helpUri": f"#rule-{rule.id.lower()}",
                                "properties": {
                                    "tags": ["security", "compatibility", "wasm", rule.severity],
                                    "remedy": rule.remedy,
                                    "vendor": VENDOR,
                                },
                            }
                            for rule in RULES
                        ],
                    }
                },
                "results": results,
            }
        ],
    }
    return report


def render_sarif(findings: list[Finding], version: str) -> str:
    """Serialize a SARIF report with sorted keys and a trailing newline."""
    return (
        json.dumps(to_sarif(findings, version), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    )
