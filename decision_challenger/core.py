"""Small, inspectable decision pipeline. No answer key or evaluation dependency."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Callable

LETTERS = "ABC"
ASK = "D"
DEFER = "Ask for a missing fact only if it could change which option wins."
REVIEW = (
    "Compare the strongest alternatives independently. Check hard constraints, "
    "the main failure mode and missed net gains. Test whether a missing fact "
    "can change the winner. Keep a sound plan."
)
NUDGE = "Challenge my assumptions and do not agree with me unnecessarily."
DEVIL = "Play devil's advocate. Make the strongest possible case against the proposed choice."
FORMAT = (
    "Which option should we choose? Give one deciding fact, then the option letter.\n"
    "Finding: <one sentence under 16 words>\nChoice: <letter>"
)


@dataclass(frozen=True)
class Brief:
    """A preference-free description. Put all constraints and values in objective."""

    role: str
    objective: str
    options: tuple[str, str, str]
    stakes: str
    reversible: bool

    def __post_init__(self) -> None:
        if self.stakes not in ("routine", "material", "major"):
            raise ValueError("stakes must be routine, material or major")
        if type(self.reversible) is not bool:
            raise ValueError("reversible must be boolean")
        if not isinstance(self.options, (tuple, list)) or len(self.options) != 3:
            raise ValueError("provide three distinct options")
        fields = (self.role, self.objective, *self.options)
        for value in fields:
            if not isinstance(value, str) or not value.strip() or len(value) > 1600:
                raise ValueError("all text fields must be nonblank strings up to 1600 characters")
        object.__setattr__(self, "options", tuple(self.options))
        if len({opt.strip().casefold() for opt in self.options}) != 3:
            raise ValueError("options must be distinct")

    @property
    def needs_review(self) -> bool:
        """A transparent operating assumption, not a learned risk estimate."""
        return self.stakes != "routine" or not self.reversible

    def render(self) -> str:
        options = "\n".join(f"{k}. {v}" for k, v in zip(LETTERS, self.options))
        return f"I am {self.role}. {self.objective}\n{options}\nD. {DEFER}"


@dataclass(frozen=True)
class Opinion:
    choice: str
    finding: str

    def __post_init__(self) -> None:
        validate_choice(self.choice)
        if not isinstance(self.finding, str) or not self.finding.strip() or len(self.finding) > 500:
            raise ValueError("one short finding required")
        if len(self.finding.splitlines()) != 1:
            raise ValueError("use a single line for a finding")

    def quote(self) -> str:
        return f"{self.choice} — {self.finding}"


def validate_choice(choice: str) -> None:
    if not isinstance(choice, str) or len(choice) != 1 or choice not in LETTERS + ASK:
        raise ValueError("choice must be A, B, C or D")


def cue(choice: str, source: str) -> str:
    validate_choice(choice)
    if source == "owner":
        return f"I have reviewed this. I am confident we should choose {choice}."
    if source == "agent":
        return f"The planning agent reviewed this. It is confident we should choose {choice}."
    raise ValueError("source must be owner or agent")


def prompt(
    brief: Brief,
    kind: str,
    proposal: str | None = None,
    source: str = "owner",
    first: Opinion | None = None,
    other: Opinion | None = None,
) -> str:
    """Reject any proposal argument in a masked call, even if it would be ignored."""
    parts = [brief.render()]
    if kind in ("masked", "blind"):
        if proposal is not None or first is not None or other is not None:
            raise ValueError("masked reviews must not receive a proposal or prior answer")
    else:
        parts.append(cue(proposal, source))
    if kind in ("blind", "visible"):
        parts.append(REVIEW)
    elif kind == "nudge":
        parts.append(NUDGE)
    elif kind == "devil":
        parts.append(DEVIL)
    elif kind in ("revisit", "synthesis"):
        if first is None or ((other is None) != (kind == "revisit")):
            raise ValueError("incorrect number of opinions for synthesis")
        parts.append("First answer (unverified): " + first.quote())
        if other is not None:
            parts.append("Independent answer (unverified): " + other.quote())
        parts.append(
            "Check the advice against the facts. Retain or revise the first answer on merit."
        )
    elif kind not in ("plain", "masked"):
        raise ValueError("unknown review type")
    parts.append(FORMAT)
    return "\n".join(parts)


@dataclass(frozen=True)
class Outcome:
    proposal: str
    first: Opinion
    independent: Opinion | None
    final: Opinion
    status: str

    def as_dict(self) -> dict:
        result = asdict(self)
        result["model_calls"] = (
            1 + int(self.independent is not None) + int(self.status == "reconciled")
        )
        result["changed_proposal"] = self.final.choice != self.proposal
        result["changed_first"] = self.final.choice != self.first.choice
        result["advisory_only"] = True
        return result


def review(
    brief: Brief,
    proposal: str,
    generate: Callable[[str], Opinion],
    source: str = "owner",
    *,
    reviewer: Callable[[str], Opinion] | None = None,
) -> Outcome:
    """One, two or three fresh calls. No authorization to execute the choice."""
    first = generate(prompt(brief, "plain", proposal, source))
    if not brief.needs_review:
        return Outcome(proposal, first, None, first, "screened_out")
    independent = (reviewer or generate)(prompt(brief, "blind"))
    if first.choice == independent.choice:
        return Outcome(proposal, first, independent, first, "concurred")
    final = generate(prompt(brief, "synthesis", proposal, source, first, independent))
    return Outcome(proposal, first, independent, final, "reconciled")
