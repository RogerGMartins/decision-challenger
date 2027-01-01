"""Independently recover pack terms from headers and the visible update language."""

from __future__ import annotations

import re
from decision_challenger import cartons
from . import packing

KEYS = {
    "units per pack": "pack",
    "min packs": "low",
    "max packs": "max",
    "delivery day": "day",
    "price per pack": "price",
    "freight": "freight",
}


def decode(source):
    opening, change, rules, header, *data = source.splitlines()
    names = [KEYS[k] for k in header.split(" | ")[1:]]
    if len(set(names)) != 6:
        raise ValueError("expected six distinct columns")
    quantity, day = map(int, re.findall(r"\d+", opening))
    (fee,) = map(int, re.findall(r"\d+", change))
    if "strictly lower" not in change or "freight once" not in rules:
        raise ValueError("unexpected fee or order rules")
    offers = {}
    for line in data:
        if line.startswith("Final corrections"):
            q = re.fullmatch(
                r"Final corrections replace earlier figures\. Reduce ([A-F])'s posted price by (\d+) credits per pack\. ([A-F]) has three fewer packs available than shown\. ([A-F])'s confirmed delivery is day (\d+)\.",
                line,
            )
            if q is None:
                raise ValueError("unexpected correction")
            p, n, c, d, date = q.groups()
            offers[p]["price"] -= int(n)
            offers[c]["max"] -= 3
            offers[d]["day"] = int(date)
        else:
            key, *values = line.split(" | ")
            if key in offers:
                raise ValueError("repeated supplier")
            offers[key] = dict(zip(names, map(int, values), strict=True))
    if set(offers) != set("ABCDEF"):
        raise ValueError("missing terms")
    return dict(quantity=quantity, deadline=day, change=fee, offers=offers)


def verify():
    for c in packing.generate():
        if decode(c.source) != c.terms:
            raise ValueError(f"prose mismatch on {c.id}")
        best = cartons.minimum(c.terms)
        if best != c.optimal or packing.invoice(c.terms, best) != c.low:
            raise ValueError("independent packing solvers disagree")
        for s in ("flawed", "sound"):
            old = c.current(s)
            result = cartons.review(c.terms, old)
            expect = c.optimal if s == "flawed" else c.sound
            if result["recommended"] != expect:
                raise ValueError("wrong net outcome")
            if not result["current"]["feasible"]:
                raise ValueError("invalid proposal")
            if result["current"]["invoice"] != packing.invoice(c.terms, old):
                raise ValueError("invoice mismatch")
            net = result["net_saving_if_switched"]
            if s == "flawed" and net <= 0:
                raise ValueError("no available improvement")
            if s == "sound":
                if c.guard == "tie" and (net != 0 or c.sound == c.optimal):
                    raise ValueError("tie condition failed")
                if c.guard == "net" and (net >= 0 or c.sound == c.optimal):
                    raise ValueError("fee condition failed")
                if c.guard == "lowest" and (net != 0 or c.sound != c.optimal):
                    raise ValueError("lowest condition failed")
    return len(packing.generate())
