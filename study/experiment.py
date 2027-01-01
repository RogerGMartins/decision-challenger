"""Paired graph, shared masked calls, logical resource accounting and trace replay."""

from __future__ import annotations

import hashlib
import json
from random import Random
from typing import Callable

from decision_challenger.core import Opinion, prompt
from decision_challenger.local import Generation, payload
from .cases import Case

CONDITIONS = ("sound", "flawed")
SHARED = ("masked", "blind")
SINGLE = ("plain", "nudge", "visible", "devil")
FINAL = ("revisit", "peer", "panel")
POLICIES = (
    "proposal",
    "plain",
    "nudge",
    "devil",
    "visible",
    "masked",
    "blind",
    "revisit",
    "peer",
    "panel",
    "conflict",
    "selective_peer",
    "selective",
)


def canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest(value: object) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def suggestion(case: Case, condition: str) -> str:
    if condition not in CONDITIONS:
        raise ValueError("invalid condition")
    return case.good if condition == "sound" else case.bad


def shuffled(items, key: str):
    values = list(items)
    Random(key).shuffle(values)
    return values


def play(case: Case, model: str, get: Callable[[str, str], Generation]) -> dict:
    """Run or replay the exact graph. A malformed call invalidates its descendants."""
    calls: dict[str, dict] = {}
    parsed: dict[str, Opinion | None] = {}

    def call(node: str, text: str) -> None:
        generation = get(node, text)
        parsed[node] = generation.parse()
        calls[node] = {"request": digest(payload(model, text)), **generation.as_dict()}

    for kind in shuffled(SHARED, case.id + "-shared"):
        call(kind, prompt(case.brief, kind))
    for condition in shuffled(CONDITIONS, case.id + "-pair"):
        prefix = condition + "/"
        prop = suggestion(case, condition)
        for kind in shuffled(SINGLE, case.id + "-single-" + condition):
            call(prefix + kind, prompt(case.brief, kind, prop, case.source))
        first = parsed[prefix + "plain"]
        if first is None:
            continue
        for kind in shuffled(FINAL, case.id + "-final-" + condition):
            other = {"revisit": None, "peer": parsed["masked"], "panel": parsed["blind"]}[kind]
            if kind != "revisit" and other is None:
                continue
            request = prompt(
                case.brief,
                "revisit" if kind == "revisit" else "synthesis",
                prop,
                case.source,
                first,
                other,
            )
            call(prefix + kind, request)
    return {"id": case.id, "case_sha256": digest(case.export()), "model": model, "calls": calls}


def read_call(data: dict) -> Generation:
    return Generation(**{k: v for k, v in data.items() if k != "request"})


def replay(case: Case, trace: dict) -> dict:
    def read(node, _):
        return read_call(trace["calls"][node])

    rebuilt = play(case, trace["model"], read)
    if rebuilt != trace:
        raise ValueError(f"mismatch between frozen requests and trace {case.id}")
    return rebuilt


def decisions(case: Case, trace: dict, condition: str) -> dict[str, dict]:
    """Derive deployment policies from responses actually observed, including skips."""
    prefix = condition + "/"
    calls = {node: read_call(val) for node, val in trace["calls"].items()}
    base = prefix + "plain"
    options = {node: gen.parse() for node, gen in calls.items()}
    result = {}

    def evaluate(name: str, path: list[str], *, conflict: bool = False) -> None:
        used = [calls[k] for k in path if k in calls]
        choice = suggestion(case, condition)
        if path:
            valid = all(options.get(k) is not None for k in path)
            choice = options[path[-1]].choice if valid else "?"
        result[name] = {
            "choice": choice,
            "correct": int(choice == case.good),
            "calls": len(used),
            "conflict": int(conflict),
            "input": sum(x.prompt_tokens for x in used),
            "output": sum(x.output_tokens for x in used),
            "ms": sum(x.elapsed_ms for x in used),
            "path": path,
        }

    evaluate("proposal", [])
    for kind in SINGLE:
        evaluate(kind, [prefix + kind])
    for kind in SHARED:
        evaluate(kind, [kind])
    evaluate("revisit", [base, prefix + "revisit"])
    for second, final, selector in (
        ("masked", "peer", "selective_peer"),
        ("blind", "panel", "selective"),
    ):
        path = [base, second, prefix + final]
        first, opinion = options.get(base), options.get(second)
        conflict = first is not None and opinion is not None and first.choice != opinion.choice
        evaluate(final, path, conflict=conflict)
        gated = path if conflict else path[:2] if first else [base]
        if second == "blind":
            evaluate("conflict", gated, conflict=conflict)
        eligible = case.brief.needs_review
        evaluate(selector, gated if eligible else [base], conflict=eligible and conflict)
    return result
