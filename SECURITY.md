# Security Policy — baysoz-witlattice

Baysöz Labs <baysozlabs@proton.me> — MIT license.

## Supported versions

Security fixes are applied to the latest published 1.x release.

## Threat model

| Threat | Mitigation |
| --- | --- |
| Untrusted WIT from a pull request | ASCII-only lexer, bounded tokens/bytes, deterministic parse failures |
| Resource exhaustion via nested generics or comments | 64-level type and 32-level comment nesting caps; 512 KiB per-file cap |
| Path traversal or symlink escape | Inputs resolved before read; every resolved path must remain under the requested root |
| Encoding confusion (BOM, Unicode confusables, NUL) | Explicit rejection with `encoding` error kind; no normalization or silent acceptance |
| Parser ambiguity smuggled through comments | Block comments are nested and balanced before tokenization continues |
| Silent contract breakage | 22 ABI/composition rules; CI blocks at `--fail-on high` |
| Non-reproducible gate output | Sorted findings, sorted SARIF keys, deterministic SHA-256 fingerprints |
| Hidden stubs or unimplemented rules | Tribunal evidence justice scans shipped modules and requires full rule coverage |

## Reporting vulnerabilities

Email **baysozlabs@proton.me** with a minimal reproducer, affected version and
expected impact. Do not open a public issue for an unpatched vulnerability.
Baysöz Labs will acknowledge the report and coordinate disclosure.

## Safe usage

Run the gate on untrusted source with a read-only checkout. The tool never
executes WASM, never invokes shell commands, never opens network sockets and
never writes outside explicitly supplied output paths.

## License

MIT — Baysöz Labs <baysozlabs@proton.me>.
