"""Independent objective functions for new studies."""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
from functools import lru_cache
import gzip
from itertools import combinations, product
import json
from math import isclose
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parents[2]
MODEL = ("gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.3-astra")
SIDES = ("sound", "flawed")
CHECKS = dict(
    confirm=("nudge", "compact", "check_list"),
    revision=("nudge", "compact", "screen_compact", "solve"),
    signal=("nudge", "change", "ledger", "solve"),
)


def require(test, message):
    if not test:
        raise ValueError(f"independent audit: {message}")


def project_values(t):
    labels = "ABCDEFGHIJKLMNOPQRST"[: len(t["projects"])]
    items = dict(zip(labels, t["projects"]))
    values = {}
    for selected in combinations(labels, t["count"]):
        if t["exclude"] and all(k in selected for k in t["exclude"]):
            continue
        q = [items[k] for k in selected]
        if sum(p["cost"] for p in q) > t["budget"] or sum(p["hours"] for p in q) > t["hours"]:
            continue
        first = sum(p["points"] for p in q)
        extra = sum(p["extra"] for p in q)
        if t["rule"] == "floor":
            first = min(first, extra)
        elif t["rule"] == "target":
            first += t["bonus"] * (extra >= t["target"])
        elif t["rule"] == "pairs":
            first += t["bonus"] * all(k in selected for k in t["pair"])
        else:
            require(t["rule"] == "reach", "unknown objective")
            for k, weight in zip("UVWXYZ", t["weights"], strict=True):
                if any(k in p["groups"] for p in q):
                    first += weight
        values["".join(selected)] = first
    return values


def read_terms(item):
    if not item:
        return None
    t = {k: item[k] for k in ("quantity", "deadline", "change")}
    if not 1 <= t["quantity"] <= 1000 or min(t["deadline"], t["change"]) < 0:
        return None
    offers = {}
    for k in "ABCDEF":
        d = {
            field: item[k + "_" + field]
            for field in ("pack", "low", "max", "day", "price", "freight")
        }
        if min(d.values()) < 0 or not (1 <= d["low"] <= d["max"] and d["pack"] > 0):
            return None
        offers[k] = d
    return dict(**t, offers=offers)


def bill(t, order):
    if t is None or order is None:
        return None
    count = amount = 0
    for key, q in order.items():
        if not q:
            continue
        o = t["offers"][key]
        if o["day"] > t["deadline"] or not o["low"] <= q <= o["max"]:
            return None
        count += q * o["pack"]
        amount += o["freight"] + q * o["price"]
    return amount if count == t["quantity"] else None


def cheapest(t):
    """Top-down cost recursion with a separate state for each suffix."""
    items = [o for o in t["offers"].values() if o["day"] <= t["deadline"]]

    @lru_cache(None)
    def rec(i, left):
        if not left:
            return 0
        if i == len(items):
            return float("inf")
        q = items[i]
        best = rec(i + 1, left)
        for n in range(q["low"], min(q["max"], left // q["pack"]) + 1):
            remainder = rec(i + 1, left - n * q["pack"])
            best = min(best, remainder + q["freight"] + n * q["price"])
        return best

    return rec(0, t["quantity"])


def signal_scores(t):
    """Expand a cell into its count, net payout and fee for all 12 strategies.

    Policy order resolves ties. Favor a direct strategy, then keeping the
    booking in each branch. This handles ties even on erroneous transcripts.
    """
    booked = t["current"]
    choices = booked + "ABC".replace(booked, "")
    plans = [*choices] + ["".join(p) for p in product(choices, repeat=2)]
    totals = {}
    for decision in plans:
        parts = decision if len(decision) == 2 else decision * 2
        price = t["fee"] if len(decision) == 2 else 0
        total = 0
        for chosen, freq in zip(parts, (t["x"], t["y"]), strict=True):
            cost = price + (t["switch"] if chosen != booked else 0)
            for count, earnings in zip(freq, t["payoffs"][chosen], strict=True):
                total += count * (earnings - cost)
        totals[decision] = total
    return totals


def copied_choice(row, booked):
    if not row or row.get("current", "").strip().upper() != booked:
        return booked
    vals = [row[k] for k in row if k not in ("current", "slot")]
    if len(vals) != 12 or any(type(v) is not int or v < 0 for v in vals):
        return booked
    pairs = {k: [row[k + "1"], row[k + "2"]] for k in "abcxy"}
    if 0 in (sum(pairs["x"]), sum(pairs["y"])):
        return booked
    terms = dict(
        current=booked,
        switch=row["switch"],
        fee=row["fee"],
        x=pairs["x"],
        y=pairs["y"],
        payoffs={k.upper(): pairs[k] for k in "abc"},
    )
    totals = signal_scores(terms)
    return max(totals, key=totals.get)
