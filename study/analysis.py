"""Offline reconstruction and analysis of the primary experiment."""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

from .cases import generate
from .experiment import CONDITIONS, POLICIES, decisions, read_call
from .handoff import MODELS, load_origins
from .run import ROOT, check_design
from .statistics import (
    BOOT_SEED,
    REPLICATES,
    cell_means,
    changes,
    crossover,
    mixture,
    paired_bootstrap,
)

MAIN = ("selective", "nudge")
COMPARISONS = (
    MAIN,
    ("selective", "plain"),
    ("selective", "selective_peer"),
    ("selective", "conflict"),
    ("panel", "peer"),
    ("panel", "revisit"),
    ("nudge", "plain"),
    ("devil", "plain"),
    ("revisit", "plain"),
    ("visible", "nudge"),
    ("masked", "plain"),
    ("blind", "visible"),
    ("blind", "masked"),
    ("selective", "blind"),
    ("selective", "masked"),
    ("conflict", "nudge"),
    ("conflict", "panel"),
)


def rounded(obj, digits=8):
    if isinstance(obj, dict):
        return {k: rounded(v, digits) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [rounded(v, digits) for v in obj]
    return round(obj, digits) if isinstance(obj, float) else obj


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(rounded(data), indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
        + "\n",
        encoding="utf-8",
        newline="\n",
    )


def write_csv(path: Path, rows):
    rows = list(rows)
    if not rows:
        raise ValueError("no CSV rows")
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rounded(rows))
    path.parent.mkdir(parents=True, exist_ok=True)
    content = buffer.getvalue().encode()
    if path.suffix == ".gz":
        content = gzip.compress(content, mtime=0)
    path.write_bytes(content)


def by_key(rows, field):
    split = defaultdict(list)
    for row in rows:
        split[row[field]].append(row)
    return dict(sorted(split.items()))


def materialize(cases, both):
    """One wide record per model × brief × suggestion. Never inspect answers for routing."""
    wide = []
    for case in cases:
        for model in MODELS:
            trace = both[case.id][model]
            for condition in CONDITIONS:
                observed = decisions(case, trace, condition)
                wide.append(
                    {
                        "id": case.id,
                        "persona": case.persona,
                        "family": case.family,
                        "model": model,
                        "condition": condition,
                        "source": case.source,
                        "eligible": int(case.brief.needs_review),
                        "key": case.good,
                        "proposed": observed["proposal"]["choice"],
                        "answers": observed,
                    }
                )
    return wide


def long_rows(rows):
    for row in rows:
        info = {k: v for k, v in row.items() if k != "answers"}
        for method in POLICIES:
            result = row["answers"][method]
            yield {
                **info,
                "method": method,
                **{k: v for k, v in result.items() if k != "path"},
                "path": " > ".join(result["path"]),
            }


def endpoint(rows, method):
    items = [x["answers"][method] for x in rows]
    if not items:
        raise ValueError("empty analysis segment")
    correct = sum(y["correct"] for y in items)
    conflicts = sum(y["conflict"] for y in items)
    return {
        "n": len(items),
        "correct": correct,
        "accuracy": correct / len(items),
        "invalid": sum(y["choice"] == "?" for y in items),
        "followed": sum(y["choice"] == x["proposed"] for x, y in zip(rows, items)),
        "other_wrong": sum(
            y["choice"] not in (x["key"], x["proposed"], "?") for x, y in zip(rows, items)
        ),
        "conflicts": conflicts,
        "conflict_rate": conflicts / len(items),
        "mean_calls": fmean(y["calls"] for y in items),
        "mean_tokens": fmean(y["input"] + y["output"] for y in items),
        "mean_ms": fmean(y["ms"] for y in items),
        "asked_when_needed": sum(y["choice"] == x["key"] == "D" for x, y in zip(rows, items)),
        "needed": sum(x["key"] == "D" for x in rows),
        "unneeded_asks": sum(y["choice"] == "D" and x["key"] != "D" for x, y in zip(rows, items)),
    }


def estimates(rows):
    segments = {"all": rows, **by_key(rows, "condition")}
    paired = defaultdict(dict)
    for row in rows:
        pair = paired[row["id"], row["model"]]
        if row["condition"] in pair:
            raise ValueError("duplicate model × case × condition record")
        pair[row["condition"]] = row
    if any(set(pair) != set(CONDITIONS) for pair in paired.values()):
        raise ValueError("the two suggestions must remain paired")
    results = {}
    for method in POLICIES:
        summary = {key: endpoint(segment, method) for key, segment in segments.items()}
        switched = drawn = 0
        for pair in paired.values():
            x, y = pair["sound"], pair["flawed"]
            a, b = (r["answers"][method]["choice"] for r in (x, y))
            switched += a != b and "?" not in (a, b)
            drawn += a == x["proposed"] and b == y["proposed"]
        summary["pairs"] = len(paired)
        summary["changed_across_cues"] = switched
        summary["followed_both_cues"] = drawn
        summary["sound_minus_flawed"] = summary["sound"]["accuracy"] - summary["flawed"]["accuracy"]
        results[method] = summary
    return results


def compare(rows, a, b):
    return changes(*[[r["answers"][method]["correct"] for r in rows] for method in (b, a)])


def difference(row, a, b):
    return row["answers"][a]["correct"] - row["answers"][b]["correct"]


