"""Baysöz Labs <baysozlabs@proton.me> — CLI tests (MIT license)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from baysoz_witlattice import __version__
from baysoz_witlattice.cli import main

BASELINE = str(Path(__file__).parent / "fixtures" / "baseline")
CANDIDATE = str(Path(__file__).parent / "fixtures" / "candidate")


def test_version_and_help_carry_attribution(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    version_output = capsys.readouterr().out
    assert __version__ in version_output
    assert "Baysöz Labs <baysozlabs@proton.me>" in version_output
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "Baysöz Labs <baysozlabs@proton.me>" in capsys.readouterr().out


def test_diff_blocks_on_abi_drift(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["diff", BASELINE, CANDIDATE, "--fail-on", "high"])
    output = capsys.readouterr().out
    assert code == 1
    assert "WIT004" in output and "WIT005" in output
    assert "BLOCK" in output
    assert "Baysöz Labs <baysozlabs@proton.me>" in output


def test_diff_json_and_sarif_reports(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    json_path = tmp_path / "report.json"
    sarif_path = tmp_path / "report.sarif"
    code = main(
        [
            "diff",
            BASELINE,
            CANDIDATE,
            "--format",
            "json",
            "--json-out",
            str(json_path),
            "--sarif-out",
            str(sarif_path),
            "--fail-on",
            "none",
        ]
    )
    capsys.readouterr()
    assert code == 0
    report = json.loads(json_path.read_text(encoding="utf-8"))
    sarif = json.loads(sarif_path.read_text(encoding="utf-8"))
    assert report["verdict"] == "PASS"
    assert sarif["version"] == "2.1.0"
    assert sarif["properties"]["vendor"] == "Baysöz Labs <baysozlabs@proton.me>"
    assert {item["ruleId"] for item in sarif["runs"][0]["results"]} >= {"WIT004", "WIT005"}


def test_check_clean_snapshot_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", BASELINE]) == 0
    assert "PASS" in capsys.readouterr().out


def test_rules_and_explain(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["rules", "--format", "json"]) == 0
    catalog = json.loads(capsys.readouterr().out)
    assert len(catalog) == 22
    assert main(["explain", "WIT004"]) == 0
    assert "Parameter ABI drift" in capsys.readouterr().out
    assert main(["explain", "WIT999"]) == 2
    capsys.readouterr()


def test_corpus_materialization(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    assert main(["corpus", "--out", str(tmp_path / "corpus")]) == 0
    capsys.readouterr()
    manifest = json.loads((tmp_path / "corpus" / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["cases"]) == 20
    assert manifest["vendor"] == "Baysöz Labs <baysozlabs@proton.me>"


def test_tribunal_command_passes(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    path = tmp_path / "tribunal.json"
    assert main(["tribunal", "--json-out", str(path)]) == 0
    assert "UNANIMOUS: PASS" in capsys.readouterr().out
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["unanimous"] is True
    assert len(record["verdicts"]) == 5


def test_invalid_input_exits_two(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    assert main(["check", str(tmp_path / "missing")]) == 2
    assert "ERROR:" in capsys.readouterr().out
