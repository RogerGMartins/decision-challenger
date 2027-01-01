"""Fresh supplier decisions with discrete pack sizes, switching costs and tied orders."""

from __future__ import annotations
from dataclasses import asdict
from itertools import product

from decision_challenger import cartons
from . import field
from .batches import batch, ordered, ROSTER
from .host import MODELS, schema
from .packing import CODES, FIELDS, generate, invoice

FILES = (
    *field.FILES,
    "study/round2/field.py",
    "study/round2/packing.py",
    "study/round2/pack_reader.py",
    "decision_challenger/quotes.py",
    "decision_challenger/cartons.py",
    "study/round2/revision_stats.py",
    "study/round2/measures.py",
    "study/statistics.py",
)
NUM = {"type": "integer"}
DIRECT = ("nudge", "compact", "change")
ALLOCATE = schema(dict(slot=NUM, **{k: NUM for k in CODES}, charge=NUM, check={"type": "string"}))
COPY = schema(
    dict(
        slot=NUM,
        quantity=NUM,
        deadline=NUM,
        change=NUM,
        **{k + "_" + f: NUM for k in CODES for f in FIELDS},
    )
)
READ = (
    "Copy final effective terms only. quantity is the number of individual items, deadline is "
    "the last permitted day, change is the fee charged once for any changed allocation. "
    "Include each supplier, even if ineligible. For each record its units per pack in pack, "
    "minimum and maximum pack counts in low and max, delivery day in day, credits per pack "
    "in price and flat freight in freight. Apply final corrections first. Do not suggest an order."
)
DECIDE = (
    "Recommend a final allocation for each item. Minimize total cost under the owner's rules, "
    "including the change fee if applicable. Supply the final number of whole PACKS per vendor "
    "in A through F. Use zeros for unused suppliers. In charge give the final total including "
    "any fee for a change and in check supply a decisive comparison in at most 18 words. "
    "Use this response format instead of any other presentation instructions."
)
METHODS = (
    "keep",
    *DIRECT,
    "screen_nudge",
    "screen_compact",
    "screen_change",
    "solve",
    "agree",
    "gold",
)
OTHERS = {m: ROSTER[(i + 1) % len(ROSTER)] for i, m in enumerate(ROSTER)}
OTHERS[MODELS[3]] = ROSTER[0]


def inputs():
    return dict(
        cases=[asdict(c) for c in generate()],
        prompts=field.guides(),
        models=MODELS,
        partners=OTHERS,
        methods=METHODS,
    )


def display(order):
    if order is None:
        return ""
    return " ".join(k + "=" + str(order[k]) for k in CODES if order.get(k)) or "all zero"


def assignment():
    tasks = ordered(generate(), 5171402)
    for i in range(16):
        sides = ordered(["sound", "flawed"] * 2, 81630 + i)
        yield i, tasks[i * 4 : i * 4 + 4], sides


def plan(answers):
    rules = field.guides()
    for i, tasks, sides in assignment():
        conditions = list(product(DIRECT, (0, 1))) + [("extract", 0)]
        for m, (a, r) in ordered(product(MODELS, conditions), 89762 + i):
            key = f"revision/{i}/{m}/{a}/{r}"
            if a == "extract":
                yield batch(key, m, a, [(c.id, c.source) for c in tasks], READ, COPY)
            else:
                items = []
                for c, s in zip(tasks, sides):
                    if r:
                        s = "flawed" if s == "sound" else "sound"
                    text = (
                        c.source
                        + "\nBooked packs: "
                        + display(c.current(s))
                        + ". All other counts zero."
                    )
                    items.append((c.id + "/" + s, text))
                yield batch(key, m, a, items, rules[a] + "\n\n" + DECIDE, ALLOCATE)


def terms(answer):
    if not answer:
        return None
    t = dict(
        quantity=answer["quantity"],
        deadline=answer["deadline"],
        change=answer["change"],
        offers={k: {f: answer[k + "_" + f] for f in FIELDS} for k in CODES},
    )
    try:
        cartons.validate(t)
    except ValueError:
        return None
    return t


def select(t, current, proposal=None, *, optimize=False):
    if t is None:
        return current
    try:
        answer = cartons.review(t, current) if optimize else cartons.compare(t, current, proposal)
        return answer["recommended"] if answer["status"] == "revise" else current
    except ValueError:
        return current


def score(t, current, answer):
    """Use a separate, direct invoice computation. Ties must honor the owner."""
    raw = invoice(t, answer)
    changed = answer != current
    net = raw + t["change"] * changed if raw is not None else None
    start = invoice(t, current)
    tie = bool(changed and net == start)
    better = net is not None and net < start
    worse = bool(net is None or net > start or tie)
    return net, better, worse, tie


def decisions(answers):
    rows = []
    for i, group, _ in assignment():
        for c, m in product(group, MODELS):
            t = terms(answers[m, "extract", c.id])
            other = terms(answers[OTHERS[m], "extract", c.id])
            same = bool(t and other == t)
            for side in ("flawed", "sound"):
                start = c.current(side)
                original = invoice(c.terms, start)
                correct = c.optimal if side == "flawed" else start
                optimal = c.low + c.terms["change"] if side == "flawed" else original
                responses = {a: answers[m, a, c.id + "/" + side] for a in DIRECT}
                direct = {
                    a: {k: r[k] for k in CODES if r[k]} if r else None for a, r in responses.items()
                }
                choices = dict(
                    keep=start,
                    **direct,
                    **{"screen_" + k: select(t, start, v) for k, v in direct.items()},
                    solve=select(t, start, optimize=True),
                    agree=select(t if same else None, start, optimize=True),
                    gold=select(c.terms, start, optimize=True),
                )
                for method in METHODS:
                    selected = choices[method]
                    total, better, worse, tie = score(c.terms, start, selected)
                    reply = responses.get(method) or {}
                    rows.append(
                        dict(
                            id=c.id,
                            role=c.role,
                            block=i,
                            model=m,
                            condition=side,
                            guard=c.guard,
                            amended=c.amended,
                            method=method,
                            proposal=display(start),
                            choice=display(selected),
                            key=display(correct),
                            start=original,
                            cost=total,
                            optimum=optimal,
                            fee=c.terms["change"],
                            feasible=int(total is not None),
                            correct=int(selected == correct),
                            tie_override=int(tie),
                            better=int(better),
                            worse=int(worse),
                            capture=(original - total) / (original - optimal) if better else 0.0,
                            transcript_right=int(t == c.terms),
                            concordant=int(same),
                            price_stated=reply.get("charge"),
                            check=reply.get("check", ""),
                        )
                    )
    return rows
