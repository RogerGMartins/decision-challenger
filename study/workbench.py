"""Build the standalone manual review page directly from the tested prompt functions."""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path

from decision_challenger.consult import open_request, present, single_prompt
from decision_challenger.core import Brief, Opinion, prompt
from decision_challenger.worksheet import calculate
from decision_challenger.plan_review import prepare
from .cases import generate
from .html_policy import protect
from .run import ROOT


def templates():
    """Single-pass tokens let the browser reproduce the neutral CLI prompts exactly."""
    brief = Brief("{role}", "{objective}", ("{A}", "{B}", "{C}"), "material", False)
    marker = "The decision owner proposes A."
    initial = single_prompt(brief, "A", "owner", "plain")
    other = single_prompt(brief, "A", "owner", "blind")
    final = present(
        prompt(
            brief,
            "synthesis",
            "A",
            "owner",
            Opinion("A", "{first_fact}"),
            Opinion("B", "{other_fact}"),
        ),
        brief,
        "A",
        "owner",
        study_cue=False,
    )

    def template(text):
        if text.count(marker) != 1:
            raise ValueError("the review template has changed")
        return (
            text.replace(marker, "{endorsement}")
            .replace("A — {first_fact}", "{first_letter} — {first_fact}")
            .replace("B — {other_fact}", "{other_letter} — {other_fact}")
        )

    return {
        "initial": template(initial),
        "review": other,
        "final": template(final),
        "open": open_request("{standalone}", "local")["messages"][0]["content"],
        "compact": prepare("{standalone}"),
        "change": prepare("{standalone}", method="change-test"),
    }


def presets():
    labels = {
        "P131": "Founder · follow-on growth",
        "P211": "Engineering · deadlines",
        "P321": "Purchasing · total cost",
        "P451": "Nonprofit · audit status",
        "P541": "Operations · disruption",
        "P661": "Teaching · pending scores",
        "P731": "Illustration · staff burden",
        "P821": "Household · recurring costs",
    }
    cases = {c.id: c for c in generate()}
    rows = [
        {
            "title": "Printer quote · worked example",
            "data": json.loads((ROOT / "examples/supplier.json").read_bytes()),
        }
    ]
    for i, (key, title) in enumerate(labels.items()):
        c = cases[key]
        rows.append(
            {
                "title": title,
                "data": {
                    **asdict(c.brief),
                    "proposal": c.good if i % 2 else c.bad,
                    "source": c.source,
                },
            }
        )
    return rows


def score_examples():
    """Invented numeric example, independent of all recorded trials."""
    return [
        dict(
            id="Demo",
            side="flawed",
            model="illustration",
            brief="Choose one workshop. Score each by total seats minus reserved seats. A has 40 seats and 8 reserved. B has 45 and 6 reserved. C has 42 and 6 reserved.",
            current="A",
            entries=["A", "B", "C"],
            forward=[32, 39, 36],
            reverse=[36, 39, 32],
            actual=[32, 39, 36],
        )
    ]


def config():
    return {
        "templates": templates(),
        "scenarios": presets(),
        "scores": score_examples(),
        "brief": (ROOT / "examples/brief.txt").read_text(encoding="utf-8").strip(),
    }


def render():
    ui = Path(__file__).with_name("ui")

    def read(name):
        return (ui / name).read_text(encoding="utf-8")

    packed = json.dumps(config(), ensure_ascii=True, separators=(",", ":"))
    packed = packed.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return protect(
        read("review.html")
        .replace("/*STYLE*/", read("style.css"))
        .replace("/*MODEL*/", read("review-model.js"))
        .replace("/*APP*/", read("review.js"))
        .replace("/*CONFIG*/null", packed)
    )


def worksheet_case(case, *, shifted=False):
    """Build a calculator example from the public figures alone."""
    b = case.brief
    sheet = calculate(b)
    cost = sheet.objective == "min"
    periods = int(re.findall(r"(\d+) (?:full years|times)", b.objective)[0]) if cost else 1
    rows = []
    for i, option in enumerate(b.options):
        name, text = option.split(" — ")
        a, v, c = map(int, re.findall(r"\d+", text))
        rows.append(dict(name=name, a=a, b=v, c=c, reported=sheet.totals[(i + int(shifted)) % 3]))
    return dict(mode="cost" if cost else "gain", periods=periods, rows=rows)


def _calculator_html(name, examples):
    ui = Path(__file__).with_name("ui")

    def read(filename):
        return (ui / filename).read_text(encoding="utf-8")

    packed = json.dumps(examples, ensure_ascii=True, separators=(",", ":"))
    packed = packed.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return protect(
        read(f"{name}.html")
        .replace("/*STYLE*/", read("style.css"))
        .replace("/*MODEL*/", read(f"{name}-model.js"))
        .replace("/*UI*/", read(f"{name}.js"))
        .replace("/*EXAMPLES*/null", packed)
    )


def render_worksheet():
    by_id = {c.id: c for c in generate()}
    examples = {
        "cost": worksheet_case(by_id["P321"], shifted=True),
        "gain": worksheet_case(by_id["P131"]),
    }
    return _calculator_html("worksheet", examples)


def render_order():
    """Include only the two public examples in the offline supplier comparison."""
    examples = {
        key: json.loads((ROOT / "examples" / f"{key}-quotes.json").read_bytes())
        for key in ("labels", "studio")
    }
    return _calculator_html("order", examples)
