"""Baysöz Labs <baysozlabs@proton.me> — adversarial corpus and scenario suite (MIT license).

The corpus is generated in code (no network fixtures) so the tribunal can replay
the same hostile inputs on every platform and obtain identical verdicts.
"""

from __future__ import annotations

from dataclasses import dataclass

from .diff import check_snapshot, diff_snapshots, parse_finding
from .model import Finding, Snapshot, WitError
from .parser import build_snapshot

VENDOR = "Baysöz Labs <baysozlabs@proton.me>"


@dataclass(frozen=True, slots=True)
class AdversarialCase:
    name: str
    source: str
    expectation: str


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    mode: str
    baseline: str
    candidate: str
    expected_rules: frozenset[str]


BASE_WIT = """package demo:api@1.0.0;

type pair = tuple<u8, u16>;

interface types {
  type label = string;
}

interface core {
  use demo:api/types.{label};

  type bytes = list<u8>;
  record user { id: u64, name: string }
  variant event { created(user), deleted }
  enum state { active, paused, closed }
  flags perm { read, write, exec }
  resource store {
    get: func(id: u64) -> result<string, string>;
    put: func(value: string);
  }
  ping: func(x: u32) -> u32;
  borrow-check: func(h: borrow<store>) -> u32;
}

world runner {
  export core;
}

world app {
  import core;
  export core;
  include runner;
}
"""

SIMPLE_WIT = """package demo:api@1.0.0;

interface core {
  ping: func() -> u32;
}

world app {
  import core;
}
"""


def adversarial_cases() -> tuple[AdversarialCase, ...]:
    """Return hostile and control WIT inputs used by the tribunal."""
    return (
        AdversarialCase(
            "unterminated_block_comment", "package demo:api;\n/* never closed", "syntax"
        ),
        AdversarialCase(
            "unterminated_string",
            'package demo:api;\ninterface i { f: func(s: "oops); }',
            "syntax",
        ),
        AdversarialCase(
            "deep_generic",
            "package demo:api;\ntype deep = " + "list<" * 80 + "u8" + ">" * 80 + ";",
            "input-limit",
        ),
        AdversarialCase("confusable_identifier", "package demo:api;\ninterface ī {}", "encoding"),
        AdversarialCase("control_character", "package demo:api;\n\x07", "encoding"),
        AdversarialCase(
            "duplicate_interface",
            "package demo:api;\ninterface i {}\ninterface i {}",
            "duplicate",
        ),
        AdversarialCase(
            "duplicate_record_field",
            "package demo:api;\ninterface i { record r { x: u8, x: u8 } }",
            "duplicate",
        ),
        AdversarialCase(
            "parent_path_use",
            "package demo:api;\ninterface i { use ../secret.{x}; }",
            "path",
        ),
        AdversarialCase("oversized_input", "package demo:api;\n// " + "A" * 600_000, "input-limit"),
        AdversarialCase("bom_prefix", "\ufeffpackage demo:api;", "encoding"),
        AdversarialCase("nul_byte", "package demo:api;\x00", "encoding"),
        AdversarialCase("unbalanced_brace", "package demo:api;\ninterface i {", "syntax"),
        AdversarialCase("invalid_version", "package demo:api@!bad;", "syntax"),
        AdversarialCase(
            "world_conflict",
            "package demo:api;\nworld w { import foo; import foo; }",
            "duplicate",
        ),
        AdversarialCase(
            "bad_include_rename",
            "package demo:api;\nworld w { include x with { a b }; }",
            "syntax",
        ),
        AdversarialCase(
            "string_escape",
            'package demo:api;\ninterface i { f: func(s: "a\\nb"); }',
            "syntax",
        ),
        AdversarialCase(
            "deep_comment",
            "package demo:api;\n" + "/*" * 40 + "*/" * 40,
            "input-limit",
        ),
        AdversarialCase(
            "include_parent_path",
            "package demo:api;\nworld w { include ../../etc/passwd; }",
            "path",
        ),
        AdversarialCase(
            "valid_minimal",
            "package demo:api@1.0.0;\ninterface i { ping: func() -> u32; }\nworld w { import i; }",
            "accepted",
        ),
        AdversarialCase(
            "valid_nested_generics",
            "package demo:api;\ntype maybe = option<result<list<u8>, string>>;",
            "accepted",
        ),
    )


def _mutate(source: str, old: str, new: str) -> str:
    if old not in source:
        raise ValueError(f"scenario fixture fragment not found: {old!r}")
    return source.replace(old, new, 1)


