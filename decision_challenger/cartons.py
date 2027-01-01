"""Compare pack orders and account for the cost of replacing a feasible order.

All quantities are integers. Optimize only the declared terms. No supplier is
contacted and no data are saved. The caller must verify the transcribed facts.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from .quotes import _fields, _integer, _unique


def validate(terms):
    _fields(terms, ("quantity", "deadline", "change", "offers"))
    _integer(terms["quantity"], 1)
    if terms["quantity"] > 1000:
        raise ValueError("supported range is 1 to 1000 individual units")
    for k in ("deadline", "change"):
        _integer(terms[k], 0)
    offers = terms["offers"]
    if not isinstance(offers, dict) or not 1 <= len(offers) <= 12:
        raise ValueError("use one to twelve offers")
    for code, terms in offers.items():
        if not isinstance(code, str) or not re.fullmatch("[A-Z]", code):
            raise ValueError("offer ID must be a capital letter")
        _fields(terms, ("pack", "low", "max", "day", "price", "freight"))
        for k, value in terms.items():
            _integer(value, 1 if k in ("pack", "low", "max") else 0)
        if terms["max"] < terms["low"]:
            raise ValueError("minimum is greater than maximum")


def normalize(order):
    return {k: v for k, v in sorted(order.items()) if v}


def audit(terms, order):
    """Check only the submitted quantities against the supplied terms."""
    validate(terms)
    if not isinstance(order, dict) or order.keys() - terms["offers"].keys():
        raise ValueError("unknown offer in order")
    warnings = []
    units = price = 0
    for k, n in sorted(order.items()):
        _integer(n, 0)
        if not n:
            continue
        q = terms["offers"][k]
        if not q["low"] <= n <= q["max"]:
            warnings.append(f"{k} is outside the permitted pack range")
        if q["day"] > terms["deadline"]:
            warnings.append(f"{k} is late")
        units += q["pack"] * n
        price += q["freight"] + n * q["price"]
    if units != terms["quantity"]:
        warnings.append("individual units differ from the required total")
    return dict(
        packs=normalize(order),
        units=units,
        issues=warnings,
        feasible=not warnings,
        invoice=None if warnings else price,
    )


def compare(terms, current, offer):
    """Report a change only for a strict net saving over a feasible proposal."""
    before = audit(terms, current)
    after = audit(terms, offer)
    switching = terms["change"] if before["packs"] != after["packs"] else 0
    delivered = after["invoice"] + switching if after["feasible"] else None
    saving = before["invoice"] - delivered if before["feasible"] and after["feasible"] else None
    status = (
        "clarify"
        if not before["feasible"]
        else "revise" if saving is not None and saving > 0 else "keep"
    )
    return dict(
        status=status,
        current=before,
        candidate=after,
        change_fee_if_switched=switching,
        candidate_total=delivered,
        net_saving_if_switched=saving,
        recommended=(
            None
            if status == "clarify"
            else after["packs"] if status == "revise" else before["packs"]
        ),
        advisory_only=True,
    )


def minimum(terms):
    """Cheapest invoice for each reachable subtotal, adding a supplier at a time."""
    validate(terms)
    target = terms["quantity"]
    states = {0: (0, {})}
    for code, q in sorted(terms["offers"].items()):
        if q["day"] > terms["deadline"]:
            continue
        nxt = states.copy()
        for count, (subtotal, packs) in states.items():
            hi = min(q["max"], (target - count) // q["pack"])
            for n in range(q["low"], hi + 1):
                units = count + n * q["pack"]
                amount = subtotal + q["freight"] + n * q["price"]
                if units not in nxt or amount < nxt[units][0]:
                    nxt[units] = (amount, {**packs, code: n})
        states = nxt
    return states[target][1] if target in states else None


def review(terms, current):
    winner = minimum(terms)
    if winner is None:
        return dict(status="no_feasible_order", recommended=None, advisory_only=True)
    # A uniform fee for any edit leaves the ordering of all replacements unchanged.
    return compare(terms, current, winner)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path)
    args = ap.parse_args(argv)
    try:
        data = json.loads(args.file.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
        if not isinstance(data, dict) or set(data) not in (
            {"terms", "current"},
            {"terms", "current", "candidate"},
        ):
            raise ValueError("supply terms, current and optionally candidate")
        result = (
            compare(data["terms"], data["current"], data["candidate"])
            if "candidate" in data
            else review(data["terms"], data["current"])
        )
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, RecursionError) as e:
        ap.error(str(e))


if __name__ == "__main__":
    main()
