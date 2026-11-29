"""Baysöz Labs <baysozlabs@proton.me> — WIT compatibility diff engine (MIT license).

Deterministically compares two package snapshots and emits rule-identified,
source-anchored findings. No network, no external tools, no nondeterministic data.
"""

from __future__ import annotations

from .abi import flatten_shape
from .model import (
    Finding,
    FuncDecl,
    InterfaceDecl,
    Snapshot,
    Span,
    TypeDecl,
    TypeExpr,
    WitError,
    WorldDecl,
    WorldItem,
)
from .rules import RULES_BY_ID, SEVERITY_RANK


def _finding(
    rule_id: str,
    subject: str,
    message: str,
    span: Span | None,
    expected: str = "",
    actual: str = "",
) -> Finding:
    rule = RULES_BY_ID[rule_id]
    return Finding(rule.id, rule.severity, message, subject, span, expected, actual)


def _result_shape(func: FuncDecl, snapshot: Snapshot) -> str:
    return "()" if func.result is None else flatten_shape(func.result, snapshot)


def _param_shapes(func: FuncDecl, snapshot: Snapshot) -> tuple[str, ...]:
    return tuple(flatten_shape(param, snapshot) for param in func.params)


def _ownership(expr: TypeExpr) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    if expr.name in {"own", "borrow"} and expr.args:
        result.append((expr.name, expr.args[0].name))
    for arg in expr.args:
        result.extend(_ownership(arg))
    return result


def _func_ownership(func: FuncDecl) -> tuple[tuple[str, str], ...]:
    owned: list[tuple[str, str]] = []
    for param in func.params:
        owned.extend(_ownership(param))
    if func.result is not None:
        owned.extend(_ownership(func.result))
    return tuple(owned)


def _diff_func(
    name: str,
    base: FuncDecl,
    candidate: FuncDecl,
    base_snapshot: Snapshot,
    candidate_snapshot: Snapshot,
) -> list[Finding]:
    findings: list[Finding] = []
    expected_params = _param_shapes(base, base_snapshot)
    actual_params = _param_shapes(candidate, candidate_snapshot)
    if expected_params != actual_params:
        findings.append(
            _finding(
                "WIT004",
                name,
                f"parameter ABI changed from ({', '.join(expected_params) or 'none'}) "
                f"to ({', '.join(actual_params) or 'none'})",
                candidate.span,
                ", ".join(expected_params),
                ", ".join(actual_params),
            )
        )
    expected_result = _result_shape(base, base_snapshot)
    actual_result = _result_shape(candidate, candidate_snapshot)
    if expected_result != actual_result:
        findings.append(
            _finding(
                "WIT005",
                name,
                f"result ABI changed from {expected_result} to {actual_result}",
                candidate.span,
                expected_result,
                actual_result,
            )
        )
    if _func_ownership(base) != _func_ownership(candidate):
        findings.append(
            _finding(
                "WIT018",
                name,
                "resource ownership changed between borrow and own",
                candidate.span,
                str(_func_ownership(base)),
                str(_func_ownership(candidate)),
            )
        )
    if (base.is_async, base.is_static) != (candidate.is_async, candidate.is_static):
        findings.append(
            _finding(
                "WIT020",
                name,
                f"modifier drift from async={base.is_async},static={base.is_static} "
                f"to async={candidate.is_async},static={candidate.is_static}",
                candidate.span,
                f"async={base.is_async},static={base.is_static}",
                f"async={candidate.is_async},static={candidate.is_static}",
            )
        )
    return findings


