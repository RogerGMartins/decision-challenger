"""Paid signal study with three direct prompts and an independent transcription."""

from __future__ import annotations
from dataclasses import asdict
from itertools import product

from decision_challenger import signals
from . import field, signal_reader
from .signal_cases import exact, generate
from .host import MODELS, schema
from .batches import batch, ordered

FILES = (
    *field.FILES,
    "study/round2/field.py",
    "study/round2/signal_cases.py",
    "study/round2/signal_reader.py",
    "study/round2/signal_metrics.py",
    "decision_challenger/quotes.py",
    "decision_challenger/signals.py",
    "study/statistics.py",
)
INT = {"type": "integer"}
LETTER = {"type": "string"}
DIRECT = ("nudge", "change", "ledger")
RESP = schema(dict(slot=INT, plan=LETTER, keep=INT, take=INT, report=INT, check=LETTER))
TRANSCRIBE = schema(
    dict(
        slot=INT,
        current=LETTER,
        switch=INT,
        fee=INT,
        x1=INT,
        x2=INT,
        y1=INT,
        y2=INT,
        a1=INT,
        a2=INT,
        b1=INT,
        b2=INT,
        c1=INT,
        c2=INT,
    )
)
LEDGER = (
    "Compare the booked plan and every immediate alternative over the whole frequency table. "
    "Then, for each signal separately, compare what each action would earn in its two cells. "
    "Charge for switching only in cells where the booking changes. Combine the strongest action "
    "from each row and deduct the report price across the entire sample. "
    "Check if that beats the best immediate action. Preserve ties according to the owner's rule."
)
REQUEST = (
    "Choose the strategy that maximizes expected net points. In plan give exactly one letter A, B or C "
    "to act immediately, or two letters without spaces to buy the report and choose the first on X "
    "and the second on Y, for example AC means pay, A if X, C if Y. "
    "For the next three fields use TOTAL points over all observations, not averages. "
    "In keep give the total for retaining the booked plan without a report. "
    "In take give the total for your strategy after applicable switching costs but BEFORE any report fee. "
    "In report give the total report fees for your strategy over all observations, zero for immediate action. "
    "Give one deciding fact in check in 18 words or fewer. Use this response format instead of other presentation instructions."
)
COPY = (
    "Transcribe the decision terms only. In current give the letter of the booking. "
    "switch is the cost per change, fee the price of one report. For x1,x2,y1,y2 supply the four "
    "joint frequency counts for signal X in state one and two, then Y in state one and two. "
    "Use the state order in the text. In a1,a2,b1,b2,c1,c2 give each plan's gross points in "
    "the two states. Do not suggest a decision."
)
METHODS = (
    "keep",
    *DIRECT,
    *("claim_" + a for a in DIRECT),
    *("screen_" + a for a in DIRECT),
    "solve",
    "gold",
)


def instructions():
    guides = field.guides()
    return dict(nudge=guides["nudge"], change=guides["change"], ledger=LEDGER)


def inputs():
    return dict(
        cases=[asdict(c) for c in generate()],
        models=MODELS,
        prompts=instructions(),
        methods=METHODS,
    )


def groups():
    tasks = ordered(generate(), 369907)
    for i in range(12):
        yield i, tasks[i * 6 : i * 6 + 6]


def plan(answers):
    guidance = instructions()
    for i, items in groups():
        for m, a in ordered(product(MODELS, (*DIRECT, "extract")), 721725 + i):
            extract = a == "extract"
            yield batch(
                f"signal/{i}/{m}/{a}",
                m,
                a,
                [(c.id, c.source) for c in items],
                COPY if extract else guidance[a] + "\n\n" + REQUEST,
                TRANSCRIBE if extract else RESP,
            )


def terms(reply):
    if not reply:
        return None
    t = dict(
        current=reply["current"].strip().upper(),
        switch=reply["switch"],
        fee=reply["fee"],
        payoffs={k: [reply[k.lower() + "1"], reply[k.lower() + "2"]] for k in "ABC"},
        x=[reply["x1"], reply["x2"]],
        y=[reply["y1"], reply["y2"]],
    )
    try:
        signals.validate(t)
    except ValueError:
        return None
    return t


def plan_code(r):
    return r["plan"].strip().upper() if r else ""


def on_claim(current, answer):
    candidate = plan_code(answer)
    if candidate not in signals.STRATEGIES:
        return current
    if answer["report"] < 0 or ((len(candidate) == 1) != (answer["report"] == 0)):
        return current
    return candidate if answer["take"] - answer["report"] > answer["keep"] else current


def recommendation(sheet, current, candidate=None, *, solve=False):
    if not sheet or sheet["current"] != current:
        return current
    v = signals.calculate(sheet)
    if solve:
        return v["recommended"]
    if candidate not in signals.STRATEGIES:
        return current
    if len(candidate) == 1:
        proposed = v["immediate_totals"][candidate]
    else:
        proposed = (
            v["totals_if_x"][candidate[0]]
            + v["totals_if_y"][candidate[1]]
            - sheet["fee"] * v["observations"]
        )
    return candidate if proposed > v["current_total"] else current


def decisions(answers):
    out = []
    for block, items in groups():
        for c, model in product(items, MODELS):
            t = c.terms
            count = sum(t["x"] + t["y"])
            current = t["current"]
            sheet = terms(answers[model, "extract", c.id])
            users = {a: answers[model, a, c.id] for a in DIRECT}
            raw = {a: plan_code(r) for a, r in users.items()}
            proposals = dict(
                keep=current,
                **raw,
                **{"claim_" + a: on_claim(current, r) for a, r in users.items()},
                **{"screen_" + a: recommendation(sheet, current, k) for a, k in raw.items()},
                solve=recommendation(sheet, current, solve=True),
                gold=recommendation(t, current, solve=True),
            )
            for method in METHODS:
                actual = proposals[method]
                value = c.values.get(actual)
                fee = int(len(actual) == 2) * count * t["fee"]
                improved = value is not None and value > c.before
                tie = actual != current and value == c.before
                worse = value is None or value < c.before or tie
                reply = users.get(method) or {}
                claim_exact = bool(
                    reply
                    and value is not None
                    and reply["keep"] == c.before
                    and reply["take"] == value + fee
                    and reply["report"] == fee
                )
                out.append(
                    dict(
                        id=c.id,
                        role=c.role,
                        version=c.version,
                        block=block,
                        model=model,
                        condition=c.condition,
                        target=c.target,
                        method=method,
                        proposal=current,
                        answer=actual,
                        key=c.best,
                        n_events=count,
                        start=c.before,
                        value=value,
                        optimum=c.optimum,
                        feasible=int(value is not None),
                        correct=int(actual == c.best),
                        better=int(improved),
                        worse=int(worse),
                        tie_override=int(tie),
                        paid=int(value is not None and len(actual) == 2),
                        capture=(value - c.before) / (c.optimum - c.before) if improved else 0.0,
                        transcript_right=int(sheet == t),
                        claim_right=int(claim_exact) if method in DIRECT else None,
                        keep_stated=reply.get("keep"),
                        take_stated=reply.get("take"),
                        fee_stated=reply.get("report"),
                        explanation=reply.get("check", ""),
                    )
                )
    return out
