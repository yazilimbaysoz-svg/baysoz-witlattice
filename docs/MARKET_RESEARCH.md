# Market Research — baysoz-witlattice

Baysöz Labs <baysozlabs@proton.me> — MIT license. Research date: 2026-11-29.

## 1. Method

The existing repository catalog (`/home/runner/work/_temp/existing-repos.json`) was
 inventoried first: 55+ published tools already cover Helm values, OCI indexes,
 RBAC, NetworkPolicy, PromQL, OpenAPI, GraphQL, JOSE, SLSA, eBPF CO-RE, CSP, MCP
 and dependency-origin slopsquatting. Anything in those problem spaces would be
 redundant and was rejected.

Live GitHub evidence was then collected with `gh search repos` and
`gh search issues`:

| Signal | Observation |
| --- | --- |
| `bytecodealliance/wasmtime` | 18,909 stars — the component-model runtime is mainstream production infrastructure |
| `bytecodealliance/wasm-tools` | 1,822 stars — canonical WIT/component toolchain |
| `bytecodealliance/wit-bindgen` | 1,482 stars — generated bindings consumed by real services |
| `astral-sh/uv` | 92,677 stars — the Python packaging baseline for 2026 CI |
| `wasm-tools` #2840 | `SourceMap::push_dir` reads package files in filesystem order, making bindings output non-reproducible |
| `wasm-tools` #2571 | WIT comments do not round-trip through binary encoding |
| `wasm-tools` #2294 | doc comments on world items are discarded |
| `bufbuild/buf` #2318 | open request to introspect message fields that change to decide real compatibility |
| `bufbuild/buf` #4495 | merge-base support for breaking checks — CI needs baseline-relative diffing |
| `kubernetes-sigs/kustomize` #4475, #4884 | transformation targets silently miss intended resources |

The cross-cutting conclusion: interface definitions are treated as source text,
but their *canonical ABI* and *composed world surface* are what production
components actually depend on. Tooling validates syntax; it does not gate the
semantic delta between two WIT releases.

## 2. Why WIT compatibility is a genuine 2026–2027 production gap

A WebAssembly component is typed by its WIT world. A Rust or Go guest and a
Python host can be built from *different* WIT snapshots and still link if the
canonical ABI happens to line up, or fail in production if it does not. The
dangerous changes are invisible to textual review:

* `u32` → `i32` keeps the same 4-byte layout but changes value domain.
* Reordering `enum` cases changes discriminants without renaming anything.
* Removing a `flags` case shifts subsequent bit positions.
* Adding a `variant` case breaks exhaustive matches in generated bindings.
* `borrow<T>` → `own<T>` changes handle ownership and lifetime semantics.
* Moving a world name from `import` to `export` reverses data flow.
* Removing an `include` silently drops inherited world items.

Binding generators faithfully reproduce whatever they are given. There is no
independent oracle that says "this diff is unsafe" *before* artifacts are built.
`wasm-tools` issues about reproducibility and comment round-tripping show that
even the reference toolchain treats WIT as a lossy transport format, so an
external, deterministic gate is necessary.

## 3. Why this is not a trivial or toy utility

The implementation is not a regex diff or a list of string comparisons:

1. A strict ASCII lexer with bounded input, comment nesting, control-character
   rejection and deterministic error kinds.
2. A recursive-descent parser for package identity, interfaces, worlds, `use`,
   `include ... with`, records, variants, enums, flags, resources, methods,
   constructors and generic type expressions with recursion limits.
3. A canonical-ABI lowering pass that resolves aliases and emits structural
   layout strings (`record[...]`, `variant[tag32|...]`, `flags[32bits]`,
   `handle32:own<...>`), so semantic equivalence is detected even when names
   change and silent layout changes are detected even when names do not.
4. A 22-rule compatibility engine plus single-snapshot composition validation
   (same-package path resolution, include cycles, name collisions).
5. A reproducible SARIF 2.1.0 reporter with SHA-256 evidence fingerprints.
6. A built-in adversarial corpus and a five-justice release tribunal.

## 4. Technology choice

Python 3.13+ with `uv` is selected deliberately: zero compiled extensions, zero
services, zero network calls and zero local LLMs. The package depends only on the
standard library; `pytest` is the sole dev dependency. This makes the gate safe
to run inside air-gapped CI and reproducible across runners. Rust/Go/C++23 were
considered, but a parser-and-policy tool with SARIF output gains nothing from a
compiled toolchain while losing auditability and deployment simplicity.

## 5. Differentiation from adjacent tools

* `buf breaking` compares protobuf descriptors; it has no WIT world composition,
  canonical-ABI lowering or component ownership rules.
* `wasm-tools` validates and encodes components; it does not diff two WIT API
  releases or emit CI findings.
* `wit-bindgen` generates code; it is a consumer of the contract, not a gate.
* Existing Baysöz Labs tools cover OpenAPI, PostgreSQL DDL, Helm, RBAC and OCI —
  none parse WIT or understand component-model type shapes.

## 6. Success criteria

A release is permitted only when all 22 rules are exercised by live scenarios,
20 adversarial inputs are classified correctly, SARIF renders are byte-identical,
no stub markers exist in shipped modules and symlink/size containment holds.
Baysöz Labs <baysozlabs@proton.me>.
