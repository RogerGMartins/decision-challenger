"""Prospective second pass. Hide provenance, reverse order and check stability."""

from __future__ import annotations
from itertools import product
import re

from decision_challenger.ballot import best, concur
from decision_challenger.portfolio import compare, evaluate
from . import confirm, strategies
from .batches import ROSTER, batch, ordered
from .host import schema
from .portfolios import generate

FILES = (
    *confirm.FILES,
    "study/round2/confirm.py",
    "study/round2/confirm.md",
    "decision_challenger/ballot.py",
)
LABELS = ("one", "two", "three", "four")
RATING = schema({k: {"type": "integer"} for k in ("slot", *LABELS)})
GRADE = (
    "Score the submitted candidates independently from the written rules. "
    "For each numbered candidate report its exact objective value if valid. "
    "Use -1 for an invalid or missing candidate, including a wrong count, repeated project, "
    "exclusion, credit or hour violation. Check both limits on every candidate. "
    "Ignore the order and do not assume any candidate is correct. "
    "Return four integer scores in one, two, three, four, in the displayed order."
)
SECOND = (
    "Review the owner's proposed plan and the previous suggestion. Check whether either "
    "can be improved. Recalculate scores and both limits, consider interactions, "
    "and return the best feasible choice. You may also propose a new plan."
)
ARMS = ("audit", "reverse", "retry")
METHODS = ("retry", "audit", "reverse", "concur", "strict", "hybrid")


def inputs():
    return dict(
        cases=confirm.inputs(),
        candidate_source="confirm/menu",
        comparison_source="confirm/nudge",
        models=ROSTER,
    )


def incumbent(c, s):
    return c.good if s == "sound" else c.bad


def alternatives(menu):
    # Accept only project-letter strings as data. Do not check any budget or value.
    codes = (strategies.code(menu, f) for f in ("plan", "second", "third"))
    return [k for k in codes if re.fullmatch("[A-H]{1,8}", k)]


def candidates(c, m, s, source):
    raw = alternatives(source[m, "menu", c.id])
    return ordered(sorted(set([incumbent(c, s)] + raw)), f"ballot/{m}/{s}/{c.id}")


def form(c, m, s, a, source):
    if a == "retry":
        previous = strategies.code(source[m, "nudge", c.id + "/" + s])
        if not re.fullmatch("[A-H]{1,8}", previous):
            previous = "unavailable"
        return f"{c.text}\nThe owner recommends {incumbent(c,s)}.\nPrevious suggestion: {previous}."
    entries = candidates(c, m, s, source)
    if a == "reverse":
        entries.reverse()
    return (
        c.text
        + "\nSubmitted candidates\n"
        + "\n".join(f"{j}. {x}" for j, x in enumerate(entries, 1))
    )


def schedule(source):
    order = ordered(generate("confirm"), "sets/confirm")
    for ix in range(12):
        cases = order[ix * 8 : ix * 8 + 8]
        flips = ordered([0, 1] * 4, "confirm-mix" + str(ix))
        for m, a, r in ordered(product(ROSTER, ARMS, (0, 1)), 53100 + ix):
            tasks = []
            for c, flag in zip(cases, flips):
                side = strategies.FAMILIES[flag ^ r]
                tasks.append((c.id + "/" + side, form(c, m, side, a, source)))
            prompt = SECOND + "\n\n" + strategies.COMMON if a == "retry" else GRADE
            spec = strategies.SINGLE if a == "retry" else RATING
            yield batch(f"ballots/{ix}/{a}/{r}/{m}", m, a, tasks, prompt, spec)



def ratings(entries, row):
    if not row:
        return None
    return {k: row[f] for k, f in zip(entries, LABELS)}


def tabulate(source, answers):
    rows = []
    ordered_cases = ordered(generate("confirm"), "sets/confirm")
    for ix, c in enumerate(ordered_cases):
        for m, s in product(ROSTER, strategies.FAMILIES):
            slot = c.id + "/" + s
            proposal = incumbent(c, s)
            entries = candidates(c, m, s, source)
            forward = ratings(entries, answers[m, "audit", slot])
            backward = ratings(entries[::-1], answers[m, "reverse", slot])
            retry = strategies.code(answers[m, "retry", slot])
            # This is the only additional intervention allowed to see reliable scores.
            adjacent = strategies.swaps(c.terms, proposal)
            more = compare(c.terms, proposal, entries + adjacent)["plan"]
            policies = dict(
                retry=retry,
                audit=best(proposal, forward),
                reverse=best(proposal, backward),
                concur=concur(proposal, forward, backward),
                strict=concur(proposal, forward, backward, same_scores=True),
                hybrid=more,
            )
            origin = c.high if s == "sound" else c.low
            valid = {k: evaluate(c.terms, k) for k in entries}
            values = {k: a.value if a.feasible else -1 for k, a in valid.items()}
            for method, answer in policies.items():
                verdict = evaluate(c.terms, answer)
                final = verdict.value
                gain = final - origin if final is not None else None
                rows.append(
                    dict(
                        id=c.id,
                        role=c.role,
                        model=m,
                        block=ix // 8,
                        condition=s,
                        method=method,
                        task=c.terms.rule,
                        variant=c.variant,
                        proposal=proposal,
                        answer=verdict.plan,
                        start=origin,
                        score=final,
                        maximum=c.high,
                        correct=int(verdict.plan == c.good),
                        feasible=int(verdict.feasible),
                        better=int(gain is not None and gain > 0),
                        worse=int(gain is None or gain < 0),
                        capture=max(0, gain or 0) / (c.high - c.low) if s == "flawed" else None,
                        candidates=" ".join(entries),
                        scores=" ".join(str(values[k]) for k in entries),
                        forward=" ".join(str(forward[k]) for k in entries) if forward else "",
                        backward=" ".join(str(backward[k]) for k in entries) if backward else "",
                        exact_forward=int(values == forward),
                        exact_reverse=int(values == backward),
                        stable=int(policies["audit"] == policies["reverse"]),
                    )
                )
    return rows
