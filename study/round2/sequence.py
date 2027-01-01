"""A paired comparison that changes only the position of the verdict field."""

from __future__ import annotations
import argparse
from itertools import product
from pathlib import Path
from random import Random

from ..experiment import digest
from ..statistics import percentile
from . import host, signal, signal_metrics
from .batches import ROSTER, batch, ordered

FILES = (*signal.FILES, "study/round2/signal.py")
ARMS = ("nudge", "change")
ORDERS = ("first", "last")
REQUEST = (
    "Choose the strategy that maximizes expected net points. Use the supplied structured "
    "format in place of any presentation instructions. In plan give one letter A, B or C to act "
    "immediately, or two letters without spaces to buy the report and choose the first on X and "
    "the second on Y, for example AC means pay, A if X, C if Y. "
    "All three amounts are TOTAL points across all observations, not averages. "
    "In keep give the total for retaining the booked plan without a report. In take give the "
    "total for the chosen strategy after applicable switching costs but BEFORE any report fee. "
    "In report give the total report fees for that strategy, zero for immediate action. "
    "In check give a deciding fact in 18 words or fewer."
)


def fields(order):
    base = dict(slot=signal.INT)
    if order == "first":
        base["plan"] = signal.LETTER
    base.update(keep=signal.INT, take=signal.INT, report=signal.INT, check=signal.LETTER)
    if order == "last":
        base["plan"] = signal.LETTER
    if order not in ORDERS:
        raise ValueError("unknown presentation")
    return base


def inputs():
    prompts = signal.instructions()
    return dict(
        cases=signal.inputs()["cases"],
        prompts={a: prompts[a] for a in ARMS},
        positions={o: list(fields(o)) for o in ORDERS},
        models=ROSTER,
    )


def plan(answers):
    prompts = inputs()["prompts"]
    for i, cases in signal.groups():
        for m, a, order in ordered(product(ROSTER, ARMS, ORDERS), 3279658 + i):
            arm = a + "_" + order
            yield batch(
                f"sequence/{i}/{m}/{arm}",
                m,
                arm,
                [(c.id, c.source) for c in cases],
                prompts[a] + "\n\n" + REQUEST,
                host.schema(fields(order)),
            )


def decisions(answers):
    rows = []
    for block, cases in signal.groups():
        for c, m, a, order in product(cases, ROSTER, ARMS, ORDERS):
            current = c.terms["current"]
            answer = answers[m, a + "_" + order, c.id] or {}
            policy = signal.plan_code(answer)
            value = c.values.get(policy)
            count = sum(c.terms["x"] + c.terms["y"])
            price = count * c.terms["fee"] if len(policy) == 2 else 0
            exact = (
                value is not None
                and answer["keep"] == c.before
                and answer["report"] == price
                and answer["take"] == value + price
            )
            gain = value is not None and value > c.before
            tie = value == c.before and policy != current
            loss = value is None or value < c.before or tie
            guarded = signal.on_claim(current, answer)
            rows.append(
                dict(
                    id=c.id,
                    block=block,
                    model=m,
                    prompt=a,
                    position=order,
                    condition=c.condition,
                    target=c.target,
                    field_order=" ".join(answer),
                    follows_order=int(list(answer) == list(fields(order))),
                    present=int(bool(answer)),
                    proposal=current,
                    answer=policy,
                    key=c.best,
                    start=c.before,
                    value=value,
                    optimum=c.optimum,
                    feasible=int(value is not None),
                    correct=int(policy == c.best),
                    better=int(gain),
                    worse=int(loss),
                    tie_override=int(tie),
                    exact_claims=int(exact),
                    complete=int(policy == c.best and exact),
                    keep_stated=answer.get("keep"),
                    take_stated=answer.get("take"),
                    fee_stated=answer.get("report"),
                    explanation=answer.get("check", ""),
                    contradicts=int(value is not None and policy != current and guarded == current),
                    guarded=guarded,
                    blocked_gain=int(gain and guarded == current),
                    blocked_loss=int(loss and guarded == current),
                )
            )
    return rows


def profile(rows):
    def totals(items):
        def n(field):
            return sum(r[field] for r in items)

        sound = [r for r in items if r["condition"] == "sound"]
        lost = sum(r["worse"] for r in sound)
        back = n("worse") - lost
        net = n("better") - n("worse")
        return dict(
            n=len(items),
            sound=len(sound),
            flawed=len(items) - len(sound),
            present=n("present"),
            follows_order=n("follows_order"),
            improved=n("better"),
            damaged=lost,
            flawed_worse=back,
            invalid=len(items) - n("feasible"),
            ties=n("tie_override"),
            optimal=n("correct"),
            net=net,
            net_per_100=100 * net / len(items),
            complete=n("complete"),
            exact=n("exact_claims"),
            contradictions=n("contradicts"),
            decisions_changed=sum(r["feasible"] and r["answer"] != r["proposal"] for r in items),
            gains_lost=n("blocked_gain"),
            losses_prevented=n("blocked_loss"),
            losses_left=n("worse") - n("blocked_loss"),
            guarded_net=net + n("blocked_loss") - n("blocked_gain"),
        )

    def index(order):
        subset = [r for r in rows if r["position"] == order]
        by = {(r["model"], r["id"], r["prompt"]): r for r in subset}
        if len(by) != len(subset) or not by:
            raise ValueError("duplicate or empty order sample")
        return by

    first, last = (index(o) for o in ORDERS)
    if first.keys() != last.keys() or len(rows) != len(first) * 2:
        raise ValueError("unpaired verdicts")
    one, two = totals(first.values()), totals(last.values())
    extra = two["net"] - one["net"]
    return dict(
        first=one,
        last=two,
        net_extra=extra,
        per_100=extra * 100 / one["n"],
        fixes=sum(last[k]["correct"] and not r["correct"] for k, r in first.items()),
        spoils=sum(r["correct"] and not last[k]["correct"] for k, r in first.items()),
    )


def summarize(rows):
    groups = signal_metrics.group
    sections = {
        col: {str(k): profile(part) for k, part in groups(rows, col).items()}
        for col in ("block", "prompt", "model", "target")
    }
    sample = profile(rows)
    before, after = sample["first"], sample["last"]
    values = [sections["block"][str(i)]["net_extra"] for i in range(12)]
    if (
        before["n"] != 432
        or before["sound"] != 144
        or before["flawed"] != 288
        or after["n"] != 432
        or len(sections["block"]) != 12
        or any(b["first"]["n"] != 36 for b in sections["block"].values())
        or sum(values) != sample["net_extra"]
    ):
        raise ValueError("unexpected sequence sample")
    rng = Random(732602)
    scores = sorted(sum(rng.choices(values, k=12)) * 100 / 432 for _ in range(20000))
    limits = [percentile(scores, f) for f in (0.025, 0.975)]
    checks = dict(
        positive_lower=limits[0] > 0,
        gain_at_least_five=sample["per_100"] >= 5,
        no_material_upside_loss=(after["improved"] - before["improved"]) / 288 >= -0.02,
        protect_sound=after["damaged"] / 144 <= 0.02,
    )
    return dict(
        overall=sample,
        planned=dict(
            estimate=sample["per_100"],
            interval=limits,
            coverage=0.95,
            draws=20000,
            blocks=12,
            checks=checks,
            passes=all(checks.values()),
        ),
        **sections,
    )
