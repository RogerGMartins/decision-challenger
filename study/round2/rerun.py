"""Reconstruct self-contained schedules, or score a private set of new responses."""

import argparse
import json
from pathlib import Path

from ..experiment import digest
from ..run import ROOT
from . import batches, confirm, field, measures, panel, pilot, revision, revision_stats
from . import sequence, signal, signal_metrics, solo, suppliers

STAGES = {
    m.__name__.split(".")[-1]: m
    for m in (pilot, confirm, suppliers, solo, field, revision, signal, sequence, panel)
}
SCORE = {
    "confirm": lambda rows: measures.summarize(rows, "compact"),
    "revision": revision_stats.summarize,
    "signal": signal_metrics.summarize,
    "sequence": sequence.summarize,
    "panel": panel.summarize,
}


def schedule(name):
    lock = json.loads((ROOT / "results" / "schedules.json").read_bytes())[name]
    packets = list(STAGES[name].plan({}))
    if len({p.request for p in packets}) != len(packets) or lock != {
        "count": len(packets),
        "sha256": digest([p.metadata() for p in packets]),
    }:
        raise ValueError("Schedule or request identity differs")
    return packets


def read_answers(path, packets):
    expected = {p.request: p for p in packets}
    answers = {}
    bad = 0
    with path.open(encoding="utf8") as f:
        for line in f:
            record = json.loads(line, object_pairs_hook=batches.unique)
            if type(record) is not dict or set(record) != {"request", "output"}:
                raise ValueError("Expected request and output only")
            key = record["request"]
            if not isinstance(key, str) or key not in expected:
                raise ValueError("Unknown or repeated request")
            p = expected.pop(key)
            output = record["output"]
            if output is not None and not isinstance(output, str):
                raise ValueError("Output must be text or null")
            for slot, value in batches.parse(p, output or "").items():
                ident = (p.model, p.arm, slot)
                if ident in answers:
                    raise ValueError("Duplicate slot")
                bad += int(value is None)
                answers[ident] = value
    if expected:
        raise ValueError("Incomplete file. Record missing replies explicitly with null.")
    return answers, bad


def export(name, path):
    packets = schedule(name)
    with path.open("x", encoding="utf8", newline="\n") as f:
        for p in packets:
            row = dict(
                request=p.request, model=p.model, effort=p.effort, prompt=p.prompt, schema=p.spec
            )
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(packets)


def score(name, path):
    answers, bad = read_answers(path, schedule(name))
    result = SCORE[name](list(STAGES[name].decisions(answers)))
    return {"stage": name, "missing_or_invalid": bad, "summary": result}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    for action in ("export", "score"):
        cmd = sub.add_parser(action)
        cmd.add_argument("stage", choices=STAGES if action == "export" else SCORE)
        cmd.add_argument("--out", required=True, type=Path)
        if action == "score":
            cmd.add_argument("--answers", required=True, type=Path)
    args = cli.parse_args()
    out = args.out.resolve()
    if out.is_relative_to(ROOT) or out.exists():
        cli.error("Choose a new path outside the project.")
    if args.action == "export":
        print(export(args.stage, out), "packets exported. No provider calls.")
    else:
        if args.answers.resolve().is_relative_to(ROOT):
            cli.error("Keep replies outside the project.")
        result = score(args.stage, args.answers)
        with out.open("x", encoding="utf8", newline="\n") as f:
            json.dump(result, f, allow_nan=False, indent=2)
            f.write("\n")
        print("Private run scored.", result["missing_or_invalid"], "invalid or missing slots.")


if __name__ == "__main__":
    main()
