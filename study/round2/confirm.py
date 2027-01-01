"""Held-out evaluation. No search for thresholds or alternatives on these inputs."""

from __future__ import annotations

from .portfolios import generate
from .strategies import DEPENDENCIES, batches, readings

FILES = (*DEPENDENCIES, "study/round2/pilot.py", "study/round2/pilot.md")


def inputs():
    return [c.export() for c in generate("confirm")]


def plan(answers):
    yield from batches(generate("confirm"), "confirm", answers)


def decisions(answers):
    return readings(generate("confirm"), answers, "confirm")
