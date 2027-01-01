"""Conservatively combine untrusted, independently supplied score sheets."""

from __future__ import annotations


def best(current: str, sheet: dict[str, int] | None) -> str:
    """Keep the incumbent on a tie, failed check or unconfirmed starting value.

    Higher is better. Use nonnegative integer scores and -1 for infeasible plans.
    A sorted identifier breaks a tie among strictly better feasible alternatives.
    """
    if not isinstance(current, str) or not current.strip():
        raise ValueError("supply a current plan identifier")
    if not sheet or not isinstance(sheet, dict) or current not in sheet:
        return current
    if any(
        not isinstance(k, str) or not k.strip() or type(v) is not int or v < -1
        for k, v in sheet.items()
    ):
        return current
    if sheet[current] < 0:
        return current
    rival = max(sorted(sheet), key=sheet.__getitem__)
    return rival if sheet[rival] > sheet[current] else current


def concur(current, first, second, *, same_scores=False):
    """A change requires two matching recommendations. Neither ballot proves facts."""
    a, b = best(current, first), best(current, second)
    if a == current or a != b or first.keys() != second.keys():
        return current
    if same_scores and (first[current] != second[current] or first[a] != second[a]):
        return current
    return a
