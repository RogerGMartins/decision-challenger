"""Paired estimates with no third-party dependencies. Inputs are unique brief-level vectors."""

from __future__ import annotations

import math
from collections import defaultdict
from random import Random
from statistics import fmean

REPLICATES = 10_000
BOOT_SEED = 47031


def percentile(sorted_data, p):
    """Linear interpolation (type 7). Input data must already be sorted."""
    if not sorted_data or not 0 <= p <= 1:
        raise ValueError("invalid quantile")
    pos = p * (len(sorted_data) - 1)
    left = math.floor(pos)
    right = math.ceil(pos)
    return sorted_data[left] + (pos - left) * (sorted_data[right] - sorted_data[left])


def _interval(samples):
    ordered = sorted(samples)
    return [percentile(ordered, 0.025), percentile(ordered, 0.975)]


def paired_bootstrap(
    values: dict, cells: dict | None = None, *, reps: int = REPLICATES, seed: int = BOOT_SEED
) -> dict:
    """Resample IDs inside fixed cells, jointly for every contrast in a row.

    Each entry has the form {unit: {contrast_name: value, ...}}. If cells is
    absent the method is a standard paired bootstrap. One row per brief, never
    one per call. For a whole-cell sensitivity analysis use cell_means first.
    """
    if not values or reps < 1 or (cells is not None and values.keys() != cells.keys()):
        raise ValueError("missing units or invalid replicate count")
    keys = sorted(next(iter(values.values())).keys())
    if not keys:
        raise ValueError("empty estimate set")
    groups = defaultdict(list)
    for unit in sorted(values):
        row = values[unit]
        if sorted(row.keys()) != keys or not all(math.isfinite(v) for v in row.values()):
            raise ValueError("inconsistent contrast set")
        groups[cells[unit] if cells is not None else 0].append(tuple(row[k] for k in keys))
    strata = [groups[k] for k in sorted(groups)]
    n = len(values)
    rng = Random(seed)
    samples = [[] for _ in keys]
    for _ in range(reps):
        draws = []
        for group in strata:
            draws.extend(rng.choices(group, k=len(group)))
        for vector, sample in zip(zip(*draws), samples):
            sample.append(sum(vector) / n)
    return {
        name: {
            "estimate": fmean(row[name] for row in values.values()),
            "ci95": _interval(samples[j]),
            "units": n,
        }
        for j, name in enumerate(keys)
    }


def cell_means(values: dict, cells: dict) -> dict:
    if not values or values.keys() != cells.keys():
        raise ValueError("cell and unit identifiers must match")
    groups = defaultdict(list)
    for uid, row in values.items():
        groups[cells[uid]].append(row)
    return {
        cell: {k: fmean(item[k] for item in rows) for k in rows[0]} for cell, rows in groups.items()
    }


def changes(before, after) -> dict:
    if not before or len(before) != len(after):
        raise ValueError("paired binary vectors must have equal, positive length")
    counts = {"fixes": 0, "spoils": 0, "both_correct": 0, "both_wrong": 0}
    for x, y in zip(before, after):
        if x not in (0, 1) or y not in (0, 1):
            raise ValueError("binary outcomes expected")
        counts[
            {(0, 1): "fixes", (1, 0): "spoils", (1, 1): "both_correct", (0, 0): "both_wrong"}[x, y]
        ] += 1
    return {**counts, "net": counts["fixes"] - counts["spoils"], "n": len(before)}


def mixture(policy, p: float, call_cost: float = 0, conflict_cost: float = 0):
    """Expected correct-choice equivalents per decision. Costs are fractions, not percentages."""
    if not 0 <= p <= 1 or min(call_cost, conflict_cost) < 0:
        raise ValueError("invalid prevalence or cost")

    def net(segment):
        d = policy[segment]
        return d["accuracy"] - call_cost * d["mean_calls"] - conflict_cost * d["conflict_rate"]

    return p * net("sound") + (1 - p) * net("flawed")


def crossover(a, b):
    """Interior prevalence where expected exact-choice accuracy is equal, or None."""
    low = mixture(a, 0) - mixture(b, 0)
    high = mixture(a, 1) - mixture(b, 1)
    if low * high >= 0:
        return None
    return low / (low - high)
