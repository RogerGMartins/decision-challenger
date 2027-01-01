"""Exact expected value of one perfect, binary information check.

A and B may each have a different payoff in either state. Payoffs and
inspection cost must use the same unit. Use this only for risk-neutral
objectives with quantified states and a genuinely informative check.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import isfinite


def number(value) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Fraction)):
        raise ValueError("use a finite quantity or a decimal string")
    if isinstance(value, float) and not isfinite(value):
        raise ValueError("non-finite quantity")
    try:
        return Fraction(str(value))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("invalid quantity") from exc


@dataclass(frozen=True)
class InformationDecision:
    """Payoff entries 0 and 1 refer to the same two states for both options."""

    a: tuple
    b: tuple
    check_cost: int | str | float | Fraction
    p_first: int | str | float | Fraction = "0.5"

    def __post_init__(self):
        for label in ("a", "b"):
            pair = getattr(self, label)
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                raise ValueError("provide two state payoffs per option")
            object.__setattr__(self, label, tuple(map(number, pair)))
        object.__setattr__(self, "check_cost", number(self.check_cost))
        object.__setattr__(self, "p_first", number(self.p_first))
        if not 0 <= self.p_first <= 1:
            raise ValueError("p_first must be a probability")
        if self.check_cost < 0:
            raise ValueError("check_cost cannot be negative")

    def mean(self, pair) -> Fraction:
        return self.p_first * pair[0] + (1 - self.p_first) * pair[1]

    def best_in(self, state: int) -> str:
        if type(state) is not int or state not in (0, 1):
            raise ValueError("state must be 0 or 1")
        return "A" if self.a[state] >= self.b[state] else "B"

    @property
    def commit(self) -> str:
        return "A" if self.mean(self.a) >= self.mean(self.b) else "B"

    @property
    def without_check(self) -> Fraction:
        return max(self.mean(self.a), self.mean(self.b))

    @property
    def informed(self) -> Fraction:
        return self.mean([max(x, y) for x, y in zip(self.a, self.b)])

    @property
    def ceiling(self) -> Fraction:
        """Largest break-even fee for the specified perfect check."""
        return self.informed - self.without_check

    @property
    def should_check(self) -> bool:
        return self.ceiling > self.check_cost

    @property
    def optimal(self) -> Fraction:
        return max(self.without_check, self.informed - self.check_cost)

    def explain(self) -> dict:
        return {
            "action": "check" if self.should_check else self.commit,
            "otherwise_choose": self.commit,
            "if_checked": [self.best_in(0), self.best_in(1)],
            "expected_a": float(self.mean(self.a)),
            "expected_b": float(self.mean(self.b)),
            "maximum_break_even_fee": float(self.ceiling),
            "fee": float(self.check_cost),
            "net_gain_from_checking": float(self.ceiling - self.check_cost),
            "best_expected_net": float(self.optimal),
            "assumptions": [
                "Maximize expected points. Two exhaustive states.",
                "A check reveals the state perfectly before committing.",
                "All costs including delay use the same units as the payoffs.",
                "On ties skip the check, then prefer A.",
            ],
        }