def _diff_type(
    qualified: str,
    base: TypeDecl,
    candidate: TypeDecl,
    base_snapshot: Snapshot,
    candidate_snapshot: Snapshot,
) -> list[Finding]:
    findings: list[Finding] = []
    if base.kind != candidate.kind:
        findings.append(
            _finding(
                "WIT011",
                qualified,
                f"type kind changed from {base.kind} to {candidate.kind}",
                candidate.span,
                base.summary(),
                candidate.summary(),
            )
        )
        return findings
    if base.kind == "alias":
        base_shape = flatten_shape(base.target or TypeExpr("unknown"), base_snapshot)
        candidate_shape = flatten_shape(candidate.target or TypeExpr("unknown"), candidate_snapshot)
        if base_shape == candidate_shape:
            return findings
        base_target = base.target.name if base.target else "unknown"
        candidate_target = candidate.target.name if candidate.target else "unknown"
        rule = "WIT012" if base_target == "tuple" and candidate_target == "tuple" else "WIT011"
        findings.append(
            _finding(
                rule,
                qualified,
                f"representation changed from {base_shape} to {candidate_shape}",
                candidate.span,
                base_shape,
                candidate_shape,
            )
        )
        return findings
    if base.kind == "record":
        base_fields = dict(base.fields)
        candidate_fields = dict(candidate.fields)
        for field in sorted(set(base_fields) | set(candidate_fields)):
            if field not in candidate_fields:
                findings.append(
                    _finding(
                        "WIT006", f"{qualified}.{field}", "record field removed", candidate.span
                    )
                )
                continue
            if field not in base_fields:
                findings.append(
                    _finding("WIT006", f"{qualified}.{field}", "record field added", candidate.span)
                )
                continue
            expected = flatten_shape(base_fields[field], base_snapshot)
            actual = flatten_shape(candidate_fields[field], candidate_snapshot)
            if expected != actual:
                findings.append(
                    _finding(
                        "WIT006",
                        f"{qualified}.{field}",
                        f"field ABI changed from {expected} to {actual}",
                        candidate.span,
                        expected,
                        actual,
                    )
                )
        return findings
    if base.kind == "variant":
        base_cases = dict(base.cases)
        candidate_cases = dict(candidate.cases)
        for case in sorted(set(base_cases) | set(candidate_cases)):
            if case not in candidate_cases:
                findings.append(
                    _finding(
                        "WIT007", f"{qualified}.{case}", "variant case removed", candidate.span
                    )
                )
                continue
            if case not in base_cases:
                findings.append(
                    _finding("WIT007", f"{qualified}.{case}", "variant case added", candidate.span)
                )
                continue
            base_payload = base_cases[case]
            candidate_payload = candidate_cases[case]
            if (base_payload is None) != (candidate_payload is None):
                findings.append(
                    _finding(
                        "WIT007",
                        f"{qualified}.{case}",
                        "variant payload presence changed",
                        candidate.span,
                    )
                )
                continue
            if base_payload is not None and candidate_payload is not None:
                expected = flatten_shape(base_payload, base_snapshot)
                actual = flatten_shape(candidate_payload, candidate_snapshot)
                if expected != actual:
                    findings.append(
                        _finding(
                            "WIT007",
                            f"{qualified}.{case}",
                            f"variant payload changed from {expected} to {actual}",
                            candidate.span,
                            expected,
                            actual,
                        )
                    )
        return findings
    if base.kind in {"enum", "flags"}:
        base_names = tuple(name for name, _ in base.cases)
        candidate_names = tuple(name for name, _ in candidate.cases)
        if base_names != candidate_names:
            rule = "WIT008" if base.kind == "enum" else "WIT009"
            findings.append(
                _finding(
                    rule,
                    qualified,
                    f"{base.kind} cases changed from {list(base_names)} to {list(candidate_names)}",
                    candidate.span,
                    ",".join(base_names),
                    ",".join(candidate_names),
                )
            )
    return findings


def _diff_interface(
    base: InterfaceDecl,
    candidate: InterfaceDecl,
    base_snapshot: Snapshot,
    candidate_snapshot: Snapshot,
) -> list[Finding]:
    findings: list[Finding] = []
    for name in sorted(base.types):
        if name not in candidate.types:
            findings.append(
                _finding("WIT002", f"{base.name}.{name}", "type removed", candidate.span)
            )
            continue
        findings.extend(
            _diff_type(
                f"{base.name}.{name}",
                base.types[name],
                candidate.types[name],
                base_snapshot,
                candidate_snapshot,
            )
        )
    for name in sorted(base.funcs):
        if name not in candidate.funcs:
            findings.append(
                _finding("WIT003", f"{base.name}.{name}", "function removed", candidate.span)
            )
            continue
        findings.extend(
            _diff_func(
                f"{base.name}.{name}",
                base.funcs[name],
                candidate.funcs[name],
                base_snapshot,
                candidate_snapshot,
            )
        )
    for name in sorted(base.resources):
        if name not in candidate.resources:
            findings.append(
                _finding("WIT010", f"{base.name}.{name}", "resource removed", candidate.span)
            )
            continue
        base_resource = base.resources[name]
        candidate_resource = candidate.resources[name]
        for method in sorted(base_resource.methods):
            if method not in candidate_resource.methods:
                findings.append(
                    _finding(
                        "WIT010",
                        f"{base.name}.{name}.{method}",
                        "resource method removed",
                        candidate_resource.span or candidate.span,
                    )
                )
                continue
            findings.extend(
                _diff_func(
                    f"{base.name}.{name}.{method}",
                    base_resource.methods[method],
                    candidate_resource.methods[method],
                    base_snapshot,
                    candidate_snapshot,
                )
            )
    return findings


