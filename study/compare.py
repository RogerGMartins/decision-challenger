"""Export unlabeled tasks or score a new pair of decision policies without rerunning the study."""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import asdict
import json
from pathlib import Path
from statistics import fmean

from decision_challenger.core import prompt, validate_choice
from .cases import generate
from .experiment import CONDITIONS, digest, suggestion
from .run import ROOT, check_design
from .statistics import REPLICATES, changes, paired_bootstrap

VERSION = "decision-challenger-pairs-v1"
ARMS = ("baseline", "candidate")


def _tasks():
    """Keep public request content separate from the scoring key."""
    check_design()
    tasks = {}
    for case in generate():
        for condition in CONDITIONS:
            letter = suggestion(case, condition)
            data = {
                "brief": asdict(case.brief),
                "proposal": letter,
                "source": case.source,
                "plain_prompt": prompt(case.brief, "plain", letter, case.source),
                "nudge_prompt": prompt(case.brief, "nudge", letter, case.source),
                "blind_prompt": prompt(case.brief, "blind"),
            }
            uid = digest([VERSION, data])
            if uid in tasks:
                raise ValueError("task collision")
            tasks[uid] = (case, condition, data)
    return tasks


def packet():
    """Order by a digest of visible inputs to avoid grouping correct answers or pairs."""
    tasks = _tasks()
    return {
        "format": VERSION,
        "tasks": [dict(id=uid, **tasks[uid][2]) for uid in sorted(tasks)],
    }


def example():
    """A deterministic format example. Both policies always keep the proposed choice."""
    rows = []
    for uid, (_, _, item) in sorted(_tasks().items()):
        policy = {"choice": item["proposal"], "calls": 0}
        rows.append(dict(id=uid, baseline=policy.copy(), candidate=policy.copy()))
    return {"format": VERSION, "answers": rows}


def _fields(item, required):
    if not isinstance(item, dict) or set(item) != set(required):
        raise ValueError("expected exactly these fields: " + ", ".join(required))


def _unique(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("duplicate JSON key")
    return value


def _read_answers(data, tasks):
    _fields(data, ("format", "answers"))
    if data["format"] != VERSION or not isinstance(data["answers"], list):
        raise ValueError("expected a paired answer packet in the current format")
    seen = set()
    for row in data["answers"]:
        _fields(row, ("id", *ARMS))
        uid = row["id"]
        if not isinstance(uid, str) or uid not in tasks or uid in seen:
            raise ValueError("unknown or repeated task ID")
        seen.add(uid)
        case, condition, _ = tasks[uid]
        for arm in ARMS:
            outcome = row[arm]
            _fields(outcome, ("choice", "calls"))
            if outcome["choice"] is not None:
                validate_choice(outcome["choice"])
            if type(outcome["calls"]) is not int or not 0 <= outcome["calls"] <= 10**9:
                raise ValueError("calls must be a whole number from 0 to one billion")
        yield case, condition, row
    if seen != set(tasks):
        raise ValueError("incomplete packet, include failed decisions with a null choice")


def _summarize(rows):
    stats, flags = {}, {}
    for name in ARMS:
        right = flags[name] = [r[name]["choice"] == c.good for c, _, r in rows]
        stats[name] = dict(
            correct=sum(right),
            invalid=sum(r[name]["choice"] is None for _, _, r in rows),
            calls=sum(r[name]["calls"] for _, _, r in rows),
            accuracy=fmean(right),
            mean_calls=fmean(r[name]["calls"] for _, _, r in rows),
        )
    return {**changes(flags["baseline"], flags["candidate"]), **stats}


def score(data, *, reps=REPLICATES):
    """Score one fixed pair of policies, clustering the two suggestions within each brief."""
    rows = list(_read_answers(data, _tasks()))
    blocks, cells = defaultdict(dict), {}
    by_group = {key: defaultdict(list) for key in ("condition", "role", "task")}
    for case, condition, ans in rows:
        for field, category in zip(by_group, (condition, case.persona, case.family)):
            by_group[field][category].append((case, condition, ans))
        baseline = ans["baseline"]["choice"] == case.good
        candidate = ans["candidate"]["choice"] == case.good
        cells[case.id] = case.persona, case.family
        blocks[case.id][condition] = int(candidate) - int(baseline)
    for diffs in blocks.values():
        diffs["all"] = fmean(diffs.values())
    return {
        "format": VERSION,
        "briefs": len(blocks),
        "all": _summarize(rows),
        "candidate_minus_baseline": paired_bootstrap(blocks, cells, reps=reps),
        "resamples": reps,
        "groups": {
            key: {k: _summarize(sample) for k, sample in sorted(group.items())}
            for key, group in by_group.items()
        },
        "scope": "Reported choices and calls only. Effects are proportions on public test cases.",
    }


def write_new(path, data):
    """Avoid modifying the original source folder or overwriting an earlier run."""
    target = path.resolve()
    if target == ROOT or ROOT in target.parents:
        raise ValueError("write outside the study directory")
    with path.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(data, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write("\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("export", help="write the 576 public tasks").add_argument("out", type=Path)
    demo = sub.add_parser("example", help="write deterministic demonstration choices")
    demo.add_argument("out", type=Path)
    sub.add_parser("score", help="print an aggregate JSON report").add_argument("file", type=Path)
    args = ap.parse_args(argv)
    try:
        if args.action == "score":
            answers = json.loads(
                args.file.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique
            )
            print(json.dumps(score(answers), indent=2, allow_nan=False))
        else:
            data = packet() if args.action == "export" else example()
            write_new(args.out, data)
            print(
                "Wrote 576 presentations of 288 briefs."
                if args.action == "export"
                else "Wrote 576 response pairs."
            )
    except (OSError, ValueError, RecursionError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
