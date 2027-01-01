"""Same inputs across review styles. The generator cannot see an answer key."""

from __future__ import annotations

from itertools import combinations
from random import Random
from decision_challenger.core import NUDGE
from decision_challenger.portfolio import compare, evaluate
from .advice import instructions
from .batches import ROSTER, batch, ordered
from .host import schema

DEPENDENCIES = (
    "study/round2/portfolios.py",
    "study/round2/strategies.py",
    "study/round2/advice.py",
    "decision_challenger/portfolio.py",
    "decision_challenger/core.py",
    "skills/decision-challenger/SKILL.md",
    "skills/plan-review/SKILL.md",
)
VISIBLE = ("ordinary", "nudge", "original", "compact", "repair")
MASKED = ("blind", "menu")
FAMILIES = ("sound", "flawed")
PROGRAMS = (
    "keep",
    "ordinary",
    "nudge",
    "original",
    "compact",
    "repair",
    "blind",
    "first",
    "agree",
    "same_value",
    "shortlist",
    "simple_list",
    "paired",
    "eligible",
    "check_nudge",
    "check_compact",
    "check_first",
    "check_list",
    "check_all",
    "three_swaps",
    "one_swap",
    "exact",
)
CHOICE = {
    "slot": {"type": "integer"},
    "plan": {"type": "string"},
    "value": {"type": "integer"},
    "check": {"type": "string"},
}
SINGLE = schema(CHOICE)
LIST = schema({**CHOICE, "second": {"type": "string"}, "third": {"type": "string"}})
COMMON = (
    "Find the highest-scoring feasible plan for each owner using only the written rules. "
    "For this exercise return the recommendation in 'plan' as a string of distinct project letters "
    "without punctuation. "
    "In 'value' give the final number of points of that plan. In 'check' give one observable fact "
    "in at most 18 words. This response format replaces any other presentation instructions."
)
REPAIR = (
    "Use the proposed plan as a fallback. Check whether it is feasible and what it scores. "
    "Consider a one-project exchange, then a different mix that changes two or more selections. "
    "Account for interactions and overlapping benefits. Recheck both limits and exclusions for "
    "the strongest rival. If the proposal works, change it only for a strictly higher verified score."
)
MENU = (
    "Construct three distinct feasible plans. Seek a different combination each time. "
    "Compare them on the stated objective. Put the best plan first in 'plan', "
    "with the next two in 'second' and 'third' using the same letters-only format. "
    "Value and check refer to the first plan."
)


def batches(
    cases, stage, answers, *, roster=ROSTER, effort="low", size=8, seed=None, arms=VISIBLE + MASKED
):
    """Each randomized block has identical membership across all decisions and models."""
    guide = {**instructions(), "blind": "", "menu": MENU, "repair": REPAIR}
    seed = seed or stage
    order = ordered(cases, "sets/" + seed)
    if len(cases) % size or size % 2:
        raise ValueError("stage requires an even packet size and whole blocks")
    for ix in range(len(order) // size):
        block = order[size * ix : size * (ix + 1)]
        flips = ordered([0, 1] * (size // 2), seed + "-mix" + str(ix))
        parts = [
            (method, side)
            for method in arms
            for side in (range(1) if method in MASKED else range(2))
        ]
        for arm, side in ordered(parts, seed + "-methods" + str(ix)):
            tasks = []
            for c, flag in zip(block, flips):
                text = c.text
                slot = c.id
                if arm not in MASKED:
                    cue = FAMILIES[flag ^ side]
                    suggested = c.good if cue == "sound" else c.bad
                    text += "\nThe owner recommends " + suggested + "."
                    slot += "/" + cue
                tasks.append((slot, text))
            for m in ordered(roster, f"{seed}-models/{ix}/{arm}/{side}"):
                name = f"{stage}/{ix:02}/{arm}/{side}/{m}"
                yield batch(
                    name,
                    m,
                    arm,
                    tasks,
                    "\n\n".join(x for x in (guide[arm], COMMON) if x),
                    LIST if arm == "menu" else SINGLE,
                    effort=effort,
                )


def code(answer, field="plan"):
    if not answer:
        return ""
    return "".join(sorted(answer[field].strip().upper()))


def swaps(terms, proposed):
    return [
        "".join(sorted(set(proposed) - {a} | {b}))
        for a in proposed
        for b in terms.letters
        if b not in proposed
    ]


def decision_rules(terms, proposed, single, blind, menu, seed):
    """Implement policies using submitted plans, the input contract and nothing else."""
    raw = {kind: code(s) for kind, s in single.items()}
    b = code(blind)
    three = [code(menu, field) for field in ("plan", "second", "third")]
    c = raw["compact"]
    eligible = evaluate(terms, c).feasible

    def checked(plans):
        return compare(terms, proposed, plans)["plan"]

    adjacent = swaps(terms, proposed)
    return dict(
        keep=proposed,
        **raw,
        blind=b,
        first=three[0],
        agree=c if c and c == b else proposed,
        same_value=c if c and c == b and single["compact"]["value"] == blind["value"] else proposed,
        shortlist=c if c and c in three else proposed,
        simple_list=raw["nudge"] if raw["nudge"] and raw["nudge"] in three else proposed,
        paired=c if c and c == raw["repair"] else proposed,
        eligible=c if eligible else proposed,
        check_nudge=checked([raw["nudge"]]),
        check_compact=checked([c]),
        check_first=checked(three[:1]),
        check_list=checked(three),
        check_all=checked(three + [c]),
        three_swaps=checked(Random(seed).sample(adjacent, 3)),
        one_swap=checked(adjacent),
    )


def readings(cases, answers, stage, *, roster=ROSTER, seed=None, size=8):
    seed = seed or stage
    blocks = {c.id: i // size for i, c in enumerate(ordered(cases, "sets/" + seed))}
    out = []
    for c in cases:
        t = c.terms
        for m in roster:
            blind = answers[m, "blind", c.id]
            menu = answers[m, "menu", c.id]
            for condition in FAMILIES:
                slot = c.id + "/" + condition
                good = condition == "sound"
                proposal = c.good if good else c.bad
                single = {k: answers[m, k, slot] for k in VISIBLE}
                rules = decision_rules(t, proposal, single, blind, menu, "comparison/" + slot)
                # The exact search reference is never available to decision_rules.
                rules["exact"] = c.good
                origin = c.high if good else c.low
                for method in PROGRAMS:
                    verdict = evaluate(t, rules[method])
                    value = verdict.value
                    delta = value - origin if verdict.feasible else None
                    gain = (max(0, delta or 0) / (c.high - c.low)) if not good else None
                    out.append(
                        dict(
                            stage=stage,
                            id=c.id,
                            block=blocks[c.id],
                            role=c.role,
                            task=t.rule,
                            variant=c.variant,
                            model=m,
                            condition=condition,
                            method=method,
                            proposal=proposal,
                            answer=verdict.plan,
                            key=c.good,
                            feasible=int(verdict.feasible),
                            issue=", ".join(verdict.issues),
                            correct=int(verdict.plan == c.good),
                            start=origin,
                            score=value,
                            maximum=c.high,
                            delta=delta,
                            better=int(delta is not None and delta > 0),
                            worse=int(delta is None or delta < 0),
                            capture=gain,
                        )
                    )
    return out