def _diff_world_item(
    world_name: str,
    direction: str,
    base_item: WorldItem,
    candidate_item: WorldItem,
    base_snapshot: Snapshot,
    candidate_snapshot: Snapshot,
) -> list[Finding]:
    if base_item.kind == "func" and candidate_item.kind == "func":
        if base_item.func is not None and candidate_item.func is not None:
            return _diff_func(
                f"{world_name}.{direction}.{base_item.name}",
                base_item.func,
                candidate_item.func,
                base_snapshot,
                candidate_snapshot,
            )
    if base_item.target != candidate_item.target:
        return [
            _finding(
                "WIT017",
                f"{world_name}.{direction}.{base_item.name}",
                f"world target changed from {base_item.target} to {candidate_item.target}",
                candidate_item.span,
                base_item.target,
                candidate_item.target,
            )
        ]
    return []


def _diff_world(
    base: WorldDecl,
    candidate: WorldDecl,
    base_snapshot: Snapshot,
    candidate_snapshot: Snapshot,
) -> list[Finding]:
    findings: list[Finding] = []
    for direction in ("import", "export"):
        base_items = base.imports if direction == "import" else base.exports
        candidate_items = candidate.imports if direction == "import" else candidate.exports
        opposite = candidate.exports if direction == "import" else candidate.imports
        base_opposite = base.exports if direction == "import" else base.imports
        for name in sorted(base_items):
            if name in opposite and name not in candidate_items and name not in base_opposite:
                findings.append(
                    _finding(
                        "WIT016",
                        f"{base.name}.{name}",
                        f"world item flipped from {direction} to the opposite direction",
                        opposite[name].span,
                        direction,
                        "export" if direction == "import" else "import",
                    )
                )
                continue
            if name not in candidate_items:
                findings.append(
                    _finding(
                        "WIT017",
                        f"{base.name}.{direction}.{name}",
                        f"world {direction} removed",
                        candidate.span,
                    )
                )
                continue
            findings.extend(
                _diff_world_item(
                    base.name,
                    direction,
                    base_items[name],
                    candidate_items[name],
                    base_snapshot,
                    candidate_snapshot,
                )
            )
    base_includes = {item.path: item for item in base.includes}
    candidate_includes = {item.path: item for item in candidate.includes}
    for path in sorted(base_includes):
        if path not in candidate_includes:
            findings.append(
                _finding("WIT013", f"{base.name}.{path}", "world include removed", candidate.span)
            )
            continue
        if base_includes[path].renames != candidate_includes[path].renames:
            findings.append(
                _finding(
                    "WIT013",
                    f"{base.name}.{path}",
                    "world include renames changed",
                    candidate_includes[path].span,
                    str(base_includes[path].renames),
                    str(candidate_includes[path].renames),
                )
            )
    return findings


def diff_snapshots(base: Snapshot, candidate: Snapshot) -> list[Finding]:
    """Compare two snapshots; findings are ordered deterministically."""
    findings: list[Finding] = []
    if base.package != candidate.package:
        span = candidate.files and Span(candidate.files[0], 1, 1) or None
        findings.append(
            _finding(
                "WIT015",
                base.package,
                "package identity changed",
                span,
                base.package,
                candidate.package,
            )
        )
    for name in sorted(base.root_types):
        if name not in candidate.root_types:
            findings.append(
                _finding(
                    "WIT002",
                    name,
                    "type removed",
                    candidate.files and Span(candidate.files[0], 1, 1) or None,
                )
            )
            continue
        findings.extend(
            _diff_type(name, base.root_types[name], candidate.root_types[name], base, candidate)
        )
    for name in sorted(base.interfaces):
        if name not in candidate.interfaces:
            findings.append(
                _finding(
                    "WIT001",
                    name,
                    "interface removed",
                    candidate.files and Span(candidate.files[0], 1, 1) or None,
                )
            )
            continue
        findings.extend(
            _diff_interface(base.interfaces[name], candidate.interfaces[name], base, candidate)
        )
    for name in sorted(base.worlds):
        if name not in candidate.worlds:
            findings.append(
                _finding(
                    "WIT017",
                    f"world.{name}",
                    "world removed",
                    candidate.files and Span(candidate.files[0], 1, 1) or None,
                )
            )
            continue
        findings.extend(_diff_world(base.worlds[name], candidate.worlds[name], base, candidate))
    return sorted(findings, key=lambda finding: finding.sort_key())


