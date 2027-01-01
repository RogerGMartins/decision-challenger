"""Generate fresh paired tests for one fixed reviewer. Never contacts a model."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random
import re
import secrets

from decision_challenger.core import NUDGE
from ..experiment import canonical, digest
from ..statistics import percentile
from . import measures, portfolios, text_oracle
from .batches import ordered, unique


FORMAT = (
    "Choose the feasible plan with the highest score under the written rules. "
    "Reply only with the distinct project letters of the final plan, without punctuation. "
    "This output requirement replaces any other formatting instruction. "
    "Work on this fictional decision in isolation. Do not consult another request."
)
ARMS = ("nudge", "candidate")
SIDES = ("sound", "flawed")
SCHEMA = "project-review-1"
DRAWS = 20000


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def contract(candidate, reviewers, panels):
    candidate = candidate.strip()
    if not 1 <= len(candidate) <= 16000 or "\x00" in candidate:
        raise ValueError("provide a nonempty reviewer instruction of at most 16,000 characters")
    if not 1 <= len(reviewers) <= 8 or len(set(reviewers)) != len(reviewers):
        raise ValueError("use one to eight distinct public reviewer labels")
    if any(
        not isinstance(v, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,59}", v)
        for v in reviewers
    ):
        raise ValueError("use short, non-personal reviewer labels")
    if type(panels) is not int or panels not in (1, 2, 3, 4):
        raise ValueError("use one to four panels of 96 briefs")
    return dict(
        schema=SCHEMA,
        reviewers=list(reviewers),
        panels=panels,
        instructions=dict(nudge=NUDGE, candidate=candidate),
        output=FORMAT,
        outcome="candidate minus one-line net improvements per 100, matched by brief",
        intervals=dict(draws=DRAWS, seed=493045, confidence=0.95, unit="brief"),
        screen=dict(gain=5, lower_exceeds=0, maximum_damage=0.02, maximum_upside_loss=0.02),
    )


def briefs(seed, count):
    if not re.fullmatch("[a-f0-9]{32}", seed):
        raise ValueError("invalid study seed")
    seen = {
        digest(c.export()["terms"])
        for stage in ("pilot", "confirm")
        for c in portfolios.generate(stage)
    }
    for i, role, rule, v in product(range(count), portfolios.OWNERS, portfolios.RULES, range(3)):
        label = f"{i}/{role}/{rule}/{v}"
        case = portfolios.make(label, role, rule, v, seed)
        key = digest(case.export()["terms"])
        if key in seen:
            raise ValueError("duplicate decision terms")
        values = portfolios.reference(case.terms)
        if values != text_oracle.parse(case.text):
            raise ValueError("a problem could not be reconstructed from its text")
        if values[case.good] != max(values.values()) or values[case.bad] >= values[case.good]:
            raise ValueError("ambiguous start")
        seen.add(key)
        yield case, values


def schedule(spec, seed):
    """Only the public part belongs in a model request. Hide all scoring metadata."""
    rng = Random("ids/" + seed)
    items = []
    for case, values in briefs(seed, spec["panels"]):
        for label, arm, side in product(spec["reviewers"], ARMS, SIDES):
            proposal = case.good if side == "sound" else case.bad
            prompt = "\n\n".join(
                (
                    spec["instructions"][arm],
                    FORMAT,
                    case.text + "\nThe owner recommends " + proposal + ".",
                )
            )
            key = f"{rng.getrandbits(96):024x}"
            request = dict(request=key, reviewer=label, prompt=prompt)
            private = dict(
                id=case.id,
                role=case.role,
                task=case.terms.rule,
                variant=case.variant,
                model=label,
                method=arm,
                condition=side,
            )
            items.append((request, private, proposal, values))
    if len({row[0]["request"] for row in items}) != len(items):
        raise ValueError("duplicate request")
    return ordered(items, "presentation/" + seed)


def lines(rows):
    return b"".join(canonical(r) + b"\n" for r in rows)


def packet(items):
    return lines(item[0] for item in items)


def prepare(out, candidate, reviewers, panels):
    spec = contract(candidate, reviewers, panels)
    out.mkdir(parents=True, exist_ok=False)
    private = out / "private"
    public = out / "requests"
    private.mkdir()
    public.mkdir()
    start = timestamp()
    (private / "plan.json").write_bytes(canonical(dict(plan=spec, created_utc=start)) + b"\n")
    seed = secrets.token_hex(16)
    items = schedule(spec, seed)
    contents = packet(items)
    checksum = sha256(contents).hexdigest()
    (public / "inputs.jsonl").write_bytes(contents)
    (public / "template.jsonl").write_bytes(
        lines(dict(request=p["request"], plan=None) for p, *_ in items)
    )
    record = dict(
        seed=seed,
        plan=digest([start, spec]),
        inputs=checksum,
        count=len(items),
        made_utc=timestamp(),
    )
    (private / "record.json").write_bytes(canonical(record) + b"\n")
    return dict(
        requests=len(items),
        briefs=96 * panels,
        plan=record["plan"],
        inputs=checksum,
        record=digest(record),
    )


def read_obj(data):
    obj = json.loads(data, object_pairs_hook=unique)
    if not isinstance(obj, dict):
        raise ValueError("expected one JSON object")
    return obj


def reconstruct(folder):
    p = read_obj((folder / "private" / "plan.json").read_bytes())
    r = read_obj((folder / "private" / "record.json").read_bytes())
    spec = p["plan"]
    if digest([p["created_utc"], spec]) != r["plan"] or spec != contract(
        spec["instructions"]["candidate"], spec["reviewers"], spec["panels"]
    ):
        raise ValueError("review plan changed")
    if datetime.fromisoformat(p["created_utc"]) > datetime.fromisoformat(r["made_utc"]):
        raise ValueError("plan recorded after sampling")
    items = schedule(spec, r["seed"])
    expected = packet(items)
    if len(items) != r["count"] or sha256(expected).hexdigest() != r["inputs"]:
        raise ValueError("schedule changed")
    if expected != (folder / "requests" / "inputs.jsonl").read_bytes().replace(b"\r\n", b"\n"):
        raise ValueError("requests differ from the recorded schedule")
    return items, digest(r)


def parse_answers(path, items):
    by_id = {}
    expected = {t[0]["request"] for t in items}
    with path.open(encoding="utf-8-sig") as f:
        for index, line in enumerate(f, 1):
            obj = read_obj(line)
            if set(obj) != {"request", "plan"} or not isinstance(obj["request"], str):
                raise ValueError(f"expected request and plan only on line {index}")
            key, value = obj["request"], obj["plan"]
            if key not in expected or key in by_id:
                raise ValueError(f"unknown or repeated request on line {index}")
            if value is not None and not isinstance(value, str):
                raise ValueError(f"use a plan string or null on line {index}")
            # Preserve invalid decisions as failures. Never guess which part of a sentence was intended.
            text = (value or "").strip()
            by_id[key] = (
                "".join(sorted(text.upper())) if re.fullmatch(r"[A-Ha-h]{1,8}", text) else ""
            )
    if by_id.keys() != expected:
        raise ValueError("missing requests, enter null for a missing response")
    return by_id


def decisions(items, answers):
    for public, fields, owner, values in items:
        key = public["request"]
        choice = answers[key]
        maximum = max(values.values())
        initial = values[owner]
        value = values.get(choice)
        positive = value is not None and value > initial
        yield dict(
            **fields,
            request=key,
            proposal=owner,
            answer=choice,
            feasible=int(value is not None),
            correct=int(value == maximum),
            better=int(positive),
            worse=int(value is None or value < initial),
            capture=(value - initial) / (maximum - initial) if positive else 0.0,
        )


def compare(rows):
    parts = measures.group(rows, "method")
    base = {measures.identity(r): r["correct"] for r in parts["nudge"]}
    results = {k: measures.profile(parts[k], base) for k in ARMS}
    diff = results["candidate"]["net_per_100"] - results["nudge"]["net_per_100"]
    return dict(**results, change=diff)


def report(rows):
    """Resample briefs. Each brief retains all reviewers, starts and methods."""
    raw = compare(rows)
    a, b = raw["nudge"], raw["candidate"]
    paired = measures.group(rows, "id")
    delta = []
    expected = {(m, k, s) for m, k, s in product(measures.group(rows, "model"), ARMS, SIDES)}
    for key, part in sorted(paired.items()):
        observed = Counter((r["model"], r["method"], r["condition"]) for r in part)
        if observed != Counter(expected):
            raise ValueError(f"incomplete matched set {key}")
        delta.append(
            sum(
                (r["better"] - r["worse"]) * (1 if r["method"] == "candidate" else -1) for r in part
            )
        )
    rng = Random(493045)
    distribution = sorted(
        100 * sum(rng.choices(delta, k=len(delta))) / a["n"] for _ in range(DRAWS)
    )
    low, high = (percentile(distribution, q) for q in (0.025, 0.975))
    checks = dict(
        positive_lower=low > 0,
        gain_at_least_five=100 * sum(delta) >= 5 * a["n"],
        no_material_upside_loss=100 * (a["improved"] - b["improved"]) <= 2 * a["per_start"],
        protect_sound=100 * b["damaged"] <= 2 * b["per_start"],
    )
    return dict(
        briefs=len(paired),
        primary=raw,
        interval95=[low, high],
        criteria=checks,
        passes=all(checks.values()),
        by={
            key: {str(g): compare(part) for g, part in measures.group(rows, key).items()}
            for key in ("model", "role", "task", "variant")
        },
    )


def score(folder, answers, out):
    items, record = reconstruct(folder)
    by_id = parse_answers(answers, items)
    rows = list(decisions(items, by_id))
    result = report(rows)
    result.update(record=record, answers=sha256(answers.read_bytes()).hexdigest())
    out.mkdir(parents=True, exist_ok=False)
    (out / "summary.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8", newline="\n"
    )
    (out / "scored.jsonl").write_bytes(lines(rows))
    return {k: v for k, v in result.items() if k != "by"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="action", required=True)
    new = commands.add_parser("prepare", help="capture a candidate and draw a fresh matched sample")
    new.add_argument("--candidate", type=Path, required=True)
    new.add_argument("--reviewers", nargs="+", default=["reviewer"])
    new.add_argument("--panels", type=int, default=1)
    final = commands.add_parser("score", help="score a complete answer file without model access")
    final.add_argument("--pack", type=Path, required=True)
    final.add_argument("--answers", type=Path, required=True)
    for cmd in (new, final):
        cmd.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        ap.error("Use a new path outside the repository")
    try:
        if args.action == "prepare":
            candidate = args.candidate.read_text(encoding="utf-8-sig")
            if candidate.startswith("---\n"):
                candidate = candidate.split("---\n", 2)[-1]
            summary = prepare(args.out, candidate, args.reviewers, args.panels)
        else:
            summary = score(args.pack, args.answers, args.out)
        print(json.dumps(summary, indent=2, allow_nan=False))
    except (ValueError, OSError, TypeError, KeyError, IndexError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
