"""Baysöz Labs <baysozlabs@proton.me> — published rule catalog (MIT license).

Every rule is implemented by the diff or structural checker and is exercised by
the built-in adversarial scenarios used by the Supreme Grand Jury Tribunal.
"""

from __future__ import annotations

from dataclasses import dataclass

SEVERITY_RANK = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


@dataclass(frozen=True, slots=True)
class Rule:
    id: str
    title: str
    severity: str
    rationale: str
    remedy: str


RULES: tuple[Rule, ...] = (
    Rule(
        "WIT001",
        "Interface removed",
        "critical",
        "Consumers importing the interface can no longer build against the world.",
        "Keep a deprecated shim interface until all consumers migrate.",
    ),
    Rule(
        "WIT002",
        "Type removed",
        "critical",
        "Imported type names are compile-time and ABI dependencies of bindings.",
        "Retain the type as an alias or keep it exported in a compatibility interface.",
    ),
    Rule(
        "WIT003",
        "Function removed",
        "critical",
        "Removing a function breaks every binding that calls it.",
        "Keep the function as a deprecated forwarder and version the interface.",
    ),
    Rule(
        "WIT004",
        "Parameter ABI drift",
        "critical",
        "Canonical ABI parameter layout changed, so existing guests decode wrong bytes.",
        "Add a new function name instead of mutating an existing signature.",
    ),
    Rule(
        "WIT005",
        "Result ABI drift",
        "critical",
        "Return layout changed, causing truncated or misinterpreted results.",
        "Introduce a versioned function with the new result type.",
    ),
    Rule(
        "WIT006",
        "Record shape drift",
        "high",
        "Record field names and field layouts are part of the generated bindings contract.",
        "Add fields through a new record type or preserve field order and types.",
    ),
    Rule(
        "WIT007",
        "Variant shape drift",
        "critical",
        "Variant cases drive exhaustive matches and canonical ABI discriminant meaning.",
        "Append cases only in a new major interface version.",
    ),
    Rule(
        "WIT008",
        "Enum case drift",
        "high",
        "Enum discriminants are positional; reordering silently changes wire values.",
        "Never reorder or remove enum cases; create a new enum for a new value set.",
    ),
    Rule(
        "WIT009",
        "Flags drift",
        "high",
        "Flag bit positions and word count change the serialized bitset.",
        "Only append flags; keep stable positions for all existing cases.",
    ),
    Rule(
        "WIT010",
        "Resource or method removed",
        "critical",
        "Resource handles and their methods are part of the exported world surface.",
        "Keep the resource and methods until a coordinated major version bump.",
    ),
    Rule(
        "WIT011",
        "Type alias representation drift",
        "high",
        "Aliases resolve to concrete canonical ABI types in generated code.",
        "Preserve the alias target or introduce a separately named type.",
    ),
    Rule(
        "WIT012",
        "Tuple arity or element drift",
        "high",
        "Tuple layout has no field names, so arity changes corrupt payload decoding.",
        "Model the payload as a record with named fields instead.",
    ),
    Rule(
        "WIT013",
        "World include drift",
        "high",
        "Included worlds are flattened into the composed world; removal drops imports and exports.",
        "Keep the included world or inline the inherited items explicitly.",
    ),
    Rule(
        "WIT014",
        "Unresolved same-package dependency",
        "high",
        "A use or include path points at a package-local interface absent from the snapshot.",
        "Add the missing WIT file or correct the interface path.",
    ),
    Rule(
        "WIT015",
        "Package identity drift",
        "critical",
        "Changing namespace or package name changes the component type identifier.",
        "Treat renaming as a new package and publish a migration shim.",
    ),
    Rule(
        "WIT016",
        "Import/export direction flipped",
        "critical",
        "A name moving between import and export reverses the data flow of a component.",
        "Add a new name for the opposite direction instead of flipping.",
    ),
    Rule(
        "WIT017",
        "World interface removed",
        "critical",
        "A removed world import or export changes the composed component type.",
        "Keep the world item and mark it deprecated in documentation.",
    ),
    Rule(
        "WIT018",
        "Resource ownership drift",
        "high",
        "borrow<T> and own<T> have different canonical ABI handle semantics and lifetimes.",
        "Preserve ownership or add a separate method with the new ownership mode.",
    ),
    Rule(
        "WIT019",
        "Conflicting world item",
        "medium",
        "Two imports or exports resolving to one name make composition ambiguous.",
        "Rename one item or use an explicit include rename.",
    ),
    Rule(
        "WIT020",
        "Modifier drift",
        "medium",
        "async and static modifiers change generated method dispatch and calling convention.",
        "Add a new method instead of changing the modifier.",
    ),
    Rule(
        "WIT021",
        "Structural parse defect",
        "critical",
        "Invalid or adversarial WIT cannot produce trustworthy bindings.",
        "Fix the source syntax or reject the untrusted input before compilation.",
    ),
    Rule(
        "WIT022",
        "Include cycle",
        "high",
        "Cyclic world includes make composition non-terminating or ambiguous.",
        "Break the cycle by extracting shared items into a leaf interface.",
    ),
)

RULES_BY_ID = {rule.id: rule for rule in RULES}
