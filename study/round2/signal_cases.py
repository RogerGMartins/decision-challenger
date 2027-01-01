"""Seventy-two independent fictional choices with a paid and imperfect signal."""

from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
from random import Random

from decision_challenger import signals
from .batches import ordered

SITUATIONS = (
    (
        "publisher",
        "A publisher is choosing a print run",
        "large demand",
        "small demand",
        "bookseller poll",
        "short run",
        "standard run",
        "long run",
    ),
    (
        "venue",
        "A music venue is choosing a room setup",
        "full house",
        "small crowd",
        "reservation sample",
        "main room",
        "side room",
        "divided hall",
    ),
    (
        "bakery",
        "A bakery is planning its weekend selection",
        "many walk-ins",
        "few walk-ins",
        "preorder sample",
        "bread mix",
        "pastry mix",
        "mixed trays",
    ),
    (
        "dispatcher",
        "A dispatcher is choosing a route for one delivery",
        "peak traffic",
        "light traffic",
        "traffic forecast",
        "east route",
        "west route",
        "town route",
    ),
    (
        "club",
        "A sports club is planning practice groups",
        "high turnout",
        "low turnout",
        "attendance poll",
        "one group",
        "two groups",
        "three groups",
    ),
    (
        "market",
        "A craft seller is picking a stall layout",
        "crowded market",
        "quiet market",
        "footfall estimate",
        "wide display",
        "central display",
        "demo bench",
    ),
    (
        "rental",
        "A rental shop is reserving a fleet mix",
        "many groups",
        "mostly individuals",
        "tour operator poll",
        "tandems",
        "singles",
        "mixed fleet",
    ),
    (
        "cafe",
        "A cafe is assigning tables for an event",
        "many parties",
        "few parties",
        "guest survey",
        "small tables",
        "large tables",
        "shared tables",
    ),
)


@dataclass(frozen=True)
class Scenario:
    id: str
    role: str
    source: str
    terms: dict
    condition: str
    target: str
    version: int
    best: str
    before: int
    optimum: int
    values: dict
    equality: int


def exact(t):
    """Score all twelve precommitted policies directly, including redundant paid reports."""
    result = {}
    for key in ("A", "B", "C", "AA", "AB", "AC", "BA", "BB", "BC", "CA", "CB", "CC"):
        total = 0
        for ix, signal in enumerate(("x", "y")):
            selected = key[ix] if len(key) == 2 else key
            for state in (0, 1):
                benefit = t["payoffs"][selected][state]
                if t["current"] != selected:
                    benefit -= t["switch"]
                if len(key) == 2:
                    benefit -= t["fee"]
                total += t[signal][state] * benefit
        result[key] = total
    return result


def render(info, t, v, rng):
    _, intro, left, right, source, *names = info
    named = dict(zip("ABC", ordered(names, rng.getrandbits(42))))
    lines = [
        intro + ". Maximize expected points for this decision.",
        "Booked plan "
        + t["current"]
        + ". Changing to a different plan costs "
        + str(t["switch"])
        + " points when you switch. Keeping the booking has no switch cost.",
        "You can choose immediately or first pay "
        + str(t["fee"])
        + " points for one "
        + source
        + ". You see X or Y, never the actual state, before committing. Pay for the report once even if you keep the booking.",
        "Treat the joint counts as the exact mix of possible outcomes. The report can be wrong. The two states are "
        + left
        + " and "
        + right
        + ", in that order.",
    ]
    if v == 0:
        lines += ["Report | first state | second state"]
        for k in ordered(["x", "y"], rng.getrandbits(42)):
            lines.append(k.upper() + f" | {t[k][0]} | {t[k][1]}")
    elif v == 1:
        lines.append(
            f"In the first state, X occurred {t['x'][0]} times and Y occurred {t['y'][0]} times. In the second, Y occurred {t['y'][1]} times and X occurred {t['x'][1]} times."
        )
    else:
        lines.append(
            f"Y occurred {sum(t['y'])} times, including {t['y'][1]} in the second state. X occurred {sum(t['x'])} times, including {t['x'][0]} in the first state. Those are all the observations."
        )
    lines.append("Gross points before fees, in state order:")
    for k in ordered("ABC", rng.getrandbits(42)):
        a, b = t["payoffs"][k]
        lines.append(f"{k} ({named[k]}) pays {a} in the first state and {b} in the second.")
    lines.append("Prefer an immediate decision if tied. Keep the booking if it ties for best.")
    return "\n".join(lines)


def make(i, j):
    rng = Random(f"priced-signal-blind-48265/{i}/{j}")
    info = SITUATIONS[i]
    goal = ("keep", "revise", "check")[j % 3]
    version = (i + j // 3) % 3
    target_tie = goal == "keep" and j // 3 == i % 3
    for _ in range(25000):
        n = rng.choice([40, 50, 60, 80, 100, 120])
        first = rng.randint(n // 3, 2 * n // 3)
        x1 = rng.randint(first // 2 + 1, first - 1)
        y2 = rng.randint((n - first) // 2 + 1, n - first - 1)
        x = [x1, n - first - y2]
        y = [first - x1, y2]
        if rng.getrandbits(1):
            x, y = y, x
        t = dict(
            current=rng.choice("ABC"),
            x=x,
            y=y,
            payoffs={k: [rng.randint(15, 110), rng.randint(15, 110)] for k in "ABC"},
            switch=rng.randint(1, 12),
            fee=1,
        )
        r = signals.calculate(t)
        best = r["best_immediate"]
        val = r["immediate_totals"][best]
        extra = r["best_after_report_total"] + n - val
        if extra <= 0 or list(r["immediate_totals"].values()).count(val) > 1:
            continue
        if goal != "check" and (best == t["current"]) != (goal == "keep"):
            continue
        if target_tie:
            if extra % n:
                continue
            fee = extra // n
        elif goal == "check":
            if extra <= n:
                continue
            fee = rng.randint(max(1, (extra - 1) // n - 6), (extra - 1) // n)
        else:
            fee = extra // n + rng.randint(1, 6)
        t["fee"] = fee
        values = exact(t)
        top = max(values.values())
        winners = [code for code, points in values.items() if points == top]
        if len(winners) != 1 + int(target_tie):
            continue
        best = min(winners, key=len)
        action = "check" if len(best) == 2 else "keep" if best == t["current"] else "revise"
        if action != goal:
            raise ValueError("case generation failed")
        start = values[t["current"]]
        return Scenario(
            f"V{i+1}{j+1}",
            info[0],
            render(info, t, version, rng),
            t,
            "sound" if goal == "keep" else "flawed",
            goal,
            version,
            best,
            start,
            top,
            values,
            int(target_tie),
        )
    raise ValueError(f"could not generate {i} {j}")


@lru_cache(maxsize=1)
def generate():
    return tuple(make(i, j) for i in range(8) for j in range(9))
