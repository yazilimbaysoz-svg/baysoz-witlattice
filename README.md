# baysoz-witlattice

[![CI](https://github.com/yazilimbaysoz-svg/baysoz-witlattice/actions/workflows/ci.yml/badge.svg)](https://github.com/yazilimbaysoz-svg/baysoz-witlattice/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/badge/python-%3E%3D3.13-blue.svg)](https://pypi.org/project/baysoz-witlattice/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Vendor](https://img.shields.io/badge/vendor-Bays%C3%B6z%20Labs-orange.svg)](mailto:baysozlabs@proton.me)

Offline WIT interface compatibility oracle for WebAssembly component-model CI.
Baysöz Labs <baysozlabs@proton.me> — MIT license.

`witlattice` parses two WIT package snapshots, lowers every signature to a
canonical-ABI shape, and reports 22 rule-identified findings with source-anchored
SARIF. It catches the changes that silently break generated bindings: removed
resources, variant/enum/flag drift, record field changes, ownership flips,
import/export direction reversal and include-cycle composition defects.

## Install

```console
$ uv tool install baysoz-witlattice
```

From source:

```console
$ uv venv && uv pip install -e . && uv run witlattice --version
baysoz-witlattice 1.0.0 — Baysöz Labs <baysozlabs@proton.me>
```

## CLI

```console
$ witlattice --version
baysoz-witlattice 1.0.0 — Baysöz Labs <baysozlabs@proton.me>
$ witlattice --help
usage: witlattice [-h] [--version]
                  {diff,check,rules,explain,corpus,tribunal} ...

Offline WIT interface compatibility oracle with canonical-ABI diffing and SARIF CI gates. Baysöz Labs <baysozlabs@proton.me>

positional arguments:
  {diff,check,rules,explain,corpus,tribunal}
    diff                diff a baseline WIT snapshot against a candidate
    check               validate one WIT snapshot for structural defects
    rules               list the published rule catalog
    explain             explain one rule by id
    corpus              materialize the adversarial WIT corpus
    tribunal            convene the Supreme Grand Jury Tribunal

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit

Baysöz Labs <baysozlabs@proton.me> — MIT license. No network, no services.
```

### Real gate output

```console
$ witlattice diff tests/fixtures/baseline tests/fixtures/candidate --fail-on high
[CRITICAL] WIT004 core.ping api.wit:5:3 :: parameter ABI changed from (u32) to (u64)
[CRITICAL] WIT005 core.ping api.wit:5:3 :: result ABI changed from u32 to u64
FINDINGS: 2 (critical=2 high=0 medium=0 low=0 info=0) — BLOCK
Vendor: Baysöz Labs <baysozlabs@proton.me> — MIT license
```

### Live tribunal verdict

```console
$ witlattice tribunal
Supreme Grand Jury Tribunal — baysoz-witlattice
Vendor: Baysöz Labs <baysozlabs@proton.me>
Version: 1.0.0

  PASS  Lexer Justice         20 adversarial inputs classified correctly
  PASS  Semantics Justice     22 scenarios produced every expected rule finding
  PASS  Reproducibility Justice two independent SARIF renders are byte-identical (SHA-256 evidence fingerprints)
  PASS  Evidence Justice      no stubs in 13 modules; 22 rules exercised; 9 public files attributed
  PASS  Safety Justice        symlink escape and oversized input rejected before parsing

Cases: 20 adversarial inputs, 22 rule scenarios, 22 rules
UNANIMOUS: PASS
```

`diff` and `check` accept single `.wit` files or directories, emit `text`, `json`
or `sarif`, write reports via `--json-out` / `--sarif-out`, and exit 1 when a
finding meets `--fail-on` (default `high`).

## Architecture

```text
.wit sources -> bounded loader -> strict lexer -> recursive-descent parser
            -> immutable Snapshot -> canonical-ABI lowering -> diff/check rules
            -> deterministic findings -> text | JSON | SARIF 2.1.0
```

Detailed rationale: [docs/MARKET_RESEARCH.md](docs/MARKET_RESEARCH.md).
Design and invariants: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
Delivery plan: [PLAN.md](PLAN.md). Security model: [SECURITY.md](SECURITY.md).

## Quality gates

```console
$ uv venv && uv pip install -e . && uv pip install pytest
$ uv run pytest -q
$ ruff check --select E,F,W,S,B .
$ semgrep --config p/default --error .
$ witlattice tribunal
UNANIMOUS: PASS
```

The Supreme Grand Jury Tribunal replays 20 adversarial inputs, 22 rule scenarios,
SARIF byte-reproducibility, evidence/stub inspection and filesystem containment
before a release is allowed.

## License

MIT — Baysöz Labs <baysozlabs@proton.me>.
