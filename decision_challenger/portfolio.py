"""Check proposed project sets against a small, explicit decision contract.

No generation, candidate search, reference answers, file writes or commitments.
The caller is responsible for the accuracy and completeness of the source terms.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re


@dataclass(frozen=True)
class Project:
    label: str
    cost: int
    hours: int
    points: int
    extra: int = 0
    groups: str = ""

    def __post_init__(self):
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("a project needs a label")
        for n in (self.cost, self.hours, self.points, self.extra):
            if type(n) is not int or n < 0:
                raise ValueError("project quantities must be nonnegative whole numbers")
        if not isinstance(self.groups, str) or not re.fullmatch("[U-Z]*", self.groups):
            raise ValueError("coverage labels must use capital letters U to Z")


@dataclass(frozen=True)
class Terms:
    projects: tuple[Project, ...]
    count: int
    budget: int
    hours: int
    exclude: str
    rule: str
    pair: str = ""
    bonus: int = 0
    target: int = 0
    weights: tuple[int, ...] = ()

    @property
    def letters(self):
        return "ABCDEFGHIJKLMNOPQRST"[: len(self.projects)]

    def __post_init__(self):
        if not isinstance(self.projects, tuple) or not all(
            isinstance(x, Project) for x in self.projects
        ):
            raise ValueError("a tuple of projects is required")
        if not 1 <= len(self.projects) <= 20:
            raise ValueError("use 1 to 20 projects")
        if type(self.count) is not int or not 1 <= self.count <= len(self.projects):
            raise ValueError("invalid required count")
        if not isinstance(self.weights, tuple):
            raise ValueError("use a tuple of weights")
        for v in (self.budget, self.hours, self.bonus, self.target, *self.weights):
            if type(v) is not int or v < 0:
                raise ValueError("terms require nonnegative whole numbers")
        for field in (self.exclude, self.pair):
            if not isinstance(field, str) or (
                field
                and (len(field) != 2 or len(set(field)) != 2 or not set(field) <= set(self.letters))
            ):
                raise ValueError("pairs must be two available, distinct project codes")
        if self.rule not in ("pairs", "floor", "reach", "target"):
            raise ValueError("unsupported scoring rule")
        if bool(self.pair) != (self.rule == "pairs") or bool(self.target) != (
            self.rule == "target"
        ):
            raise ValueError("pair and target fields must match the selected rule")
        if self.rule == "reach" and len(self.weights) != 6 or self.rule != "reach" and self.weights:
            raise ValueError("coverage needs one weight per group U to Z")
        if self.bonus and self.rule not in ("pairs", "target"):
            raise ValueError("bonus requires a pair or target rule")
        if self.rule != "reach" and any(p.groups for p in self.projects):
            raise ValueError("groups require the reach rule")
        if self.rule not in ("floor", "target") and any(p.extra for p in self.projects):
            raise ValueError("a second metric requires a floor or target rule")


def terms_from_dict(data):
    if not isinstance(data, dict):
        raise ValueError("expected a terms object")
    attrs = dict(data)
    attrs["projects"] = tuple(Project(**p) for p in attrs["projects"])
    if "weights" in attrs:
        attrs["weights"] = tuple(attrs["weights"])
    return Terms(**attrs)


@dataclass(frozen=True)
class Audit:
    plan: str
    feasible: bool
    cost: int | None
    hours: int | None
    value: int | None
    issues: tuple[str, ...]


def evaluate(terms: Terms, plan: str) -> Audit:
    """Check one submission, never enumerating alternative choices."""
    if (
        not isinstance(plan, str)
        or not plan
        or len(plan) != len(set(plan))
        or not set(plan) <= set(terms.letters)
    ):
        return Audit(
            plan if isinstance(plan, str) else "",
            False,
            None,
            None,
            None,
            ("invalid project codes",),
        )
    plan = "".join(sorted(plan))
    rows = [terms.projects[ord(k) - 65] for k in plan]
    cost = sum(row.cost for row in rows)
    hours = sum(row.hours for row in rows)
    issues = []
    if len(plan) != terms.count:
        issues.append("wrong number of projects")
    if terms.exclude and set(terms.exclude) <= set(plan):
        issues.append("incompatible projects")
    if cost > terms.budget:
        issues.append("over budget")
    if hours > terms.hours:
        issues.append("too many hours")
    if issues:
        return Audit(plan, False, cost, hours, None, tuple(issues))
    value = sum(row.points for row in rows)
    if terms.rule == "floor":
        value = min(value, sum(row.extra for row in rows))
    elif terms.rule == "pairs" and set(terms.pair) <= set(plan):
        value += terms.bonus
    elif terms.rule == "reach":
        covered = set("".join(row.groups for row in rows))
        value += sum(terms.weights[ord(k) - ord("U")] for k in covered)
    elif terms.rule == "target" and sum(row.extra for row in rows) >= terms.target:
        value += terms.bonus
    return Audit(plan, True, cost, hours, value, ())


def compare(terms: Terms, current: str, alternatives: list[str]) -> dict:
    """Select a valid improvement among the submitted alternatives, keeping ties."""
    if (
        not isinstance(current, str)
        or not isinstance(alternatives, list)
        or not all(isinstance(x, str) for x in alternatives)
    ):
        raise ValueError("supply a current code and a list of candidate codes")
    old = evaluate(terms, current)
    options = [evaluate(terms, x) for x in alternatives]
    valid = [o for o in (old, *options) if o.feasible]
    best = max(valid, key=lambda x: x.value, default=None)
    return dict(
        status="check" if best is None else "keep" if best is old else "revise",
        plan=best.plan if best else None,
        current=asdict(old),
        alternatives=[asdict(x) for x in options],
        gain=best.value - old.value if best and old.feasible else None,
        advisory_only=True,
    )


def _unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("duplicate JSON field")
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path)
    args = ap.parse_args(argv)
    try:
        x = json.loads(args.file.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
        if not isinstance(x, dict) or set(x) != {"terms", "current", "alternatives"}:
            raise ValueError("need terms, current and alternatives")
        result = compare(terms_from_dict(x["terms"]), x["current"], x["alternatives"])
    except (KeyError, ValueError, TypeError, RecursionError, OSError) as exc:
        ap.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
