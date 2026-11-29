# Architecture — baysoz-witlattice

Baysöz Labs <baysozlabs@proton.me> — MIT license.

## 1. Pipeline

```text
  file / directory
        |
        v
  loader.py       bounded read, UTF-8 strict, symlink containment
        |
        v
  lexer.py        ASCII tokens, spans, comment + size limits
        |
        v
  parser.py       immutable Snapshot (interfaces, worlds, resources, types)
        |
        +--> abi.py          canonical-ABI shape lowering, alias resolution
        |
        +--> diff.py         WIT001..WIT020 compatibility rules
        |                    WIT014/WIT019/WIT022 single-snapshot checks
        |                    WIT021 parse-failure mapping
        |
        v
  Finding[]       deterministic sort: rule, file, subject, line, column
        |
        +--> text / JSON
        +--> sarif.py         SARIF 2.1.0, SHA-256 evidence fingerprints
        |
        v
  CLI exit 0 = PASS, 1 = policy block, 2 = invalid input
```

## 2. Modules and responsibilities

| Module | Responsibility |
| --- | --- |
| `model.py` | Frozen dataclasses (`Span`, `TypeExpr`, `Snapshot`, `Finding`), `WitError` |
| `lexer.py` | Bounded tokenizer; rejects BOM, control chars, non-ASCII, deep comments, `..` |
| `parser.py` | Recursive-descent WIT parser; 64-level type recursion guard; duplicate detection |
| `abi.py` | Lowers type expressions to stable canonical-ABI strings |
| `rules.py` | Single source of truth for rule IDs, severities, rationales, remedies |
| `diff.py` | Snapshot comparison, structural checks, severity threshold enforcement |
| `loader.py` | Input containment: directory walking, symlink rejection, 512 KiB cap |
| `sarif.py` | Deterministic SARIF serialization |
| `corpus.py` | 20 adversarial inputs and 22 rule scenarios generated in code |
| `tribunal.py` | Five-justice release gate (lexer, semantics, reproducibility, evidence, safety) |
| `cli.py` | argparse commands: `diff`, `check`, `rules`, `explain`, `corpus`, `tribunal` |

## 3. Key invariants

1. **No hidden state.** Every command is a pure function of its input files and
   the rule catalog. Two runs produce byte-identical reports.
2. **No network.** No HTTP client, no registry lookup, no telemetry. Same-package
   `use`/`include` targets are validated locally; external packages are treated
   as opaque and never fetched.
3. **Fail closed.** Malformed or hostile input becomes `WitError` with a stable
   error kind (`syntax`, `encoding`, `path`, `duplicate`, `input-limit`) and, in
   report mode, a WIT021 finding.
4. **ABI before spelling.** A rename with an identical canonical shape is not a
   finding; a name-preserving layout change always is.
5. **Source anchoring.** Every finding carries a real `Span`; removed items point
   at the surviving declaration in the snapshot that still contains it.
6. **Bounded resources.** 512 KiB per file, 100k tokens, 64-level type nesting,
   32-level comment nesting. No recursion into symlinks outside the input root.

## 4. Rule coverage model

Rules WIT001–WIT013 and WIT015–WIT020 are emitted by `diff_snapshots`; WIT014,
WIT019 and WIT022 by `check_snapshot`; WIT021 by `parse_finding`. The tribunal
requires the union of live scenario findings to equal the published catalog.
This prevents a rule from being documented but never implemented.

## 5. Extension path

New WIT constructs are added as frozen model nodes, a parser method and an ABI
lowering branch. New policies are added as catalog entries plus a scenario in
`corpus.py`; the tribunal then refuses release until the new rule is exercised.

## 6. Non-goals

Component validation, WIT binary encoding, binding generation, registry
resolution, remote plugin execution and LLM-based change classification are all
outside scope. Baysöz Labs <baysozlabs@proton.me>.
