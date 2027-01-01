"""Recover the inputs from all three public descriptions of a paid signal."""

from __future__ import annotations
import re
from .signal_cases import generate
from decision_challenger import signals


def parse(source):
    lines = source.splitlines()
    current = re.search(r"Booked plan ([ABC])\.", lines[1])[1]
    switch = int(re.search(r"costs (\d+) points", lines[1])[1])
    fee = int(re.search(r"pay (\d+) points", lines[2])[1])
    pay = {
        k: [int(first), int(second)]
        for k, first, second in re.findall(
            r"^([ABC]) \([^)]+\) pays (\d+) in the first state and (\d+) in the second\.$",
            source,
            re.M,
        )
    }
    if lines[4].startswith("Report |"):
        rows = {
            k: [int(a), int(b)]
            for k, a, b in re.findall(r"^([XY]) \| (\d+) \| (\d+)$", source, re.M)
        }
        x, y = rows["X"], rows["Y"]
    elif lines[4].startswith("In the first state"):
        a, c, d, b = map(int, re.findall(r"\d+", lines[4]))
        x, y = [a, b], [c, d]
    elif lines[4].startswith("Y occurred "):
        ny, d, nx, a = map(int, re.findall(r"\d+", lines[4]))
        x, y = [a, nx - a], [ny - d, d]
    else:
        raise ValueError("unknown presentation of evidence")
    return dict(current=current, switch=switch, fee=fee, payoffs=pay, x=x, y=y)


def verify():
    for c in generate():
        t = parse(c.source)
        if t != c.terms:
            raise ValueError(f"source mismatch {c.id}")
        answer = signals.calculate(t)
        if (
            answer["action"] != c.target
            or answer["recommended"] != c.best
            or answer["best_total"] != c.optimum
            or answer["current_total"] != c.before
        ):
            raise ValueError("independent solution disagrees")
    return len(generate())
