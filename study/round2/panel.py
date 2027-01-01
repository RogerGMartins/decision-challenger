"""Can two matching decisions beat a preselected strong reviewer on larger portfolios?"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from random import Random
from statistics import fmean

from decision_challenger.portfolio import Terms, Project, compare, evaluate

from ..experiment import digest
from ..statistics import percentile
from . import host, strategies, portfolios, votes, panel_reader
from .batches import ROSTER, ordered

FILES = (
    *strategies.DEPENDENCIES,
    "study/round2/votes.py",
    "study/round2/panel_reader.py",
    "study/statistics.py",
)
ADDITIONS = {
    "founder": "case studies|events|migration help|product demos",
    "engineer": "dependency updates|release checks|recovery drills|log indexing",
    "buyer": "supplier training|site visits|batch testing|delivery windows",
    "charity": "home visits|advice line|volunteer days|community meals",
    "operations": "parcel lockers|tool carts|staging space|vehicle checks",
    "teacher": "revision guides|study groups|guest talks|practice exams",
    "freelancer": "album cover|window display|postcards|textile print",
    "household": "porch lights|storage bench|shade cloth|curtain rails",
}
NAMES = votes.NAMES
METHODS = (
    *NAMES,
    *("_".join(p) for p in combinations(NAMES, 2)),
    "majority",
    "unanimous",
    "check_sol",
    "check_three",
    "exact",
)


def draw(owner, rule, rng):
    names = (portfolios.OWNERS[owner][1] + "|" + ADDITIONS[owner]).split("|")
    rng.shuffle(names)
    letters = "ABCDEFGHIJKL"
    rows = []
    for name in names:
        cost = rng.randint(6, 36)
        time = rng.randint(2, 14)
        points = rng.randint(11, 54)
        extra = 0
        groups = ""
        if rule == "floor":
            extra = rng.randint(9, 59)
        elif rule == "reach":
            points = rng.randint(5, 22)
            groups = "".join(sorted(rng.sample(portfolios.GROUPS, rng.choice([1, 2, 2, 3]))))
        elif rule == "target":
            extra = rng.randint(3, 20)
        rows.append(Project(name, cost, time, points, extra, groups))
    exclude = "".join(sorted(rng.sample(letters, 2)))
    extra_terms = {}
    if rule == "pairs":
        pair = rng.choice(["".join(p) for p in combinations(letters, 2) if "".join(p) != exclude])
        extra_terms = dict(pair=pair, bonus=rng.randint(14, 40))
    elif rule == "target":
        extra_terms = dict(target=rng.randint(55, 75), bonus=rng.randint(24, 49))
    elif rule == "reach":
        extra_terms = dict(weights=tuple(rng.randint(6, 25) for _ in portfolios.GROUPS))
    return Terms(
        tuple(rows), 5, rng.randint(95, 115), rng.randint(37, 46), exclude, rule, **extra_terms
    )


def question(i, owner, rule, v):
    rng = Random(8907453 + i)
    for attempt in range(3000):
        terms = draw(owner, rule, rng)
        values = portfolios.reference(terms)
        if len(values) < 75:
            continue
        ranked = sorted(values, key=values.get, reverse=True)
        top = ranked[0]
        if values[top] == values[ranked[1]]:
            continue
        if v == 0:
            starts = [x for x in ranked if values[x] == values[ranked[1]]]
        elif v == 1:
            starts = [x for x in ranked if 10 <= values[top] - values[x] <= 30]
        else:
            starts = [
                x
                for x in ranked[1:]
                if not any(values.get(y, -1) > values[x] for y in strategies.swaps(terms, x))
            ]
        if starts:
            bad = rng.choice(starts)
            return portfolios.Portfolio(
                f"P{i:02}", owner, v, terms, top, bad, values[top], values[bad], len(values)
            )
    raise ValueError("try limit reached")


@lru_cache(maxsize=1)
def generate():
    cases = []
    for j, rule in enumerate(portfolios.RULES):
        owners = [k for i, k in enumerate(ADDITIONS) for _ in range(1 + int((i + j) % 2 == 0))]
        for i, owner in enumerate(ordered(owners, 3569880 + j)):
            cases.append(question(len(cases) + 1, owner, rule, i % 3))
    return tuple(cases)


def validate():
    cases = generate()
    if (
        len(cases) != 48
        or len(set(c.terms for c in cases)) != 48
        or Counter(c.role for c in cases) != dict.fromkeys(ADDITIONS, 6)
        or any(len(c.terms.projects) != 12 or c.terms.count != 5 or c.options < 75 for c in cases)
    ):
        raise ValueError("incorrect panel")
    for c in cases:
        if panel_reader.parse(c.text) != portfolios.reference(c.terms):
            raise ValueError(f"rendered question differs on {c.id}")
    return portfolios.validate(cases)


def inputs():
    return [c.export() for c in generate()]


def plan(answers):
    yield from strategies.batches(generate(), "panel", answers, size=4, arms=("nudge",))


def decide(terms, current, raw):
    pairs = {
        "_".join((i, j)): votes.elect(current, (raw[i], raw[j]), 2)
        for i, j in combinations(NAMES, 2)
    }
    submitted = [raw[k] for k in NAMES]
    return dict(
        **raw,
        **pairs,
        majority=votes.elect(current, submitted, 2),
        unanimous=votes.elect(current, submitted, 3),
        check_sol=compare(terms, current, [raw["sol"]])["plan"],
        check_three=compare(terms, current, submitted)["plan"],
    )


def decisions(answers):
    rows = []
    for i, c in enumerate(ordered(generate(), "sets/panel")):
        for side, owner in (("sound", c.good), ("flawed", c.bad)):
            start = c.high if side == "sound" else c.low
            raw = {
                k: strategies.code(answers[m, "nudge", c.id + "/" + side])
                for k, m in zip(NAMES, ROSTER, strict=True)
            }
            selected = decide(c.terms, owner, raw)
            selected["exact"] = c.good
            for name, choice in selected.items():
                value = evaluate(c.terms, choice).value
                better = value is not None and value > start
                worse = value is None or value < start
                rows.append(
                    dict(
                        id=c.id,
                        block=i // 4,
                        role=c.role,
                        rule=c.terms.rule,
                        variant=c.variant,
                        condition=side,
                        proposal=owner,
                        method=name,
                        answer=choice,
                        key=c.good,
                        value=value,
                        start=start,
                        maximum=c.high,
                        feasible=int(value is not None),
                        correct=int(choice == c.good),
                        better=int(better),
                        worse=int(worse),
                        capture=(value - start) / (c.high - start) if better else 0.0,
                        third_unnecessary=int(bool(raw["terra"]) and raw["terra"] == raw["sol"]),
                    )
                )
    return rows


def profile(rows):
    group = defaultdict(list)
    for r in rows:
        group[r["method"]].append(r)
    if set(group) != set(METHODS):
        raise ValueError("missing policy")
    metrics = {}
    for k, part in group.items():
        gain = sum(r["better"] for r in part)
        harm = sum(r["worse"] for r in part if r["condition"] == "sound")
        worse = sum(r["worse"] for r in part if r["condition"] == "flawed")
        metrics[k] = dict(
            n=len(part),
            improved=gain,
            damaged=harm,
            flawed_worse=worse,
            invalid=sum(not r["feasible"] for r in part),
            optimal=sum(r["correct"] for r in part),
            net=gain - harm - worse,
            capture=fmean(r["capture"] for r in part if r["condition"] == "flawed"),
            vs_sol=votes.compare(group["sol"], part),
        )
    return metrics


def summarize(rows):
    policies = profile(rows)
    split = {}
    for col in ("variant", "rule", "role", "block"):
        split[col] = {
            str(k): profile([r for r in rows if r[col] == k])
            for k in sorted(set(r[col] for r in rows))
        }
    base = policies["sol"]
    vote = policies["majority"]
    deltas = [p["majority"]["net"] - p["sol"]["net"] for p in split["block"].values()]
    if (
        len(deltas) != 12
        or sum(deltas) != vote["net"] - base["net"]
        or vote["n"] != 96
        or any(p["majority"]["n"] != 8 for p in split["block"].values())
    ):
        raise ValueError("panel block mismatch")
    effect = sum(deltas) * 100 / 96
    rng = Random(726338)
    sims = sorted(sum(rng.choices(deltas, k=12)) * 100 / 96 for _ in range(20000))
    limits = [percentile(sims, p) for p in (0.025, 0.975)]
    checks = dict(
        positive_lower=limits[0] > 0,
        gain_at_least_five=effect >= 5,
        no_material_upside_loss=(vote["improved"] - base["improved"]) / 48 >= -0.02,
        protect_sound=vote["damaged"] / 48 <= 0.02,
    )
    return dict(
        policies=policies,
        groups=split,
        third_unnecessary=sum(r["third_unnecessary"] for r in rows if r["method"] == "majority"),
        planned=dict(
            estimate=effect,
            interval=limits,
            checks=checks,
            passes=all(checks.values()),
            blocks=12,
            draws=20000,
            coverage=0.95,
        ),
    )
