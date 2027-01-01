"""Separate judging a proposed change from reading terms and searching for savings."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from itertools import product

from decision_challenger.quotes import verify_order
from . import advice
from .batches import batch, ordered
from .host import MODELS, schema
from .quoteset import CODES, FIELDS, direct_cost, generate

FILES = (
    "study/round2/quoteset.py",
    "study/round2/advice.py",
    "decision_challenger/quotes.py",
    *advice.FILES,
)
INT = {"type": "integer"}
ALLOCATE = schema(dict(slot=INT, **{k: INT for k in CODES}, charge=INT, check={"type": "string"}))
SHEET = schema(
    dict(slot=INT, quantity=INT, deadline=INT, **{f"{k}_{f}": INT for k in CODES for f in FIELDS})
)
DIRECT = (
    "Choose the best order. You may keep the proposed allocation or replace it. "
    "Give the final integer quantity for each supplier in A, B, C and D. "
    "Use zero for unused suppliers. Give total delivered credits in charge and "
    "one checkable comparison or constraint in check (at most 18 words)."
)
EXTRACT = (
    "Transcribe each final order requirement and each supplier's effective terms after "
    "all updates. Use quantity for exact order size, deadline for last acceptable day, "
    "minimum and capacity for the inclusive bounds of a positive order, days for delivery "
    "day, unit for final price per unit, and fixed for the one-time shipping fee. "
    "Include every supplier, even if late. Do not make or recommend any purchases."
)
POLICIES = (
    "keep",
    "nudge",
    "compact",
    "screen_nudge",
    "screen_compact",
    "solve",
    "agree",
    "one_corrupt",
    "shared_corrupt",
    "gold",
)
PAIRS = {m: MODELS[(i + 1) % len(MODELS)] for i, m in enumerate(MODELS)}


def inputs():
    return dict(
        jobs=[asdict(c) for c in generate()],
        pairs=PAIRS,
        rules=advice.instructions(),
        modes=POLICIES,
    )


def display(order):
    return ", ".join(f"{k}={order.get(k,0)}" for k in CODES)


def instructions(c, side):
    return (
        c.document + "\nProposed quantities: " + display(c.good if side == "sound" else c.bad) + "."
    )


def plan(answers):
    scripts = advice.instructions()
    cases = ordered(generate(), 879314)
    for i in range(8):
        four = cases[4 * i : 4 * i + 4]
        flags = ordered(["sound", "flawed"] * 2, 369721 + i)
        calls = [(a, r) for a in ("nudge", "compact") for r in (0, 1)] + [("extract", 0)]
        for m, (a, r) in ordered(product(MODELS, calls), 918152 + i):
            key = f"suppliers/{i}/{m}/{a}/{r}"
            if a == "extract":
                yield batch(key, m, a, [(c.id, c.document) for c in four], EXTRACT, SHEET)
                continue
            sides = flags if r == 0 else ["flawed" if s == "sound" else "sound" for s in flags]
            yield batch(
                key,
                m,
                a,
                [(c.id + "/" + s, instructions(c, s)) for c, s in zip(four, sides)],
                scripts[a] + "\n\n" + DIRECT,
                ALLOCATE,
            )


def unpack(row):
    if row is None:
        return None
    sheet = dict(
        quantity=row["quantity"],
        deadline=row["deadline"],
        quotes={k: {f: row[k + "_" + f] for f in FIELDS} for k in CODES},
    )
    try:
        verify_order(dict(sheet, proposal={}))
    except (ValueError, TypeError):
        return None
    return sheet


def allocate(row):
    return {k: row[k] for k in CODES if row[k]} if row else None


def check(sheet, initial, offer=None, *, optimize=False):
    """Change only on an apparent strict improvement to a feasible initial plan."""
    if sheet is None:
        return initial
    old = direct_cost(sheet, initial)
    if old is None:
        return initial
    if optimize:
        result = verify_order(dict(sheet, proposal=initial))
        return (
            result["one_optimum"]["allocation"] if result["verdict"] == "cheaper_order" else initial
        )
    new = direct_cost(sheet, offer)
    return offer if new is not None and new < old else initial


def corrupt(sheet):
    """Inject one known mapping error. Both readers can receive the same bad sheet."""
    if sheet is None:
        return None
    copy = deepcopy(sheet)
    a, b = copy["quotes"]["A"], copy["quotes"]["B"]
    a["unit"], b["unit"] = b["unit"], a["unit"]
    return copy


def proposals(current, raw, sheet, peer, terms):
    def both(a, b):
        return check(a, current, optimize=True) if a == b else current

    return {
        "keep": current,
        **raw,
        **{"screen_" + arm: check(sheet, current, proposal) for arm, proposal in raw.items()},
        "solve": check(sheet, current, optimize=True),
        "agree": both(sheet, peer),
        "one_corrupt": both(corrupt(sheet), peer),
        "shared_corrupt": both(corrupt(sheet), corrupt(peer)),
        "gold": check(terms, current, optimize=True),
    }


def decisions(answers):
    rows = []
    for c in generate():
        for m in MODELS:
            sheet = unpack(answers[m, "extract", c.id])
            peer = unpack(answers[PAIRS[m], "extract", c.id])
            for s in ("flawed", "sound"):
                current = c.good if s == "sound" else c.bad
                start = direct_cost(c.terms, current)
                gap = start - c.optimum
                given = {a: answers[m, a, c.id + "/" + s] for a in ("nudge", "compact")}
                direct = {a: allocate(ans) for a, ans in given.items()}
                results = proposals(current, direct, sheet, peer, c.terms)
                for method, order in results.items():
                    cost = direct_cost(c.terms, order)
                    better = cost is not None and cost < start
                    worse = cost is None or cost > start
                    message = given.get(method) or {}
                    rows.append(
                        dict(
                            id=c.id,
                            role=c.role,
                            version=c.version,
                            amended=int(c.version >= 2),
                            model=m,
                            condition=s,
                            method=method,
                            initial=display(current),
                            start=start,
                            choice=display(order) if order is not None else "",
                            cost=cost,
                            optimum=c.optimum,
                            feasible=int(cost is not None),
                            correct=int(cost == c.optimum),
                            better=int(better),
                            worse=int(worse),
                            capture=(start - cost) / gap if gap and better else 0,
                            transcript_right=int(sheet == c.terms),
                            concordant=int(sheet is not None and sheet == peer),
                            price_stated=message.get("charge"),
                            check=message.get("check", ""),
                        )
                    )
    return rows