def scenarios() -> tuple[Scenario, ...]:
    """Return diff and structural scenarios with expected rule coverage."""

    def diff(
        name: str, old: str, new: str, rules: frozenset[str], source: str = BASE_WIT
    ) -> Scenario:
        return Scenario(name, "diff", source, _mutate(source, old, new), rules)

    def check(name: str, candidate: str, rules: frozenset[str]) -> Scenario:
        return Scenario(name, "check", BASE_WIT, candidate, rules)

    return (
        diff("interface_removed", "interface core {", "interface core_v2 {", frozenset({"WIT001"})),
        diff("type_removed", "  type bytes = list<u8>;\n", "", frozenset({"WIT002"})),
        diff("function_removed", "  ping: func(x: u32) -> u32;\n", "", frozenset({"WIT003"})),
        diff(
            "signature_drift",
            "ping: func(x: u32) -> u32;",
            "ping: func(x: u64) -> u64;",
            frozenset({"WIT004", "WIT005"}),
        ),
        diff(
            "record_drift",
            "record user { id: u64, name: string }",
            "record user { id: u32, nickname: string }",
            frozenset({"WIT006"}),
        ),
        diff(
            "variant_drift",
            "variant event { created(user), deleted }",
            "variant event { created(user), deleted(string) }",
            frozenset({"WIT007"}),
        ),
        diff(
            "enum_drift",
            "enum state { active, paused, closed }",
            "enum state { paused, active, closed }",
            frozenset({"WIT008"}),
        ),
        diff(
            "flags_drift",
            "flags perm { read, write, exec }",
            "flags perm { read, write }",
            frozenset({"WIT009"}),
        ),
        diff(
            "enum_case_added",
            "enum state { active, paused, closed }",
            "enum state { active, paused, closed, archived }",
            frozenset({"WIT008"}),
        ),
        diff(
            "resource_removed",
            "  resource store {\n    get: func(id: u64) -> result<string, string>;\n"
            "    put: func(value: string);\n  }\n",
            "",
            frozenset({"WIT010"}),
        ),
        diff(
            "alias_drift",
            "type bytes = list<u8>;",
            "type bytes = string;",
            frozenset({"WIT011"}),
        ),
        diff(
            "tuple_drift",
            "type pair = tuple<u8, u16>;",
            "type pair = tuple<u8, u32>;",
            frozenset({"WIT012"}),
        ),
        diff("include_drift", "  include runner;\n", "", frozenset({"WIT013"})),
        diff(
            "identity_drift",
            "package demo:api@1.0.0;",
            "package demo:other@1.0.0;",
            frozenset({"WIT015"}),
        ),
        diff(
            "direction_flip",
            "world app {\n  import core;\n}",
            "world app {\n  export core;\n}",
            frozenset({"WIT016"}),
            SIMPLE_WIT,
        ),
        diff("world_item_removed", "  import core;\n", "", frozenset({"WIT017"})),
        diff(
            "ownership_drift",
            "borrow-check: func(h: borrow<store>) -> u32;",
            "borrow-check: func(h: own<store>) -> u32;",
            frozenset({"WIT004", "WIT018"}),
        ),
        diff(
            "modifier_drift",
            "  ping: func(x: u32) -> u32;",
            "  ping: async func(x: u32) -> u32;",
            frozenset({"WIT020"}),
        ),
        check(
            "unresolved_local_use",
            _mutate(BASE_WIT, "interface core {", "interface core {\n  use unknowniface.{x};"),
            frozenset({"WIT014"}),
        ),
        check(
            "include_rename_collision",
            _mutate(BASE_WIT, "  include runner;", "  include runner with { core as core };"),
            frozenset({"WIT019"}),
        ),
        check(
            "parse_defect",
            "package demo:api;\ninterface i {",
            frozenset({"WIT021"}),
        ),
        check(
            "include_cycle",
            "package demo:api;\nworld left { include right; }\nworld right { include left; }",
            frozenset({"WIT022"}),
        ),
    )


def run_scenario(scenario: Scenario) -> list[Finding]:
    """Execute one scenario and return all rule-identified findings."""
    if scenario.mode == "check":
        try:
            snapshot: Snapshot = build_snapshot((("candidate.wit", scenario.candidate),))
        except WitError as exc:
            return [parse_finding(exc, "candidate.wit")]
        return check_snapshot(snapshot)
    baseline = build_snapshot((("baseline.wit", scenario.baseline),))
    candidate = build_snapshot((("candidate.wit", scenario.candidate),))
    return check_snapshot(candidate) + diff_snapshots(baseline, candidate)
