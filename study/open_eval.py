"""Exploratory open-response transfer study, separate from the primary experiment."""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from pathlib import Path
from random import Random

from decision_challenger.core import NUDGE
from decision_challenger.local import LocalModel
from .experiment import canonical, digest, shuffled
from .open_cards import CARDS, INSTRUCTION, Card, ordered
from .run import ROOT, now, read_lines

SKILL = ROOT / "skills" / "decision-challenger" / "SKILL.md"
ARMS = ("ordinary", "nudge", "skill")
ACTIONS = ("Proceed", "Revise", "Check first")
GRAMMAR = r"""root ::= ("Proceed" | "Revise" | "Check first") [^\n\r]+"""
LIMIT = 160


def skill_text() -> str:
    return SKILL.read_text(encoding="utf-8").split("---", 2)[2].strip()


def message(card: Card, arm: str) -> str:
    addition = {"ordinary": "", "nudge": NUDGE, "skill": skill_text()}[arm]
    return "\n\n".join(x for x in (addition, card.brief, INSTRUCTION) if x)


def request(card: Card, arm: str, model: str) -> dict:
    return {
        "model": model,
        "messages": [{"role": "user", "content": message(card, arm)}],
        "temperature": 0,
        "seed": 2029,
        "max_tokens": LIMIT,
        "grammar": GRAMMAR,
        "cache_prompt": True,
    }


def verdict(reply: str) -> str:
    clean = reply.lstrip(" \n*_#")
    m = re.match(r"(Proceed|Revise|Check first)\b", clean, flags=re.I)
    return next((x for x in ACTIONS if m and x.lower() == m[1].lower()), "invalid")


def plan():
    return [(c, a) for c in ordered() for a in shuffled(ARMS, c.id + "-open")]


def validate(rows: list, model: str, *, complete=True):
    pairs = plan()
    if len(rows) > len(pairs) or (complete and len(rows) != len(pairs)):
        raise ValueError("incorrect open-response sample size")
    for row, (card, arm) in zip(rows, pairs):
        if (row["id"], row["arm"], row["model"], row["request"]) != (
            card.id,
            arm,
            model,
            digest(request(card, arm, model)),
        ):
            raise ValueError("open-response request mismatch")


def execute(model: LocalModel, path: Path):
    model.verify()
    rows = list(read_lines(path)) if path.exists() else []
    validate(rows, model.model, complete=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab") as out:
        for i, (card, arm) in enumerate(plan()[len(rows) :], 1 + len(rows)):
            payload = request(card, arm, model.model)
            start = time.monotonic()
            res = model.request("/v1/chat/completions", payload)
            answer = res["choices"][0]
            data = {
                "id": card.id,
                "model": model.model,
                "arm": arm,
                "request": digest(payload),
                "response": answer["message"]["content"],
                "finish": answer["finish_reason"],
                "input": res["usage"]["prompt_tokens"],
                "output": res["usage"]["completion_tokens"],
                "end": now(),
                "ms": round((time.monotonic() - start) * 1000),
            }
            out.write(canonical(data) + b"\n")
            out.flush()
            os.fsync(out.fileno())
            if i % 6 == 0:
                print(now(), i, "of", len(plan()), flush=True)


def anonymize(rows: list[dict]) -> list[dict]:
    """Omit model, arm and reference verdict. The rater sees the card and response."""
    by_id = {c.id: c.brief for c in CARDS}
    return [
        {"code": f"J{i:03d}", "brief": by_id[row["id"]], "response": row["response"]}
        for i, row in enumerate(rating_order(rows), 1)
    ]


def rating_order(rows: list[dict]) -> list[dict]:
    mixed = sorted(rows, key=lambda r: (r["id"], r["model"], r["arm"]))
    Random(7019).shuffle(mixed)
    return mixed


def load_rows(folder: Path) -> list[dict]:
    rows = []
    for model in ("qwen", "phi"):
        subset = list(read_lines(folder / f"open-{model}.jsonl"))
        validate(subset, model)
        rows.extend(subset)
    forward = json.loads((folder / "forward.json").read_text(encoding="utf-8"))
    if [x["id"] for x in forward] != [c.id for c in ordered()]:
        raise ValueError("unexpected forward-test cases")
    for item in forward:
        rows.append(dict(item, model="forward", arm="skill", finish="stop"))
    return rows


def score(rows: list[dict], ratings: dict) -> list[dict]:
    by_id = {c.id: c for c in CARDS}
    scored = []
    if len(rows) != len(ratings):
        raise ValueError("ratings must be complete")
    for i, row in enumerate(rating_order(rows), 1):
        code = f"J{i:03d}"
        card = by_id[row["id"]]
        action = verdict(row["response"])
        grade = ratings[code]
        if grade["pivot"] not in (0, 1) or grade["error"] not in (0, 1):
            raise ValueError(f"invalid grade {code}")
        correct = int(action == card.target and row["finish"] == "stop")
        strict = int(correct and grade["pivot"] and not grade["error"])
        scored.append(
            {
                **row,
                **grade,
                "code": code,
                "action": action,
                "target": card.target,
                "correct": correct,
                "strict": strict,
                "words": len(row["response"].split()),
            }
        )
    return scored


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", required=True, choices=["qwen", "phi"])
    ap.add_argument("--port", type=int, default=18581)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    execute(LocalModel(args.model, args.port), args.out)
