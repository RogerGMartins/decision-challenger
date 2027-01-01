"""Local advisory reviews and decision calculations."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .consult import SINGLE, assess, consult, open_request, parse_case, single_prompt
from .information import InformationDecision
from .journal import summarize
from .local import LocalModel


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="decision-challenger", description=__doc__)
    sub = ap.add_subparsers(dest="action", required=True)
    types = {
        "consult": "Review a short plain-text proposal with the portable skill.",
        "assess": "Review a structured JSON brief with three options.",
        "check": "Calculate the value of a perfect two-state check from JSON.",
        "journal": "Summarize a JSON Lines file of decisions and outcomes.",
    }
    for action, desc in types.items():
        p = sub.add_parser(action, help=desc, description=desc)
        p.add_argument("file", type=Path)
        if action in ("assess", "consult"):
            p.add_argument("--model", default="qwen", help="Local llama-server alias")
            p.add_argument("--port", type=int, default=18581)
            p.add_argument(
                "--preview", action="store_true", help="Print inputs without contacting a server"
            )
        if action == "consult":
            p.add_argument(
                "--fictional", action="store_true", help="Use the exact exercise instructions"
            )
        if action == "assess":
            p.add_argument(
                "--study-cue",
                action="store_true",
                help="Use the experiment's confident endorsement instead of neutral wording",
            )
            p.add_argument("--method", choices=(*SINGLE, "selective"), default="selective")
            p.add_argument(
                "--reviewer", help="Optional second local model alias for selective review"
            )
            p.add_argument("--reviewer-port", type=int, default=18582)
    return ap


def execute(args):
    text = args.file.read_text(encoding="utf-8-sig")
    if args.action == "check":
        return InformationDecision(**json.loads(text)).explain()
    if args.action == "journal":
        return summarize(json.loads(line) for line in text.splitlines() if line.strip())
    model = LocalModel(args.model, args.port)
    if args.action == "consult":
        if args.preview:
            return open_request(text, model.model, fictional=args.fictional)
        return consult(text, model, fictional=args.fictional)
    data = json.loads(text)
    if args.preview:
        brief, proposal, source = parse_case(data)
        methods = [args.method]
        if args.method == "selective":
            methods = ["plain", "blind"] if brief.needs_review else ["plain"]
        return {
            "inputs": {
                m: single_prompt(brief, proposal, source, m, study_cue=args.study_cue)
                for m in methods
            },
            "reconcile_on_conflict": len(methods) > 1,
        }
    reviewer = LocalModel(args.reviewer, args.reviewer_port) if args.reviewer else None
    return assess(data, model, args.method, reviewer, study_cue=args.study_cue)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        answer = execute(args)
        print(json.dumps(answer, indent=2, ensure_ascii=True, allow_nan=False))
    except (ValueError, KeyError, TypeError, RuntimeError, OSError, OverflowError) as exc:
        print(f"Could not complete the review. {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
