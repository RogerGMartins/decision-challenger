"""Verify a proposed order and minimize delivered cost for one interchangeable item."""

from __future__ import annotations

import argparse
from itertools import combinations
import json
from pathlib import Path
import re
import sys


def _integer(number, minimum):
    if type(number) is not int or number < minimum:
        raise ValueError(f"values must be whole numbers of at least {minimum}")


def _fields(row, required):
    if not isinstance(row, dict) or set(row) != set(required):
        raise ValueError("expected these fields only: " + ", ".join(required))


def _check(problem):
    _fields(problem, ("quantity", "deadline", "quotes", "proposal"))
    _integer(problem["quantity"], 1)
    _integer(problem["deadline"], 0)
    quotes = problem["quotes"]
    if not isinstance(quotes, dict) or not 1 <= len(quotes) <= 12:
        raise ValueError("supply between 1 and 12 quotes")
    for code, quote in quotes.items():
        if not isinstance(code, str) or not re.fullmatch("[A-Z]", code):
            raise ValueError("quote IDs must be single capital letters")
        _fields(quote, ("minimum", "capacity", "days", "unit", "fixed"))
        for name, value in quote.items():
            _integer(value, int(name in ("minimum", "capacity")))
        if quote["minimum"] > quote["capacity"]:
            raise ValueError(f"{code} has a minimum above its capacity")
    proposal = problem["proposal"]
    if not isinstance(proposal, dict) or not proposal.keys() <= quotes.keys():
        raise ValueError("proposed quantities must refer to available quotes")
    for value in proposal.values():
        _integer(value, 0)


def _audit(problem, order):
    issues = []
    cost = 0
    count = sum(order.values())
    if count != problem["quantity"]:
        issues.append(f"quantity {count} differs from the required {problem['quantity']}")
    for code, number in sorted(order.items()):
        if number == 0:
            continue
        quote = problem["quotes"][code]
        if not quote["minimum"] <= number <= quote["capacity"]:
            issues.append(f"{code} violates its order limits")
        if quote["days"] > problem["deadline"]:
            issues.append(f"{code} is late by {quote['days'] - problem['deadline']} days")
        cost += quote["fixed"] + number * quote["unit"]
    return {
        "allocation": {k: v for k, v in sorted(order.items()) if v},
        "feasible": not issues,
        "violations": issues,
        "delivered_cost": cost if not issues else None,
    }


def _orders(problem):
    """Enumerate active suppliers, meet minimums, then fill residual capacity cheapest first."""
    quotes = problem["quotes"]
    eligible = sorted(
        (k for k, q in quotes.items() if q["days"] <= problem["deadline"]),
        key=lambda k: (quotes[k]["unit"], k),
    )
    for size in range(1, len(eligible) + 1):
        for selected in combinations(eligible, size):
            order = {k: quotes[k]["minimum"] for k in selected}
            remaining = problem["quantity"] - sum(order.values())
            if remaining < 0:
                continue
            for k in selected:
                extra = min(remaining, quotes[k]["capacity"] - order[k])
                order[k] += extra
                remaining -= extra
            if not remaining:
                yield _audit(problem, order)


def verify_order(problem):
    """Return one optimum, keeping feasible alternatives tied on cost acceptable."""
    _check(problem)
    candidate = _audit(problem, problem["proposal"]) if problem["proposal"] else None
    best = min(_orders(problem), key=lambda opt: opt["delivered_cost"], default=None)
    gap = None
    if best is None:
        verdict = "no_feasible_order"
    elif candidate is None:
        verdict = "solution_found"
    elif not candidate["feasible"]:
        verdict = "infeasible_proposal"
    else:
        gap = candidate["delivered_cost"] - best["delivered_cost"]
        verdict = "cheaper_order" if gap > 0 else "optimal_proposal"
    return {
        "verdict": verdict,
        "proposed": candidate,
        "one_optimum": best,
        "excess_cost_if_feasible": gap,
        "advisory_only": True,
    }


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field or quote")
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path, help="Structured quotes in integer units")
    args = ap.parse_args(argv)
    try:
        problem = json.loads(args.file.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
        print(json.dumps(verify_order(problem), indent=2))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Could not verify the order. {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
