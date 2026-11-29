"""Baysöz Labs <baysozlabs@proton.me> — diff engine tests (MIT license)."""

from __future__ import annotations

import pytest

from baysoz_witlattice.corpus import run_scenario, scenarios
from baysoz_witlattice.diff import check_snapshot, diff_snapshots, enforce_threshold, parse_finding
from baysoz_witlattice.model import WitError
from baysoz_witlattice.parser import build_snapshot
from baysoz_witlattice.rules import RULES, RULES_BY_ID


@pytest.mark.parametrize("scenario", scenarios(), ids=lambda item: item.name)
def test_every_live_scenario_emits_expected_rules(scenario: object) -> None:
    findings = run_scenario(scenario)
    observed = {item.rule_id for item in findings}
    assert scenario.expected_rules <= observed
    assert all(item.rule_id in RULES_BY_ID for item in findings)
    assert findings == sorted(findings, key=lambda item: item.sort_key())


def test_catalog_is_fully_exercised() -> None:
    covered = set()
    for scenario in scenarios():
        covered.update(item.rule_id for item in run_scenario(scenario))
    assert covered == {rule.id for rule in RULES}


def test_rename_with_equivalent_abi_is_not_a_finding() -> None:
    base = build_snapshot((("a.wit", "package demo:api;\ninterface i { type t = u32; }"),))
    candidate = build_snapshot((("b.wit", "package demo:api;\ninterface i { type other = u32; }"),))
    findings = diff_snapshots(base, candidate)
    assert {item.rule_id for item in findings} == {"WIT002"}


def test_thresholds() -> None:
    base = build_snapshot((("a.wit", "package demo:api;\ninterface i { type t = u32; }"),))
    candidate = build_snapshot((("b.wit", "package demo:api;\ninterface i {}"),))
    findings = diff_snapshots(base, candidate)
    assert enforce_threshold(findings, "critical")
    assert enforce_threshold(findings, "none") is False


def test_parse_finding_maps_wit_error() -> None:
    error = WitError("bad token", kind="syntax")
    finding = parse_finding(error, "broken.wit")
    assert finding.rule_id == "WIT021"
    assert finding.severity == "critical"
    assert finding.span is not None and finding.span.file == "broken.wit"


def test_check_snapshot_detects_unresolved_local_use() -> None:
    snapshot = build_snapshot((("a.wit", "package demo:api;\ninterface i { use missing.{x}; }"),))
    findings = check_snapshot(snapshot)
    assert any(item.rule_id == "WIT014" for item in findings)
