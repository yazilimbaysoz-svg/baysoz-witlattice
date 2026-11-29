# Delivery Plan — baysoz-witlattice

Baysöz Labs <baysozlabs@proton.me> — MIT license.

## Phase 1 — Research and selection (complete)

* Inventoried 55+ existing repositories; excluded redundant domains.
* Queried live GitHub repositories and issues with `gh search`.
* Selected the WebAssembly component-model WIT compatibility gap: high-star
  ecosystem (`wasmtime` 18,909★), active toolchain defects (`wasm-tools` #2840,
  #2571, #2294) and no existing Baysöz Labs WIT tool.

## Phase 2 — Core implementation (complete)

* Strict lexer with bounded input and deterministic error kinds.
* Recursive-descent parser with immutable semantic model and source spans.
* Canonical-ABI lowering with alias resolution.
* 22-rule compatibility and structural checker.
* Deterministic text, JSON and SARIF 2.1.0 reporters.

## Phase 3 — Hardening (complete)

* Adversarial corpus: Unicode confusables, control characters, BOM, NUL, path
  traversal, deep generics, deep comments, oversized input, duplicate symbols,
  broken strings and valid control inputs.
* Loader containment: symlink escape rejection, directory walking, UTF-8 strict.
* Supreme Grand Jury Tribunal with five independent justices and unanimous
  release requirement.

## Phase 4 — Enterprise packaging (complete)

* `pyproject.toml` (uv/setuptools, Python >=3.13, stdlib-only runtime),
  MIT `LICENSE`, `README.md`, `SECURITY.md`, `CHANGELOG.md`, `PLAN.md`,
  `docs/MARKET_RESEARCH.md`, `docs/ARCHITECTURE.md`, CI workflow, `.gitignore`.
* Explicit Baysöz Labs <baysozlabs@proton.me> attribution in every public file
  and in CLI `--version` / `--help`.

## Phase 5 — Quality gates (complete)

1. `uv venv && uv pip install -e . && uv pip install pytest`
2. `uv run pytest -q`
3. `ruff check --select E,F,W,S,B .`
4. `semgrep --config p/default --error .`
5. `witlattice tribunal` live against adversarial inputs; require UNANIMOUS PASS.

## Phase 6 — Release

* Publish under `yazilimbaysoz-svg` with a crisp description and topics.
* Emit the machine-readable showcase result file.
* No manual follow-up required; all decisions are deterministic and replayable.

Baysöz Labs <baysozlabs@proton.me>.
