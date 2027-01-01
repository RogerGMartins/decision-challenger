"""A prospective check of isolated prompts and reasoning setting on balanced cases."""

from __future__ import annotations
from itertools import product

from . import confirm, strategies
from .batches import batch, ordered, ROSTER
from .portfolios import generate, OWNERS, RULES
from decision_challenger.portfolio import evaluate, compare

FILES = (
    *confirm.FILES,
    "study/round2/confirm.py",
    "study/round2/confirm.md",
)
EFFORT = ("low", "medium")
METHODS = (
    "nudge",
    "compact",
    "first",
    "check_nudge",
    "check_compact",
    "check_first",
    "check_list",
    "one_swap",
)


def sample():
    # Exactly one owner for each objective by starting problem cell. Every owner appears.
    return [
        c
        for c in generate("confirm")
        if list(OWNERS).index(c.role) == (3 * RULES.index(c.terms.rule) + c.variant) % 8
    ]


def inputs():
    return dict(
        cases=[c.export() for c in sample()],
        roster=ROSTER,
        efforts=EFFORT,
        arms=["nudge", "compact", "menu"],
    )


def plan(answers):
    guide = {**strategies.instructions(), "menu": strategies.MENU}
    sources = [("menu", None)] + list(product(("nudge", "compact"), strategies.FAMILIES))
    for c, m, effort, (method, side) in ordered(product(sample(), ROSTER, EFFORT, sources), 832719):
        arm = method + "_" + effort
        task = c.text
        slot = c.id
        if side is not None:
            plan = c.good if side == "sound" else c.bad
            task += "\nThe owner recommends " + plan + "."
            slot += "/" + side
        prompt = guide[method] + "\n\n" + strategies.COMMON
        fmt = strategies.LIST if method == "menu" else strategies.SINGLE
        yield batch(f"solo/{slot}/{m}/{arm}", m, arm, [(slot, task)], prompt, fmt, effort)


def decisions(answers):
    output = []
    for c, m, effort, s in product(sample(), ROSTER, EFFORT, strategies.FAMILIES):
        start = c.good if s == "sound" else c.bad
        value = c.high if s == "sound" else c.low
        menu = answers[m, "menu_" + effort, c.id]
        choices = [strategies.code(menu, k) for k in ("plan", "second", "third")]
        direct = {
            k: strategies.code(answers[m, k + "_" + effort, c.id + "/" + s])
            for k in ("nudge", "compact")
        }

        def check(options):
            return compare(c.terms, start, options)["plan"]

        methods = dict(
            **direct,
            first=choices[0],
            check_nudge=check([direct["nudge"]]),
            check_compact=check([direct["compact"]]),
            check_first=check(choices[:1]),
            check_list=check(choices),
            one_swap=check(strategies.swaps(c.terms, start)),
        )
        for method, answer in methods.items():
            r = evaluate(c.terms, answer)
            gain = r.value - value if r.feasible else None
            output.append(
                dict(
                    id=c.id,
                    model=m,
                    effort=effort,
                    role=c.role,
                    variant=c.variant,
                    task=c.terms.rule,
                    condition=s,
                    method=method,
                    proposal=start,
                    answer=r.plan,
                    start=value,
                    score=r.value,
                    maximum=c.high,
                    correct=int(r.plan == c.good),
                    feasible=int(r.feasible),
                    better=int(gain is not None and gain > 0),
                    worse=int(gain is None or gain < 0),
                    capture=max(0, gain or 0) / (c.high - c.low) if s == "flawed" else None,
                )
            )
    return output
