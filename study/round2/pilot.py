"""Development comparison and deterministic selection of a model-only rule."""

from __future__ import annotations

from .portfolios import generate
from .strategies import DEPENDENCIES, batches, readings

FILES = DEPENDENCIES
# Ties prefer fewer readings, then the fixed order below.
POOL = (
    "compact",
    "repair",
    "original",
    "blind",
    "first",
    "agree",
    "same_value",
    "shortlist",
    "simple_list",
    "paired",
)


def inputs():
    return [c.export() for c in generate("pilot")]


def plan(answers):
    yield from batches(generate("pilot"), "pilot", answers)


def decisions(answers):
    return readings(generate("pilot"), answers, "pilot")


def select(rows):
    scores = {}
    for k in POOL:
        sample = [r for r in rows if r["method"] == k]
        if len(sample) != 192:
            raise ValueError("selection requires complete pilot")
        plus = sum(r["better"] for r in sample)
        minus = sum(r["worse"] for r in sample)
        scores[k] = dict(improve=plus, harm=minus, criterion=plus - 2 * minus)
    return dict(selected=max(POOL, key=lambda k: scores[k]["criterion"]), scores=scores)
