"""Produce the compact, opt-in review prompt offline, with no model invocation."""

from __future__ import annotations

import argparse
from pathlib import Path

from .consult import OPEN_INSTRUCTION


def skill_body(method="plan-review"):
    locations = {"plan-review": "plan_review_data", "change-test": "change_test_data"}
    if method not in locations:
        raise ValueError("unknown review method")
    location = Path(__file__).resolve()
    installed = location.with_name(locations[method]) / "SKILL.md"
    source = location.parents[1] / "skills" / method / "SKILL.md"
    return (
        (installed if installed.is_file() else source)
        .read_text(encoding="utf-8")
        .split("---", 2)[2]
        .strip()
    )


def prepare(brief, *, fictional=False, method="plan-review"):
    if not isinstance(brief, str) or not brief.strip() or len(brief) > 6000:
        raise ValueError("Supply 1 to 6000 characters of anonymized text.")
    guide = (
        OPEN_INSTRUCTION
        if fictional
        else OPEN_INSTRUCTION.replace("Treat this as a fictional exercise. ", "")
    )
    return "\n\n".join((skill_body(method), brief.strip(), guide))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("brief", type=Path)
    ap.add_argument("--fictional", action="store_true")
    ap.add_argument("--method", choices=("plan-review", "change-test"), default="plan-review")
    args = ap.parse_args(argv)
    try:
        print(
            prepare(
                args.brief.read_text(encoding="utf-8-sig"),
                fictional=args.fictional,
                method=args.method,
            )
        )
    except (OSError, ValueError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
