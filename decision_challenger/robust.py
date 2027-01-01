"""Compare a proposed change against two possible sets of order terms.

Review only. The caller should verify that at least one full set of terms is
correct. The order is never placed, changed or communicated to a supplier.
"""

from __future__ import annotations
import argparse
import json
from pathlib import Path

from . import cartons
from .quotes import _unique


def signature(order):
    return tuple(sorted(cartons.normalize(order).items()))


def review(sheets, current, alternatives=None):
    """Rank proposed and invoice-minimizing replacements by worst net gain.

    Both readings must refer to the same order and supplier codes. If they
    disagree about the required quantity, or either makes the booking
    infeasible, stop for a check before suggesting a change.
    """
    if not isinstance(sheets, (tuple, list)) or len(sheets) != 2:
        raise ValueError("supply two complete sets of terms")
    for sheet in sheets:
        cartons.validate(sheet)
    if sheets[0]["offers"].keys() != sheets[1]["offers"].keys():
        raise ValueError("supplier codes differ between readings")
    if alternatives is None:
        alternatives = []
    if not isinstance(alternatives, list):
        raise ValueError("alternatives should be a list of allocations")
    starting = [cartons.audit(t, current) for t in sheets]
    for option in alternatives:
        cartons.audit(sheets[0], option)
    base = dict(current=starting, advisory_only=True, terms_differ=sheets[0] != sheets[1])
    if not all(s["feasible"] for s in starting):
        return dict(**base, status="clarify", recommended=None, candidates=[], minimum_saving=None)
    plans = [cartons.minimum(t) for t in sheets] + alternatives
    options = sorted({signature(p) for p in plans if p is not None} - {signature(current)})
    rows = []
    for key in options:
        plan = dict(key)
        evaluated = [cartons.compare(t, current, plan) for t in sheets]
        savings = [e["net_saving_if_switched"] for e in evaluated]
        floor = min(savings) if None not in savings else None
        rows.append(
            dict(
                order=plan,
                net_savings=savings,
                minimum_saving=floor,
                acceptable=floor is not None and floor > 0,
                issues=[e["candidate"]["issues"] for e in evaluated],
            )
        )
    good = [r for r in rows if r["acceptable"]]
    winner = max(
        good, key=lambda row: (row["minimum_saving"], sum(row["net_savings"])), default=None
    )
    return dict(
        **base,
        status="revise" if winner else "keep",
        recommended=winner["order"] if winner else cartons.normalize(current),
        candidates=rows,
        minimum_saving=winner["minimum_saving"] if winner else 0,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    args = p.parse_args(argv)
    try:
        data = json.loads(args.file.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
        if not isinstance(data, dict) or set(data) not in (
            {"sheets", "current"},
            {"sheets", "current", "alternatives"},
        ):
            raise ValueError("supply sheets, current and optional alternatives")
        if "alternatives" in data and not isinstance(data["alternatives"], list):
            raise ValueError("supply a list of alternatives")
        print(json.dumps(review(**data), indent=2))
    except (OSError, ValueError, RecursionError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
