"""Paired estimates on the predeclared one-third sound mixture."""

from __future__ import annotations

from collections import defaultdict
from random import Random
from statistics import fmean

from ..statistics import percentile
from .batches import ROSTER

CONTRASTS = ("change", "ledger", "solve")


def group(rows, col):
    parts = defaultdict(list)
    for r in rows:
        parts[r[col]].append(r)
    return dict(parts)


def numbers(part):
    flawed = [r for r in part if r["condition"] == "flawed"]
    sound = [r for r in part if r["condition"] == "sound"]
    best_report = [r for r in part if r["target"] == "check"]
    immediate = [r for r in part if r["target"] != "check"]
    gains = sum(r["better"] for r in flawed)
    back = sum(r["worse"] for r in flawed)
    damaged = sum(r["worse"] for r in sound)
    net = gains - back - damaged
    return dict(
        n=len(part),
        flawed=len(flawed),
        sound=len(sound),
        improved=gains,
        flawed_worse=back,
        damaged=damaged,
        optimal=sum(r["correct"] for r in part),
        solved=sum(r["correct"] for r in flawed),
        ties=sum(r["tie_override"] for r in part),
        invalid=sum(1 - r["feasible"] for r in part),
        paid=sum(r["paid"] for r in part),
        unused_signal=sum(1 - r["paid"] for r in best_report),
        wasted_signal=sum(r["paid"] for r in immediate),
        optimal_signal=sum(r["correct"] for r in best_report),
        n_signal=len(best_report),
        n_immediate=len(immediate),
        net=net,
        net_per_100=100 * net / len(part),
        capture=fmean(r["capture"] for r in flawed) if flawed else None,
        exact_claims=(
            sum(r["claim_right"] for r in part) if part[0]["claim_right"] is not None else None
        ),
    )


def rates(rows):
    parts = group(rows, "method")
    ids = {(r["model"], r["id"]) for r in parts["nudge"]}
    if any(
        {(r["model"], r["id"]) for r in part} != ids or len(part) != len(ids)
        for part in parts.values()
    ):
        raise ValueError("unpaired report cases")
    return dict(
        sheets=len(ids),
        exact=sum(r["transcript_right"] for r in parts["nudge"]),
        policies={k: numbers(v) for k, v in parts.items()},
    )


def planned(rows):
    blocks = group(rows, "block")
    if set(group(rows, "model")) != set(ROSTER) or sorted(blocks) != list(range(12)):
        raise ValueError("wrong primary sample")
    p = rates(rows)["policies"]
    if p["nudge"]["sound"] != 72 or p["nudge"]["flawed"] != 144:
        raise ValueError("incorrect proposal mix")
    delta = []
    for i in range(12):
        b = rates(blocks[i])["policies"]
        if b["nudge"]["n"] != 18:
            raise ValueError("incomplete block")
        delta.append(tuple(b[a]["net"] - b["nudge"]["net"] for a in CONTRASTS))
    rng = Random(641829)
    draws = 20000
    by = {a: [] for a in CONTRASTS}
    for _ in range(draws):
        sample = rng.choices(delta, k=12)
        for a, diffs in zip(CONTRASTS, zip(*sample), strict=True):
            by[a].append(sum(diffs) * 100 / 216)
    result = {}
    tail = 0.025 / len(CONTRASTS)
    for a, values in by.items():
        values.sort()
        lo, hi = percentile(values, tail), percentile(values, 1 - tail)
        effect = (p[a]["net"] - p["nudge"]["net"]) * 100 / 216
        checks = dict(
            positive_lower=lo > 0,
            gain_at_least_five=effect >= 5,
            no_material_upside_loss=(p[a]["improved"] - p["nudge"]["improved"]) / 144 >= -0.02,
            protect_sound=p[a]["damaged"] / 72 <= 0.02,
        )
        result[a] = dict(
            estimate=effect,
            interval=[lo, hi],
            coverage=1 - 2 * tail,
            blocks=12,
            draws=draws,
            checks=checks,
            passes=all(checks.values()),
        )
    return result


def summarize(rows):
    primary = [r for r in rows if r["model"] in ROSTER]
    return dict(
        primary=rates(primary),
        overall=rates(rows),
        planned=planned(primary),
        upper_pair=rates([r for r in rows if r["model"] in ROSTER[1:]]),
        models={m: rates(v) for m, v in group(rows, "model").items()},
        **{
            k: {str(name): rates(g) for name, g in group(primary, k).items()}
            for k in ("version", "target", "role")
        },
    )
