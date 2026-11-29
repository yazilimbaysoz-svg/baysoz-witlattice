"""Baysöz Labs <baysozlabs@proton.me> — SARIF reporter tests (MIT license)."""

from __future__ import annotations

import json

from baysoz_witlattice.corpus import BASE_WIT, SIMPLE_WIT
from baysoz_witlattice.diff import diff_snapshots
from baysoz_witlattice.model import Span
from baysoz_witlattice.parser import build_snapshot
from baysoz_witlattice.rules import RULES
from baysoz_witlattice.sarif import render_sarif, to_sarif


def test_sarif_schema_and_rule_catalog() -> None:
    report = to_sarif([], "1.0.0")
    assert report["version"] == "2.1.0"
    assert report["properties"]["vendor"] == "Baysöz Labs <baysozlabs@proton.me>"
    driver = report["runs"][0]["tool"]["driver"]
    assert len(driver["rules"]) == len(RULES)
    assert driver["version"] == "1.0.0"
    assert report["runs"][0]["results"] == []


def test_sarif_findings_have_evidence_and_locations() -> None:
    base = build_snapshot((("base.wit", SIMPLE_WIT),))
    candidate_source = SIMPLE_WIT.replace("func() -> u32", "func(x: u8) -> u64")
    candidate = build_snapshot((("candidate.wit", candidate_source),))
    findings = diff_snapshots(base, candidate)
    rendered = render_sarif(findings, "1.0.0")
    report = json.loads(rendered)
    results = report["runs"][0]["results"]
    assert len(results) >= 2
    for result in results:
        assert result["level"] == "error"
        assert (
            result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == "candidate.wit"
        )
        assert result["partialFingerprints"]["baysozWitLatticeEvidence"]
        assert result["properties"]["vendor"] == "Baysöz Labs <baysozlabs@proton.me>"
    assert render_sarif(findings, "1.0.0") == rendered


def test_empty_findings_are_deterministic() -> None:
    snapshot = build_snapshot((("api.wit", BASE_WIT),))
    assert render_sarif([], "1.0.0") == render_sarif([], "1.0.0")
    assert snapshot.files == ("api.wit",)
    assert Span("api.wit", 1, 1).render() == "api.wit:1:1"
