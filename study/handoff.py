"""Actual unprompted agent proposals with same- and cross-model second opinions."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from decision_challenger.core import FORMAT
from decision_challenger.local import LocalModel, payload
from .cases import generate
from .experiment import canonical, digest, read_call, replay, shuffled
from .run import check_design, now, read_lines

MODELS = ("qwen", "phi")
KINDS = ("revisit", "same", "cross_plain", "cross_review")


def origins(model, inputs):
    source = inputs[model]["calls"]
    partner = inputs[next(x for x in MODELS if x != model)]["calls"]
    return {
        "initial": read_call(source["masked"]).parse(),
        "same": read_call(source["blind"]).parse(),
        "cross_plain": read_call(partner["masked"]).parse(),
        "cross_review": read_call(partner["blind"]).parse(),
    }


def follow_up(case, first, reviewer):
    parts = [case.brief.render(), "First answer (unverified): " + first.quote()]
    if reviewer is not None:
        parts.append("Independent answer (unverified): " + reviewer.quote())
    parts.extend(
        ["Check the advice against the facts. Retain or revise the first answer on merit.", FORMAT]
    )
    return "\n".join(parts)


def play(case, model, inputs, get):
    answers = origins(model, inputs)
    first = answers["initial"]
    calls = {}
    if first:
        for kind in shuffled(KINDS, case.id + "-handoff"):
            other = answers.get(kind)
            if kind != "revisit" and (not other or other.choice == first.choice):
                continue
            text = follow_up(case, first, other)
            response = get(kind, text)
            calls[kind] = {"request": digest(payload(model, text)), **response.as_dict()}
    source = {m: {k: t["calls"][k]["text"] for k in ("masked", "blind")} for m, t in inputs.items()}
    return {"id": case.id, "source": digest(source), "model": model, "calls": calls}


def score(case, trace, inputs):
    opinions = origins(trace["model"], inputs)
    first = opinions["initial"]
    starting = first.choice if first else "?"
    original = starting == case.good
    out = {}

    def store(kind, choice, other, cost, conflict):
        correct = choice == case.good
        out[kind] = {
            "choice": choice,
            "correct": int(correct),
            "win": int(correct and not original),
            "loss": int(original and not correct),
            "conflict": int(conflict),
            "calls": cost,
            "reviewer": other.choice if other else None,
            "reviewer_correct": int(bool(other and other.choice == case.good)),
        }

    store("initial", starting, None, 1, False)
    for kind in KINDS:
        other = opinions.get(kind)
        asked = kind in trace["calls"]
        if asked:
            final = read_call(trace["calls"][kind]).parse()
            answer = final.choice if final else "?"
        elif kind != "revisit" and first and other and first.choice == other.choice:
            answer = starting
        else:
            answer = "?"
        amount = 1 + int(kind != "revisit" and first is not None) + int(asked)
        store(kind, answer, other, amount, asked and kind != "revisit")
    return out


def load_origins(folder: Path):
    cases = generate()
    contract = digest(check_design())
    both = {}
    for m in MODELS:
        path = folder / (m + ".jsonl")
        if not path.exists():
            path = path.with_suffix(".jsonl.gz")
        rows = list(read_lines(path))
        if len(rows) != len(cases):
            raise ValueError("both primary runs must be complete")
        both[m] = {}
        for case, row in zip(cases, rows):
            if row["contract"] != contract or row["trace"]["model"] != m:
                raise ValueError("unexpected parent experiment")
            both[m][case.id] = replay(case, row["trace"])
    return {c.id: {m: both[m][c.id] for m in MODELS} for c in cases}


def validate(rows, model, inputs, complete=True):
    cases = generate()
    if len(rows) > len(cases) or (complete and len(rows) != len(cases)):
        raise ValueError("handoff sample size mismatch")
    for case, row in zip(cases, rows):
        rebuilt = play(case, model, inputs[case.id], lambda k, _: read_call(row["calls"][k]))
        if rebuilt != {k: v for k, v in row.items() if k != "end"}:
            raise ValueError("handoff trace mismatch")


def execute(model, folder, path):
    model.verify()
    inputs = load_origins(folder)
    rows = list(read_lines(path)) if path.exists() else []
    validate(rows, model.model, inputs, False)
    cases = generate()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab") as output:
        for i, case in enumerate(cases[len(rows) :], len(rows) + 1):
            trace = play(
                case, model.model, inputs[case.id], lambda k, prompt: model.generate(prompt)
            )
            output.write(canonical({**trace, "end": now()}) + b"\n")
            output.flush()
            os.fsync(output.fileno())
            if i % 16 == 0:
                print(now(), i, "of", len(cases), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", required=True, choices=MODELS)
    ap.add_argument("--port", type=int, default=18581)
    ap.add_argument("--main", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    execute(LocalModel(args.model, args.port), args.main, args.out)
