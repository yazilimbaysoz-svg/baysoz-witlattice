# Changelog — baysoz-witlattice

Baysöz Labs <baysozlabs@proton.me> — MIT license.

## 1.0.0 — 2026-11-29

### Added

* Strict bounded WIT lexer with source spans and deterministic error kinds.
* Recursive-descent parser for package identity, interfaces, worlds, `use`,
  `include ... with`, records, variants, enums, flags, resources and methods.
* Canonical-ABI shape lowering with alias resolution.
* 22 published compatibility and composition rules (WIT001–WIT022).
* Deterministic text, JSON and SARIF 2.1.0 reporters with evidence fingerprints.
* `diff`, `check`, `rules`, `explain`, `corpus` and `tribunal` CLI commands.
* Supreme Grand Jury Tribunal: 20 adversarial inputs, 22 live rule scenarios,
  reproducibility, evidence and filesystem-containment justices.
* Enterprise documentation, MIT license and CI workflow.

### Security

* Rejects symlink escapes, oversized files, non-ASCII identifiers, control
  characters, BOM prefixes, parent-path segments and deep nesting.

Baysöz Labs <baysozlabs@proton.me>.
