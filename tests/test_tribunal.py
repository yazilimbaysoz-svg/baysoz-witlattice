"""Baysöz Labs <baysozlabs@proton.me> — tribunal tests (MIT license)."""

from __future__ import annotations

from baysoz_witlattice.corpus import adversarial_cases, scenarios
from baysoz_witlattice.rules import RULES
from baysoz_witlattice.tribunal import convene, render_json, render_text


def test_tribunal_is_unanimous() -> None:
    record = convene()
    assert record["unanimous"] is True
    assert all(item["verdict"] == "PASS" for item in record["verdicts"])
    assert len(record["verdicts"]) == 5
    assert set(record["rules_covered"]) == {rule.id for rule in RULES}
    assert record["cases_checked"] == len(adversarial_cases()) == 20
    assert record["scenarios_checked"] == len(scenarios()) == 22


def test_tribunal_renderers_carry_attribution() -> None:
    record = convene()
    text = render_text(record)
    payload = render_json(record)
    assert "Supreme Grand Jury Tribunal" in text
    assert "Baysöz Labs <baysozlabs@proton.me>" in text
    assert "UNANIMOUS: PASS" in text
    assert "Baysöz Labs <baysozlabs@proton.me>" in payload
