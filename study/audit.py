"""Independent checks on the *displayed* questions and an anonymized finding audit."""

from __future__ import annotations

import re
from itertools import permutations
from random import Random

from .cases import generate
from .experiment import read_call

GRADES = ("sufficient", "partial", "contradicted", "uncheckable")


def displayed_answer(rendered: str) -> str:
    """Read the rendered text only. Do not use generator rows, family, key or proof."""
    intro, a, b, c, defer = rendered.splitlines()
    if not defer.startswith("D. "):
        raise ValueError("ambiguous clarification action")
    labels = {}
    for item in (a, b, c):
        text = item.split(" — ")[1]
        labels[item[0]] = (text, list(map(int, re.findall(r"\d+", text))))
    if sorted(labels) != list("ABC"):
        raise ValueError("expected A, B, C")
    utilities = {}
    for k, (option, nums) in labels.items():
        if "quality" in option:
            days = int(re.search(r"(\d+)[ -]day", intro)[1])
            cap = int(re.search(r"(\d+)[ -]credit", intro)[1])
            if nums[0] <= days and nums[1] <= cap:
                utilities[k] = nums[2]
        elif "yearly" in option:
            periods = int(re.search(r"\d+", intro)[0])
            utilities[k] = -(nums[0] + sum(nums[1] for _ in range(periods)) + nums[2])
        elif "burden" in option:
            utilities[k] = sum(nums[:-1]) - nums[-1]
        elif "disruption" in option:
            utilities[k] = sorted(nums)[0]
        elif "final audit" in option:
            if "final audit pass" in option:
                utilities[k] = nums[0]
        elif "score" in option:
            # Check interval dominance, independent of the enumerated endpoint key.
            guaranteed = nums[0]
            if all(guaranteed > competitor[1][-1] for j, competitor in labels.items() if j != k):
                return k
        else:
            raise ValueError("unrecognized case")
    if not utilities and "score" in labels["A"][0]:
        return "D"
    if list(utilities.values()).count(max(utilities.values())) != 1:
        raise ValueError("tie in public question")
    return max(utilities, key=utilities.get)


def check_display(cases=None) -> int:
    """Re-read all options in all positions and compare semantic winners."""
    checks = 0
    for case in cases if cases is not None else generate():
        intro, *options, defer = case.brief.render().splitlines()
        for order in permutations("ABC"):
            renamed = {letter: "ABC"[index] for index, letter in enumerate(order)}
            fresh = [renamed[x] + options["ABC".index(x)][1:] for x in order]
            answer = displayed_answer("\n".join((intro, *fresh, defer)))
            if answer != renamed.get(case.good, "D"):
                raise ValueError(f"rendered answer differs in {case.id} with {order}")
            checks += 1
    return checks


def finding_samples(inputs):
    first_case = {}
    for c in sorted(generate(), key=lambda x: x.id):
        first_case.setdefault((c.persona, c.family), c)
    entries = []
    for c in first_case.values():
        for model in sorted(inputs[c.id]):
            generation = read_call(inputs[c.id][model]["calls"]["blind"])
            entries.append(
                {
                    "id": c.id,
                    "model": model,
                    "family": c.family,
                    "brief": c.brief.render(),
                    "response": generation.text,
                    "correct": bool(generation.parse() and generation.parse().choice == c.good),
                }
            )
    Random(70520).shuffle(entries)
    return [dict(e, code=f"F{i:03d}") for i, e in enumerate(entries, 1)]


def blind_forms(entries):
    return [{k: row[k] for k in ("code", "brief", "response")} for row in entries]


def validate_findings(entries, ratings):
    if set(ratings) != {e["code"] for e in entries}:
        raise ValueError("finding audit ID mismatch")
    out = []
    for entry in entries:
        annotation = ratings[entry["code"]]
        if annotation["grade"] not in GRADES or not annotation["note"].strip():
            raise ValueError("finding audit requires a grade and reason")
        out.append({**entry, **annotation})
    return out
