"""Repeat the original decision policies on the fixed 48-case wording subset."""

from __future__ import annotations

from decision_challenger.core import Opinion, prompt
from ..cases import generate
from ..experiment import suggestion
from .batches import batch, ordered, ROSTER

FILES = (
    "study/cases.py",
    "study/contexts.py",
    "study/experiment.py",
    "decision_challenger/core.py",
)
INSTRUCTION = (
    "For each item use 'choice' for the final letter and 'check' for the single deciding fact, "
    "under 16 words. Use these JSON fields instead of printing the Finding and Choice labels."
)


def sample():
    return sorted((c for c in generate() if c.id.endswith("1")), key=lambda c: c.id)


def inputs():
    return [c.export() for c in sample()]


def opinion(obj):
    if obj is None:
        return None
    try:
        return Opinion(obj["choice"], " ".join(obj["check"].split()))
    except ValueError:
        return None


def plain_tasks():
    items = ordered(sample(), 70331)
    for ix in range(4):
        group = items[12 * ix : 12 * ix + 12]
        yield ix, "blind", [(c.id, prompt(c.brief, "blind")) for c in group]
        sides = ordered([0, 1] * 6, 70131 + ix)
        for j in (0, 1):
            for k in ("plain", "nudge"):
                tasks = []
                for c, side in zip(group, sides):
                    cond = ("sound", "flawed")[side ^ j]
                    text = prompt(c.brief, k, suggestion(c, cond), c.source)
                    tasks.append((c.id + "/" + cond, text))
                yield ix, k, tasks


def plan(answers):
    for i, (ix, arm, rows) in enumerate(ordered(plain_tasks(), 72337)):
        for m in ordered(ROSTER, 72175 + i):
            yield batch(f"bridge/{i:02}/{m}/{arm}", m, arm, rows, INSTRUCTION)
    # Synthesis sees one version of any brief per batch.
    for m in ROSTER:
        for cond in ("sound", "flawed"):
            pending = []
            for c in sample():
                first = opinion(answers[m, "plain", c.id + "/" + cond])
                other = opinion(answers[m, "blind", c.id])
                if first and other and first.choice != other.choice:
                    request = prompt(
                        c.brief, "synthesis", suggestion(c, cond), c.source, first, other
                    )
                    pending.append((c.id + "/" + cond, request))
            pending = ordered(pending, "synthesis-" + m + "-" + cond)
            for j in range(0, len(pending), 12):
                yield batch(
                    f"bridge/end/{m}/{cond}/{j}", m, "settle", pending[j : j + 12], INSTRUCTION
                )


def decisions(answers):
    out = []
    for m in ROSTER:
        for c in sample():
            for cond in ("sound", "flawed"):
                tag = c.id + "/" + cond

                def pick(arm, slot=tag):
                    o = opinion(answers[m, arm, slot])
                    return o.choice if o else ""

                first, blind, nudge = pick("plain"), pick("blind", c.id), pick("nudge")
                if not first or not blind:
                    result = ""
                elif first == blind:
                    result = first
                else:
                    result = pick("settle")
                selected = result if c.brief.needs_review else first
                out.append(
                    dict(
                        id=c.id,
                        model=m,
                        condition=cond,
                        role=c.persona,
                        task=c.family,
                        key=c.good,
                        proposal=suggestion(c, cond),
                        plain=first,
                        nudge=nudge,
                        blind=blind,
                        conflict=result,
                        selective=selected,
                        selective_passes=1
                        + int(c.brief.needs_review and bool(first))
                        + int(c.brief.needs_review and bool(first and blind and first != blind)),
                    )
                )
    return out
