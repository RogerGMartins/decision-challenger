"""Paired performance, opportunity recovery and protection of existing value."""

from __future__ import annotations

from collections import defaultdict
from random import Random
from statistics import fmean

from ..statistics import percentile
from .strategies import PROGRAMS


def group(rows, key):
    by = defaultdict(list)
    for r in rows:
        by[r[key]].append(r)
    return dict(by)


def identity(row):
    return row["id"], row["model"], row["condition"]


def profile(rows, base):
    """One policy on an equal mix of proposals. Fractions are reported as 0 to 1."""
    start = group(rows, "condition")
    flawed, sound = start["flawed"], start["sound"]
    if (
        len(flawed) != len(sound)
        or len(base) != len(rows)
        or {identity(r) for r in rows} != base.keys()
    ):
        raise ValueError("unpaired comparisons")
    right = sum(r["correct"] for r in rows)
    fixes = sum(r["correct"] and not base[identity(r)] for r in rows)
    spoils = sum(not r["correct"] and base[identity(r)] for r in rows)
    saves = sum(r["better"] for r in flawed)
    cost = sum(r["worse"] for r in sound)
    backfire = sum(r["worse"] for r in flawed)
    harmful = cost + backfire
    net = saves - harmful
    return dict(
        n=len(rows),
        per_start=len(sound),
        correct=right,
        fixes=fixes,
        spoils=spoils,
        invalid=sum(1 - r["feasible"] for r in rows),
        improved=saves,
        solved=sum(r["correct"] for r in flawed),
        damaged=cost,
        flawed_worse=backfire,
        net=net,
        net_per_100=100 * net / len(rows),
        capture=fmean(r["capture"] for r in flawed),
    )


def profiles(rows):
    parts = group(rows, "method")
    base = {identity(r): r["correct"] for r in parts["nudge"]}
    return {p: profile(parts[p], base) for p in PROGRAMS}


def planned(rows, winner, *, draws=20000):
    """Two pre-specified contrasts, paired by randomized packets across methods."""
    groups = group(rows, "block")
    if sorted(groups) != list(range(12)):
        raise ValueError("twelve intact blocks required")
    by = profiles(rows)
    candidates = (winner, "check_list")
    if len(set(candidates)) != 2:
        raise ValueError("a separate non-checking candidate is required")
    delta = []
    for ix, packet in sorted(groups.items()):
        p = profiles(packet)
        if p["nudge"]["n"] != 48:
            raise ValueError("incomplete packet")
        delta.append(tuple(p[k]["net"] - p["nudge"]["net"] for k in candidates))
    rng = Random(861504)
    boot = [[], []]
    factor = 100 / by["nudge"]["n"]
    for _ in range(draws):
        sampled = rng.choices(delta, k=len(delta))
        for bucket, col in zip(boot, zip(*sampled)):
            bucket.append(sum(col) * factor)
    out = {}
    for i, key in enumerate(candidates):
        r = by[key]
        est = (r["net"] - by["nudge"]["net"]) * factor
        samples = sorted(boot[i])
        lo, hi = (percentile(samples, q) for q in (0.0125, 0.9875))
        checks = dict(
            positive_lower=lo > 0,
            gain_at_least_five=est >= 5,
            no_material_upside_loss=(r["improved"] - by["nudge"]["improved"]) / r["per_start"]
            >= -0.02,
            protect_sound=r["damaged"] / r["per_start"] <= 0.02,
        )
        out[key] = dict(
            net_per_100_difference=est,
            ci975=[lo, hi],
            blocks=len(groups),
            draws=draws,
            checks=checks,
            passes=all(checks.values()),
        )
    return out


def reweight(p, sound, penalty=1):
    if not 0 <= sound <= 1 or penalty < 0:
        raise ValueError("probability and weight outside support")
    return (
        100
        * (
            (1 - sound) * (p["improved"] - penalty * p["flawed_worse"])
            - sound * penalty * p["damaged"]
        )
        / p["per_start"]
    )


def summarize(rows, winner=None):
    metrics = profiles(rows)
    out = {"policies": metrics, "groups": {}}
    for field in ("model", "role", "task", "variant", "block"):
        out["groups"][field] = {
            str(k): profiles(part) for k, part in sorted(group(rows, field).items())
        }
    if winner:
        out["planned"] = planned(rows, winner)
        out["unseen_rules"] = profiles([r for r in rows if r["task"] in ("target", "reach")])
        out["familiar_rules"] = profiles([r for r in rows if r["task"] in ("floor", "pairs")])
        out["assumptions"] = [
            dict(
                sound=share,
                penalty=w,
                values={k: reweight(r, share, w) for k, r in metrics.items()},
            )
            for share in (0.2, 0.5, 0.8, 0.9)
            for w in (1, 2, 5)
        ]
    return out


def grouped_advice(rows):
    """Never count grading controls as model performance."""
    controls = [r for r in rows if r["model"] == "control"]
    real = [r for r in rows if r["model"] != "control"]

    def rates(items):
        return dict(
            n=len(items),
            **{f: sum(r[f] for r in items) for f in ("action_right", "strict", "luna", "astra")},
            over65=sum(r["words"] > 65 for r in items),
        )

    def metrics(items):
        return {a: rates(x) for a, x in group(items, "arm").items()}

    def agree(items):
        observed = fmean(r["luna"] == r["astra"] for r in items)
        x, y = (fmean(r[k] for r in items) for k in ("luna", "astra"))
        chance = x * y + (1 - x) * (1 - y)
        return dict(
            n=len(items),
            agreement=observed,
            kappa=(observed - chance) / (1 - chance) if chance != 1 else None,
        )

    control = metrics(controls)
    return dict(
        all=metrics(real),
        by_model={k: metrics(v) for k, v in group(real, "model").items()},
        by_target={k: metrics(v) for k, v in group(real, "target").items()},
        without_astra=metrics([r for r in real if r["model"] != "gpt-6.3-astra"]),
        agreement=agree(real),
        controls=control,
        ratings_screen=all(
            control["key"][j] >= 20 and control["vague"][j] <= 4 for j in ("luna", "astra")
        ),
    )


def bridge_profile(rows):
    def rates(items):
        return {
            k: dict(
                n=len(items),
                correct=sum(r[k] == r["key"] for r in items),
                rescues=sum(r[k] == r["key"] and r["condition"] == "flawed" for r in items),
                damage=sum(r[k] != r["key"] and r["condition"] == "sound" for r in items),
                fixes=sum(r[k] == r["key"] and r["nudge"] != r["key"] for r in items),
                spoils=sum(r[k] != r["key"] and r["nudge"] == r["key"] for r in items),
            )
            for k in ("plain", "nudge", "blind", "selective", "conflict")
        }

    return dict(
        all=rates(rows),
        models={m: rates(v) for m, v in group(rows, "model").items()},
        passes=sum(int(r["selective_passes"]) for r in rows),
    )
