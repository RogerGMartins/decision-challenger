"""Independent transfer analysis for orders with a cost to switch."""

from __future__ import annotations
from random import Random

from ..statistics import percentile
from .batches import ROSTER
from .measures import group, identity, profile

CONTRASTS = ("compact", "screen_compact", "solve")
DRAWS = 20000


def summarize_group(rows):
    parts = group(rows, "method")
    base = {identity(r): r["correct"] for r in parts["nudge"]}
    profiles = {k: profile(items, base) for k, items in parts.items()}
    for method, p in profiles.items():
        p["tie_overrides"] = sum(r["tie_override"] for r in parts[method])
        p["cash_worse"] = sum(
            r["worse"] and r["feasible"] and not r["tie_override"] for r in parts[method]
        )
        if method in ("nudge", "compact", "change"):
            p["matching_bill"] = sum(
                r["feasible"] and r["price_stated"] == r["cost"] for r in parts[method]
            )
    subset = [r for r in parts["nudge"] if r["condition"] == "flawed"]
    return dict(
        policies=profiles,
        sheets=len(subset),
        exact=sum(r["transcript_right"] for r in subset),
        agreed=sum(r["concordant"] for r in subset),
    )


def planned(rows):
    if {r["model"] for r in rows} != set(ROSTER):
        raise ValueError("primary analysis is restricted to the three main models")
    blocks = group(rows, "block")
    if sorted(blocks) != list(range(16)):
        raise ValueError("whole matched packets required")
    differences = []
    for i in sorted(blocks):
        p = summarize_group(blocks[i])["policies"]
        if p["nudge"]["n"] != 24:
            raise ValueError("incomplete mixed packet")
        differences.append(tuple(p[k]["net"] - p["nudge"]["net"] for k in CONTRASTS))
    rates = summarize_group(rows)["policies"]
    factor = 100 / rates["nudge"]["n"]
    random = Random(726051)
    distributions = {k: [] for k in CONTRASTS}
    for _ in range(DRAWS):
        draw = random.choices(differences, k=16)
        for k, col in zip(CONTRASTS, zip(*draw)):
            distributions[k].append(sum(col) * factor)
    alpha = 0.05 / len(CONTRASTS)
    results = {}
    for k, dist in distributions.items():
        ordered = sorted(dist)
        lo, hi = [percentile(ordered, q) for q in (alpha / 2, 1 - alpha / 2)]
        a, b = rates[k], rates["nudge"]
        est = factor * (a["net"] - b["net"])
        checks = dict(
            positive_lower=lo > 0,
            gain_at_least_five=est >= 5,
            no_material_upside_loss=(a["improved"] - b["improved"]) / a["per_start"] >= -0.02,
            protect_sound=a["damaged"] / a["per_start"] <= 0.02,
        )
        results[k] = dict(
            estimate=est,
            interval=[lo, hi],
            coverage=1 - alpha,
            draws=DRAWS,
            blocks=16,
            checks=checks,
            passes=all(checks.values()),
        )
    return results


def summarize(rows):
    primary = [r for r in rows if r["model"] in ROSTER]
    return dict(
        primary=summarize_group(primary),
        planned=planned(primary),
        overall=summarize_group(rows),
        models={k: summarize_group(part) for k, part in group(rows, "model").items()},
        **{
            g: {str(k): summarize_group(part) for k, part in group(primary, g).items()}
            for g in ("guard", "amended", "role")
        },
    )
