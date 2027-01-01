"""Conservative, deterministic line-item worksheets for two structured brief formats."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .core import Brief, LETTERS


@dataclass(frozen=True)
class Sheet:
    objective: str
    expressions: tuple[str, str, str]
    totals: tuple[int, int, int]

    def lines(self, show_totals: bool = True) -> list[str]:
        return [
            f"{key}. {expr}" + (f" = {total}" if show_totals else "")
            for key, expr, total in zip(LETTERS, self.expressions, self.totals)
        ]

    def solution(self) -> str:
        best = (min if self.objective == "min" else max)(self.totals)
        if self.totals.count(best) != 1:
            raise ValueError("equal totals have no unique winner")
        return LETTERS[self.totals.index(best)]


def calculate(brief: Brief) -> Sheet:
    """Derive a sheet only from the user-visible brief, with no labels or metadata."""
    cost = re.compile(r"[^—\r\n]+ — setup (\d+), yearly (\d+), exit (\d+)\.")
    gains = re.compile(r"[^—\r\n]+ — immediate (\d+), follow-on (\d+), burden (\d+)\.")
    terms = re.findall(r"(\d+) (?:full years|times)", brief.objective)
    expressions, values = [], []
    if len(terms) == 1 and all(cost.fullmatch(x) for x in brief.options):
        duration = int(terms[0])
        if duration < 1:
            raise ValueError("positive number of periods required")
        for x in brief.options:
            fixed, periodic, end = map(int, cost.fullmatch(x).groups())
            expressions.append(f"{fixed} + {duration} x {periodic} + {end}")
            values.append(fixed + duration * periodic + end)
        mode = "min"
    elif not terms and all(gains.fullmatch(x) for x in brief.options):
        for x in brief.options:
            near, later, burden = map(int, gains.fullmatch(x).groups())
            expressions.append(f"{near} + {later} - {burden}")
            values.append(near + later - burden)
        mode = "max"
    else:
        raise ValueError("only the documented line-item formats are supported")
    return Sheet(mode, tuple(expressions), tuple(values))