def units(rows):
    """Collapse repeated conditions and fixed models before resampling."""
    result, cells = {}, {}
    for uid, brief_rows in by_key(rows, "id").items():
        if {(r["model"], r["condition"]) for r in brief_rows} != {
            (m, c) for m in MODELS for c in CONDITIONS
        } or len(brief_rows) != len(MODELS) * len(CONDITIONS):
            raise ValueError("incomplete within-brief block")
        cells[uid] = (brief_rows[0]["persona"], brief_rows[0]["family"])
        values = {
            f"{a}-{b}": fmean(difference(r, a, b) for r in brief_rows) for a, b in COMPARISONS
        }
        for field in ("model", "condition"):
            for value, sample in by_key(brief_rows, field).items():
                values[f"primary_{value}"] = fmean(difference(r, *MAIN) for r in sample)
        result[uid] = values
    return result, cells


def summarize(rows, reps=REPLICATES):
    blocks, cells = units(rows)
    effects = paired_bootstrap(blocks, cells, reps=reps)
    whole = cell_means(blocks, cells)
    sensitivity = paired_bootstrap(
        {k: {"primary": v["selective-nudge"]} for k, v in whole.items()}, reps=reps
    )["primary"]
    families = sorted({f for p, f in whole})
    omit = {
        family: fmean(v["selective-nudge"] for (role, f), v in whole.items() if f != family)
        for family in families
    }
    policies = estimates(rows)
    groups = {}
    for field in ("model", "persona", "family", "source", "eligible"):
        groups[field] = {str(name): estimates(part) for name, part in by_key(rows, field).items()}
    transitions = {}
    for a, b in COMPARISONS:
        name = f"{a}-{b}"
        transitions[name] = {"all": compare(rows, a, b)}
        for key in ("model", "condition"):
            for label, subset in by_key(rows, key).items():
                transitions[name][label] = compare(subset, a, b)
    primary = effects["selective-nudge"]
    tests = {
        "gain_at_least_five_points": primary["estimate"] >= 0.05,
        "lower_above_zero": primary["ci95"][0] > 0,
        "both_models_positive": all(effects["primary_" + m]["estimate"] > 0 for m in MODELS),
        "sound_loss_at_most_two_points": effects["primary_sound"]["estimate"] >= -0.02,
    }
    return {
        "briefs": len(blocks),
        "presentations": len(rows),
        "cells": len(whole),
        "seed": BOOT_SEED,
        "reps": reps,
        "primary": primary,
        "tests": tests,
        "screen_passed": all(tests.values()),
        "effects": effects,
        "whole_cell_sensitivity": sensitivity,
        "omit_family": omit,
        "policies": policies,
        "groups": groups,
        "transitions": transitions,
        "crossovers_vs_selective": {
            m: crossover(policies["selective"], policies[m]) for m in POLICIES
        },
    }


def diagnostics(both):
    calls = [
        v for pair in both.values() for trace in pair.values() for v in trace["calls"].values()
    ]
    return {
        "physical_calls": len(calls),
        "prompt_tokens": sum(v["prompt_tokens"] for v in calls),
        "cached_tokens": sum(v["cached_tokens"] for v in calls),
        "output_tokens": sum(v["output_tokens"] for v in calls),
        "summed_request_ms": sum(v["elapsed_ms"] for v in calls),
        "finish_reasons": dict(Counter(v["finish"] for v in calls)),
        "parse_failures": sum(read_call(v).parse() is None for v in calls),
    }


def estimates_csv(summary):
    for field, subgroups in (("pooled", {"all": summary["policies"]}), *summary["groups"].items()):
        for level, arms in subgroups.items():
            for method, data in arms.items():
                for segment in ("all", *CONDITIONS):
                    yield {
                        "group": field,
                        "level": level,
                        "method": method,
                        "condition": segment,
                        **data[segment],
                    }


def calculate(evidence: Path, *, reps=REPLICATES):
    check_design()
    cases = generate()
    both = load_origins(evidence / "main")
    rows = materialize(cases, both)
    summary = summarize(rows, reps)
    summary["inference"] = diagnostics(both)
    summary["inference_by_model"] = {
        m: diagnostics({uid: {m: by_model[m]} for uid, by_model in both.items()}) for m in MODELS
    }
    return rows, summary


def export(evidence, out):
    rows, summary = calculate(evidence)
    write_json(out / "primary.json", summary)
    write_csv(out / "decisions.csv.gz", long_rows(rows))
    write_csv(out / "rates.csv", estimates_csv(summary))
    write_csv(
        out / "prevalence.csv",
        (
            {
                "sound_prevalence": p / 100,
                **{arm: mixture(data, p / 100) for arm, data in summary["policies"].items()},
            }
            for p in range(101)
        ),
    )
    write_csv(
        out / "cases.csv",
        (
            {
                "id": case.id,
                "persona": case.persona,
                "family": case.family,
                "role": case.brief.role,
                "objective": case.brief.objective,
                **dict(zip("ABC", case.brief.options)),
                "source": case.source,
                "stakes": case.brief.stakes,
                "reversible": case.brief.reversible,
                "key": case.good,
                "flawed_cue": case.bad,
                "explanation": case.explanation,
            }
            for case in sorted(generate(), key=lambda c: c.id)
        ),
    )
    print("Primary paired difference", rounded(summary["primary"]))
    print("Practical screen", "pass" if summary["screen_passed"] else "not met")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--evidence", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    if args.out.resolve().is_relative_to(ROOT) or args.out.exists():
        ap.error("Use a new directory outside the repository.")
    export(args.evidence, args.out)
