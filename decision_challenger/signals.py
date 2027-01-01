"""Value of an imperfect report with a fee and a cost to change plans.

Two possible states, two possible report outcomes and three available actions.
All numbers are integers. Frequencies are used as the assumed joint law.
Recommendations do not execute a choice or request a report.
"""

from __future__ import annotations
import argparse
from itertools import product
import json
from pathlib import Path
from .quotes import _fields, _integer, _unique

ACTIONS = "ABC"
STRATEGIES = tuple(ACTIONS) + tuple(a + b for a, b in product(ACTIONS, repeat=2))


def validate(data):
    _fields(data, ("current", "switch", "fee", "x", "y", "payoffs"))
    if data["current"] not in tuple(ACTIONS):
        raise ValueError("the current plan should be A, B or C")
    for field in ("switch", "fee"):
        _integer(data[field], 0)
    _fields(data["payoffs"], ACTIONS)
    for values in (data["x"], data["y"], *data["payoffs"].values()):
        if not isinstance(values, list) or len(values) != 2:
            raise ValueError("each pair must have two entries in state order")
        for v in values:
            _integer(v, 0)
    if not sum(data["x"]) or not sum(data["y"]):
        raise ValueError("each report outcome must have positive frequency")


def calculate(data):
    """Optimize each branch on its own conditional distribution."""
    validate(data)
    current = data["current"]
    scale = sum(data["x"]) + sum(data["y"])

    def group(freq):
        return {
            k: sum(n * (v - data["switch"] * (k != current)) for n, v in zip(freq, pay))
            for k, pay in data["payoffs"].items()
        }

    def best(vals):
        return max((current, *ACTIONS), key=vals.get)

    x = group(data["x"])
    y = group(data["y"])
    immediate = {k: x[k] + y[k] for k in ACTIONS}
    direct = best(immediate)
    contingent = best(x) + best(y)
    gross = x[contingent[0]] + y[contingent[1]]
    reported = gross - scale * data["fee"]
    purchase = reported > immediate[direct]
    final = max(immediate[direct], reported)
    return dict(
        current=current,
        observations=scale,
        current_total=immediate[current],
        immediate_totals=immediate,
        best_immediate=direct,
        totals_if_x=x,
        totals_if_y=y,
        best_after_report=contingent,
        best_after_report_total=reported,
        report_break_even_fee=(gross - immediate[direct]) / scale,
        report_gain_over_immediate=(reported - immediate[direct]) / scale,
        best_total=final,
        recommended=contingent if purchase else direct,
        action="check" if purchase else "keep" if direct == current else "revise",
        gain_over_current=(final - immediate[current]) / scale,
        advisory_only=True,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    args = p.parse_args(argv)
    try:
        data = json.loads(args.file.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
        print(json.dumps(calculate(data), indent=2))
    except (ValueError, OSError, RecursionError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