def _local_target(path: str, snapshot: Snapshot) -> str:
    return path.rstrip(".").rsplit("/", 1)[-1].rsplit(".", 1)[-1]


def _is_local(path: str, snapshot: Snapshot) -> bool:
    if ":" in path and not path.startswith(snapshot.package + "/"):
        return False
    return True


def _include_edges(snapshot: Snapshot) -> dict[str, list[str]]:
    edges: dict[str, list[str]] = {}
    for name in sorted(snapshot.worlds):
        targets: list[str] = []
        for include in snapshot.worlds[name].includes:
            target = _local_target(include.path, snapshot)
            if target in snapshot.worlds and target != name:
                targets.append(target)
        edges[name] = sorted(set(targets))
    return edges


def check_snapshot(snapshot: Snapshot) -> list[Finding]:
    """Validate a single snapshot for unresolved local paths and composition defects."""
    findings: list[Finding] = []
    for interface_name in sorted(snapshot.interfaces):
        interface = snapshot.interfaces[interface_name]
        for use in interface.uses:
            target = _local_target(use.path, snapshot)
            if (
                _is_local(use.path, snapshot)
                and target
                and target not in snapshot.interfaces
                and target not in snapshot.root_types
            ):
                findings.append(
                    _finding(
                        "WIT014",
                        f"{interface_name}.{target}",
                        f"unresolved package-local use target {use.path!r}",
                        use.span,
                    )
                )
    for world_name in sorted(snapshot.worlds):
        world = snapshot.worlds[world_name]
        used_names: dict[str, str] = {}
        for name in sorted(world.imports):
            used_names[name] = "import"
        for name in sorted(world.exports):
            used_names[name] = "export"
        for use in world.uses:
            target = _local_target(use.path, snapshot)
            if (
                _is_local(use.path, snapshot)
                and target
                and target not in snapshot.interfaces
                and target not in snapshot.root_types
            ):
                findings.append(
                    _finding(
                        "WIT014",
                        f"{world_name}.{target}",
                        f"unresolved package-local use target {use.path!r}",
                        use.span,
                    )
                )
        rename_names: set[str] = set()
        for include in world.includes:
            target = _local_target(include.path, snapshot)
            if (
                _is_local(include.path, snapshot)
                and target
                and target not in snapshot.worlds
                and target not in snapshot.interfaces
            ):
                findings.append(
                    _finding(
                        "WIT014",
                        f"{world_name}.{target}",
                        f"unresolved package-local include target {include.path!r}",
                        include.span,
                    )
                )
            for original, alias in include.renames:
                collision = alias in used_names or alias in rename_names
                if collision:
                    findings.append(
                        _finding(
                            "WIT019",
                            f"{world_name}.{alias}",
                            f"include rename {original} as {alias} collides with a world item",
                            include.span,
                        )
                    )
                rename_names.add(alias)
    edges = _include_edges(snapshot)
    visiting: set[str] = set()
    visited: set[str] = set()

    def walk(node: str) -> None:
        visiting.add(node)
        for target in edges.get(node, []):
            if target in visiting:
                findings.append(
                    _finding(
                        "WIT022",
                        f"{node}->{target}",
                        f"include cycle detected at {target}",
                        snapshot.worlds[node].span,
                    )
                )
            elif target not in visited:
                walk(target)
        visiting.discard(node)
        visited.add(node)

    for name in sorted(edges):
        if name not in visited:
            walk(name)
    return sorted(findings, key=lambda finding: finding.sort_key())


def parse_finding(error: WitError, filename: str) -> Finding:
    """Convert a parse failure into the structural WIT021 finding."""
    span = error.span or Span(filename, 1, 1)
    return _finding(
        "WIT021",
        filename,
        f"{error.kind}: {error.message}",
        span,
    )


def enforce_threshold(findings: list[Finding], threshold: str) -> bool:
    """Return True when at least one finding meets or exceeds the gate threshold."""
    if threshold == "none":
        return False
    minimum = SEVERITY_RANK.get(threshold, 4)
    return any(SEVERITY_RANK.get(item.severity, 4) >= minimum for item in findings)
