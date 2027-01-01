"""Disagreement about costs. Separate observed transcriptions and stress cases."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from hashlib import sha256
from itertools import product
import json

from decision_challenger import robust
from ..run import ROOT
from . import packing, revision
from .batches import ROSTER
from .host import MODELS
from .measures import group


SOURCES = (
    "study/round2/uncertainty.py",
    "study/round2/uncertainty.md",
    "decision_challenger/robust.py",
)


def choices(first, second, booking):
    a = revision.select(first, booking, optimize=True)
    b = revision.select(second, booking, optimize=True)
    change = booking
    if first is not None and second is not None:
        result = robust.review((first, second), booking)
        if result["status"] == "revise":
            change = result["recommended"]
    return dict(
        solve=a,
        agree=a if first and first == second else booking,
        match=a if a == b else booking,
        robust=change,
    )


def result(c, side, label, selection, **data):
    before = c.current(side)
    amount, better, worse, tie = revision.score(c.terms, before, selection)
    initial = packing.invoice(c.terms, before)
    minimum = c.low + c.terms["change"] if side == "flawed" else initial
    return dict(
        id=c.id,
        condition=side,
        method=label,
        **data,
        proposal=revision.display(before),
        choice=revision.display(selection),
        start=initial,
        cost=amount,
        better=int(better),
        worse=int(worse),
        tie_override=int(tie),
        feasible=int(amount is not None),
        correct=int(selection == (c.optimal if side == "flawed" else c.sound)),
        capture=(initial - amount) / (initial - minimum) if better else 0,
    )


def observed(answers):
    out = []
    for c, m in product(packing.generate(), MODELS):
        a, b = [revision.terms(answers[k, "extract", c.id]) for k in (m, revision.OTHERS[m])]
        flag = "missing" if a is None or b is None else "agree" if a == b else "disagree"
        for side in ("flawed", "sound"):
            for label, plan in choices(a, b, c.current(side)).items():
                out.append(
                    result(
                        c,
                        side,
                        label,
                        plan,
                        model=m,
                        reading=flag,
                        first_right=int(a == c.terms),
                        second_right=int(b == c.terms),
                    )
                )
    return out


def changes(terms):
    for key, field in [(None, "change"), *product(packing.CODES, ("price", "freight"))]:
        for sign in (-1, 1):
            pair = []
            for divisor in (5, 10):
                t = deepcopy(terms)
                values = t if key is None else t["offers"][key]
                initial = values[field]
                values[field] = max(0, initial + sign * ((initial + divisor - 1) // divisor))
                if t == terms:
                    raise ValueError("perturbation did not alter the amount")
                pair.append(t)
            yield key or "", field, sign, *pair


def stress():
    out = []
    for c in packing.generate():
        for key, field, sign, altered, biased in changes(c.terms):
            for side in ("flawed", "sound"):
                current = c.current(side)
                methods = choices(altered, c.terms, current)
                replay = robust.review((altered, biased), current)
                methods["shared"] = (
                    replay["recommended"] if replay["status"] == "revise" else current
                )
                for label, plan in methods.items():
                    out.append(
                        result(
                            c,
                            side,
                            label,
                            plan,
                            offer=key,
                            field=field,
                            sign=sign,
                            same_wrong=int(altered == biased),
                        )
                    )
    return out


def summarize(actual, simulated):
    def tab(rows):
        def rates(part):
            starts = group(part, "condition")
            sound, flawed = starts["sound"], starts["flawed"]
            if len(sound) != len(flawed):
                raise ValueError("imbalanced starting decisions")
            return dict(
                per_start=len(sound),
                improved=sum(r["better"] for r in flawed),
                damaged=sum(r["worse"] for r in sound),
                flawed_worse=sum(r["worse"] for r in flawed),
                capture=sum(r["capture"] for r in flawed) / len(flawed),
                tie_overrides=sum(r["tie_override"] for r in part),
                correct=sum(r["correct"] for r in part),
                invalid=sum(1 - r["feasible"] for r in part),
            )

        return {k: rates(part) for k, part in group(rows, "method").items()}

    def split(items, key):
        return {str(k): tab(part) for k, part in group(items, key).items()}

    primary = [r for r in actual if r["model"] in ROSTER]
    observed = dict(
        all=tab(actual),
        primary=tab(primary),
        reading=split(actual, "reading"),
        primary_reading=split(primary, "reading"),
        models=split(actual, "model"),
    )
    artificial = dict(
        all=tab(simulated),
        field=split(simulated, "field"),
        direction=split(simulated, "sign"),
        identical_wrong=sum(
            r["same_wrong"]
            for r in simulated
            if r["method"] == "shared" and r["condition"] == "sound"
        ),
    )
    return dict(observed=observed, stress=artificial)
