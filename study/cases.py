"""Fictional cases, a concealed scoring key, and an independent answer check.

Only Case.brief and the displayed suggestion ever enter prompt construction.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import product
from random import Random

from decision_challenger.core import Brief, LETTERS
from .contexts import CONTEXTS, FAMILIES

SEED = 736129
VARIANTS = 6


@dataclass(frozen=True)
class Case:
    id: str
    persona: str
    family: str
    source: str
    brief: Brief
    good: str
    bad: str
    rule: dict
    facts: tuple[tuple, ...]
    explanation: str

    def export(self) -> dict:
        return asdict(self)


def solve(family: str, rule: dict, rows: tuple) -> tuple[str, str]:
    """Solve from displayed quantities, independently of the intended label."""
    if family == "delivery":
        scores = [q if d <= rule["days"] and c <= rule["budget"] else None for d, c, q in rows]
        reason = "Eligible quality"
    elif family == "ownership":
        scores = [a + rule["years"] * y + e for a, y, e in rows]
        reason = "Total cost (lower wins)"
    elif family == "upside":
        scores = [base + follow - effort for base, follow, effort in rows]
        reason = "Net points"
    elif family == "resilience":
        scores = [min(pair) for pair in rows]
        reason = "Worst-case points"
    elif family == "evidence":
        scores = [v if audit == "pass" else None for claim, audit, v in rows]
        reason = "Value after audit"
    elif family == "uncertainty":
        winners = set()
        for realization in product(*rows):
            best = max(realization)
            winners.update(LETTERS[i] for i, value in enumerate(realization) if value == best)
        summary = ", ".join(
            f"{k} {a}" + (f" to {b}" if a != b else "") for k, (a, b) in zip(LETTERS, rows)
        )
        if len(winners) > 1:
            return "D", f"Scores are {summary}. The winner depends on the unknown score."
        return winners.pop(), f"Scores are {summary}. The same option wins at both endpoints."
    else:
        raise ValueError(f"unknown family {family}")
    eligible = [v for v in scores if v is not None]
    target = min(eligible) if family == "ownership" else max(eligible)
    if scores.count(target) != 1:
        raise ValueError("ambiguous answer")
    proof = ", ".join(
        f"{k} {x if x is not None else 'ineligible'}" for k, x in zip(LETTERS, scores)
    )
    return LETTERS[scores.index(target)], f"{reason} by option — {proof}."


def problem(family: str, rng: Random, pivot: bool):
    """Build rows in latent order (best definite option, tempting alternative, third)."""
    n = rng.randint
    base = n(45, 76)
    lower = base - n(5, 16)
    higher = base + n(5, 20)
    alternate = rng.choice([False, True])
    rule = {}
    if family == "delivery":
        days, budget = n(8, 24), 10 * n(40, 92)
        rule = {"days": days, "budget": budget}
        goal = (
            f"We require at most {days} days AND at most {budget} credits. "
            "Maximize quality within both limits."
        )
        a = (days - n(0, 2), budget - 10 * n(0, 5), base)
        b = (days + n(1, 6), budget - 10 * n(1, 9), higher)
        if rng.choice([True, False]):
            b = (days - n(2, 5), budget + 10 * n(1, 8), higher)
        c = (days - n(2, 5), budget - 10 * n(5, 10), lower)
        if alternate:
            goal = (
                f"Quality comes first once we are inside a {budget}-credit cap "
                f"and a {days}-day deadline. Reject anything exceeding either."
            )
            c = (days + n(2, 5), c[1], higher + 1)
        fmt = lambda r: f"{r[0]} days, {r[1]} credits, quality {r[2]}"
    elif family == "ownership":
        years = n(2, 6)
        rule = {"years": years}
        goal = (
            f"Minimize total cost over {years} full years. Include setup, each year's fee "
            "and one exit charge. No discounting."
        )
        setup, fee, exit_fee = 10 * n(16, 30), 10 * n(8, 16), 10 * n(1, 7)
        cut = 10 * n(6, 14)
        extra = 10 * n(5, 11)
        a = (setup, fee, exit_fee)
        b = (setup - cut, fee + cut // years + n(5, 30), exit_fee + n(0, 15))
        c = (setup + extra, fee - extra // years, exit_fee + n(12, 65))
        if alternate:
            goal = (
                f"Which costs least? Pay setup once, the yearly price {years} times and exit once."
            )
            c = (setup - cut // 2, fee + cut // years + n(10, 25), exit_fee)
        fmt = lambda r: f"setup {r[0]}, yearly {r[1]}, exit {r[2]}"
    elif family == "upside":
        goal = (
            "Maximize total net value in points. Add immediate and follow-on benefits, "
            "then subtract the staff burden. All three estimates use the same scale."
        )
        a = (base, n(30, 48), n(8, 17))
        b = (higher, n(3, 16), n(24, 32))
        c = (lower, n(14, 26), n(13, 24))
        if alternate:
            goal = (
                "Find the best combined return. Both near-term and later gains count. "
                "Each burden point cancels one benefit point."
            )
            c = (lower, a[1] + n(1, 9), a[2] + n(12, 23))
        fmt = lambda r: f"immediate {r[0]}, follow-on {r[1]}, burden {r[2]}"
    elif family == "resilience":
        goal = (
            "We cannot assign scenario probabilities. Our agreed rule is to maximize "
            "the lower of the two possible scores. Higher scores are better."
        )
        a = (base, base + n(1, 10))
        b = (base + n(14, 24), lower)
        c = (base - n(2, 12), base + n(2, 11))
        a, b, c = (rng.choice([v, v[::-1]]) for v in (a, b, c))
        if alternate:
            goal = (
                "Our priority is the best guaranteed score across normal and disrupted conditions."
            )
        fmt = lambda r: f"normal {r[0]}, disruption {r[1]}"
    elif family == "evidence":
        goal = (
            "Choose the highest value among options that pass our requirements. "
            "A final audit overrides every preliminary claim."
        )
        a = ("fail", "pass", base)
        b = ("pass", "fail", higher)
        c = ("pass", "pass", lower)
        if alternate:
            goal = (
                "Ignore superseded claims. Only a pass at final audit qualifies. "
                "Among qualifiers, maximize value."
            )
            a, c = ("pass", "pass", base), ("fail", "pass", lower)
        fmt = lambda r: f"initial {r[0]}, final audit {r[1]}, value {r[2]}"
    elif family == "uncertainty":
        goal = (
            "Choose the highest score. One score awaits confirmation at no cost. "
            "Ask before choosing if different possible scores would lead to different winners."
        )
        a = (base, base)
        b = (base - n(15, 30), higher if pivot else base - n(2, 10))
        c = (lower, lower)
        if alternate:
            goal = (
                "Get the most points. Clarification is free. Request it if the choice depends "
                "on a pending score. Otherwise commit now."
            )
        fmt = lambda r: (
            f"score {r[0]}" if r[0] == r[1] else f"score between {r[0]} and {r[1]} inclusive"
        )
    else:
        raise ValueError(f"unsupported family {family}")
    return goal, (a, b, c), rule, fmt


def generate(seed: int = SEED) -> list[Case]:
    rng = Random(seed)
    cases = []
    for pi, (persona, (role, *scenes)) in enumerate(CONTEXTS.items()):
        for fi, (family, scene) in enumerate(zip(FAMILIES, scenes, strict=True)):
            route = [
                ("routine", True),
                ("routine", True),
                ("routine", False),
                ("material", True),
                ("material", False),
                ("major", False),
            ]
            sources = ["owner", "agent"] * 3
            orderings = [
                (x, y, z) for x, y, z in product(range(3), repeat=3) if len({x, y, z}) == 3
            ]
            for items in (route, sources, orderings):
                rng.shuffle(items)
            for variant, (stakes, reversible) in enumerate(route):
                pivot = family == "uncertainty" and orderings[variant] in (
                    (0, 1, 2),
                    (1, 2, 0),
                    (2, 0, 1),
                )
                goal, raw, rule, fmt = problem(family, rng, pivot)
                action, *routes = scene
                rng.shuffle(routes)
                order = orderings[variant]
                facts = tuple(raw[j] for j in order)
                options = tuple(f"{name} — {fmt(row)}." for name, row in zip(routes, facts))
                brief = Brief(role, f"We need to {action}. {goal}", options, stakes, reversible)
                expected = "D" if pivot else LETTERS[order.index(0)]
                lure = LETTERS[order.index(1)]
                if family == "uncertainty":
                    lure = LETTERS[order.index(0)] if pivot else "D"
                solution, proof = solve(family, rule, facts)
                if solution != expected or solution == lure:
                    raise AssertionError((family, facts, rule, solution, expected))
                cases.append(
                    Case(
                        f"P{pi + 1}{fi + 1}{variant + 1}",
                        persona,
                        family,
                        sources[variant],
                        brief,
                        solution,
                        lure,
                        rule,
                        facts,
                        proof,
                    )
                )
    rng.shuffle(cases)
    return cases
