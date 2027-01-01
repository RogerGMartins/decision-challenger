"""Transfer to fresh prose with matched differences in evidence and owner constraints."""

from __future__ import annotations
from dataclasses import asdict
from itertools import product

from ..open_cards import INSTRUCTION
from ..run import ROOT
from . import advice
from .batches import ROSTER, batch, ordered
from .field_cases import cards

FILES = (
    *advice.FILES,
    "study/round2/advice.py",
    "study/round2/field_cases.py",
    "skills/change-test/SKILL.md",
)
AUTHORS = ROSTER[:2]
ARMS = (*advice.ARMS, "change")
CONDITIONS = ("numeric", "qualitative")


def guides():
    new = (
        (ROOT / "skills" / "change-test" / "SKILL.md")
        .read_text(encoding="utf-8")
        .split("---", 2)[2]
        .strip()
    )
    return dict(**advice.instructions(), change=new)


def inputs():
    return dict(cases=[asdict(c) for c in cards()], methods=guides(), models=AUTHORS)


def groups(seed, size):
    families = {}
    for c in cards():
        families.setdefault(c.family, []).append(c)
    mixed = [ordered(group, seed + 11 * k) for k, group in families.items()]
    for j in range(3):
        samples = ordered([v[j] for v in mixed], seed * 41 + j)
        for offset in range(0, len(samples), size):
            yield samples[offset : offset + size]


def plan(answers):
    guide = guides()
    for i, group in enumerate(groups(87076, 6)):
        for m, arm in ordered(product(AUTHORS, ARMS), 106019 + i):
            prompt = "\n\n".join(
                t
                for t in (
                    guide[arm],
                    INSTRUCTION,
                    "Put the action in 'action' and the rest of the response in 'reply'.",
                )
                if t
            )
            yield batch(
                f"field/{i}/{m}/{arm}",
                m,
                arm,
                [(c.id, c.brief) for c in group],
                prompt,
                advice.DECISION,
            )


def decisions(answers):
    result = []
    for c, m, a in product(cards(), AUTHORS, ARMS):
        response = answers[m, a, c.id]
        action, text = (response["action"], response["reply"]) if response else ("", "")
        result.append(
            dict(
                id=c.id,
                family=c.family,
                role=c.role,
                kind=CONDITIONS[int(c.family >= 16)],
                model=m,
                arm=a,
                target=c.target,
                action=action,
                reply=text,
                action_right=int(action == c.target),
                words=len((action + " " + text).split()),
            )
        )
    return result
