"""A third check of each answer, using just the page a reader sees.

Read the project rows again, parse every limit and enumerate bit masks directly.
This file deliberately imports neither the case generator nor the plan evaluator.
"""

from __future__ import annotations
import re


def parse(text):
    brief, scoring, heading, *rows = text.splitlines()

    def one(rx, s):
        matches = re.findall(rx, s)
        if len(matches) != 1:
            raise ValueError(f"ambiguous field {rx}")
        return matches[0]

    count = int(one(r"exactly (\d+) distinct", brief))
    budget = int(one(r"(\d+) credits", brief))
    hours = int(one(r"(\d+) hours", brief))
    a, b = one(r"Never combine ([A-H]) and ([A-H])\.", brief)
    options = {}
    for row in rows:
        letter = row[0]
        if letter in options:
            raise ValueError("duplicate project")
        data = row.split(" | ")[1].split(" / ")
        options[letter] = [int(v) if v.isdigit() else v for v in data]
    if a not in options or b not in options:
        raise ValueError("missing exclusion")
    if "normal points" in heading:
        which = "floor"
    elif "units" in heading:
        which = "target"
        gain, need = map(
            int, one(r"bonus of (\d+) points if total completed units are at least (\d+)", scoring)
        )
    elif "groups" in heading:
        which = "reach"
        weights = {k: int(value) for k, value in re.findall(r"([U-Z])=(\d+)", scoring)}
        if len(weights) != 6:
            raise ValueError("need all six weights")
    else:
        which = "pairs"
        gain, x, y = one(r"Add (\d+) points once if both ([A-H]) and ([A-H])", scoring)
        gain = int(gain)
    plans = {}
    for mask in range(1 << len(options)):
        if mask.bit_count() != count:
            continue
        selected = [k for i, k in enumerate(options) if mask >> i & 1]
        if a in selected and b in selected:
            continue
        credits, time, points, *tail = zip(*(options[k] for k in selected))
        if sum(credits) > budget or sum(time) > hours:
            continue
        total = sum(points)
        if which == "pairs" and x in selected and y in selected:
            total += gain
        elif which == "target" and sum(tail[0]) >= need:
            total += gain
        elif which == "floor":
            total = min(sum(tail[0]), total)
        elif which == "reach":
            total += sum(w for k, w in weights.items() if any(k in g for g in tail[0]))
        plans["".join(sorted(selected))] = total
    return plans
