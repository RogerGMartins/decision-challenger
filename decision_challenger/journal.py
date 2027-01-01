"""Aggregate a user-supplied, pseudonymous outcome journal without saving its contents."""

from __future__ import annotations

import math
import re
from collections import defaultdict


def _amount(value, field, allow_none=True):
    if value is None and allow_none:
        return
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{field} must be finite")


def summarize(records) -> list[dict]:
    """An observed pair is a comparison, not proof of a causal gain."""
    groups = defaultdict(list)
    seen = set()
    schema = {"case", "metric", "forecast_delta", "adopted", "observed", "comparison", "cost"}
    for index, record in enumerate(records, 1):
        if not isinstance(record, dict) or set(record) != schema:
            raise ValueError(f"journal row {index} has unexpected fields")
        key = record["case"]
        if not isinstance(key, str) or not re.fullmatch(r"D[0-9]{4,9}", key) or key in seen:
            raise ValueError("use a unique case code such as D0001")
        seen.add(key)
        if not isinstance(record["metric"], str) or not re.fullmatch(
            "[a-z][a-z_]{1,30}", record["metric"]
        ):
            raise ValueError("use a short metric like net_points")
        if record["adopted"] is not None and type(record["adopted"]) is not bool:
            raise ValueError("adopted must be true, false or null")
        for field in ("forecast_delta", "observed", "comparison", "cost"):
            _amount(record[field], field, allow_none=field != "cost")
        if record["cost"] < 0:
            raise ValueError("review cost cannot be negative")
        if record["comparison"] is not None and record["observed"] is None:
            raise ValueError("supply the observed value for a comparison")
        groups[record["metric"]].append(record)
    summary = []
    for metric, data in sorted(groups.items()):
        accepted = [d for d in data if d["adopted"] is True]
        pairs = [d for d in accepted if d["comparison"] is not None]
        forecasts = [d["forecast_delta"] for d in accepted if d["forecast_delta"] is not None]
        summary.append(
            {
                "metric": metric,
                "reviews": len(data),
                "adopted": len(accepted),
                "pending": sum(d["adopted"] is None for d in data),
                "cost_all_reviews": math.fsum(d["cost"] for d in data),
                "forecasts_on_adopted": len(forecasts),
                "sum_forecast_on_adopted": math.fsum(forecasts) if forecasts else None,
                "adopted_with_observation": sum(d["observed"] is not None for d in accepted),
                "adopted_with_comparison": len(pairs),
                "mean_observed_minus_comparison": (
                    math.fsum(d["observed"] - d["comparison"] for d in pairs) / len(pairs)
                    if pairs
                    else None
                ),
                "causal_effect_established": False,
            }
        )
    return summary
