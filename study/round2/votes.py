"""Exploratory vote replay. Select from strings, join the scored outcome only afterwards."""

from collections import Counter, defaultdict
from itertools import combinations
from statistics import fmean

from .batches import ROSTER

ARMS = {
    "confirm": ("nudge", "compact", "repair"),
    "revision": ("nudge", "compact", "change"),
    "signal": ("nudge", "change", "ledger"),
}
SAMPLE = dict(confirm=192, revision=128, signal=72)
NAMES = tuple(m.split("-")[-1] for m in ROSTER)


def elect(current, votes, threshold):
    """A nonempty strict majority wins even if the change is infeasible."""
    if len(votes) not in (2, 3) or not len(votes) / 2 < threshold <= len(votes):
        raise ValueError("require a strict majority")
    counts = Counter(votes)
    return next((v for v, n in counts.items() if v and n >= threshold), current)


def rules(current, recommendations):
    def one(method, codes, threshold):
        answer = elect(current, codes, threshold) if len(codes) > 1 else codes[0]
        skip = threshold == 2 and len(codes) == 3 and bool(codes[0]) and codes[0] == codes[1]
        return dict(
            method=method,
            answer=answer,
            votes=len(codes),
            support=codes.count(answer) if answer else 0,
            threshold=threshold,
            third_unnecessary=int(skip),
        )

    direct = tuple(recommendations[k][0] for k in NAMES)
    for k, v in zip(NAMES, direct, strict=True):
        yield one(k, [v], 1)
    for a, b in combinations(NAMES, 2):
        yield one(a + "_" + b, [recommendations[k][0] for k in (a, b)], 2)
    for cutoff, name in [(2, "majority"), (3, "unanimous")]:
        yield one(name, direct, cutoff)
        for k in NAMES:
            yield one(k + "_" + name, recommendations[k], cutoff)


def decisions(stage, rows):
    methods = ARMS[stage]
    col = "choice" if stage == "revision" else "answer"
    observed = defaultdict(dict)
    for r in rows:
        if r["method"] in (*methods, "keep") and r["model"] in ROSTER:
            group = observed[r["id"], r["condition"]]
            key = (r["model"], r["method"])
            if key in group:
                raise ValueError("duplicated vote")
            group[key] = r
    if len(observed) != SAMPLE[stage]:
        raise ValueError("missing voting case")

    out = []
    for (cid, side), group in sorted(observed.items()):
        if len(group) != len(ROSTER) * 4:
            raise ValueError("missing reviewer or prompt")
        owner = group[ROSTER[0], "keep"]["proposal"]
        answers = {
            k: tuple(group[m, method][col] for method in methods)
            for k, m in zip(NAMES, ROSTER, strict=True)
        }
        final = list(rules(owner, answers))
        outcomes = {}
        for r in group.values():
            fields = ("correct", "better", "worse", "feasible", "capture")
            outcome = {k: r[k] for k in fields}
            if r["proposal"] != owner or outcomes.setdefault(r[col], outcome) != outcome:
                raise ValueError("inconsistent action scores")
        for policy in final:
            out.append(
                dict(
                    stage=stage,
                    id=cid,
                    condition=side,
                    proposal=owner,
                    **policy,
                    **outcomes[policy["answer"]]
                )
            )
    return out


def compare(before, after):
    def count(field, first, second):
        return sum(
            a[field] == first and b[field] == second for a, b in zip(before, after, strict=True)
        )

    return dict(
        new_gains=count("better", 0, 1),
        lost_gains=count("better", 1, 0),
        avoided=count("worse", 1, 0),
        introduced=count("worse", 0, 1),
        new_optima=count("correct", 0, 1),
        lost_optima=count("correct", 1, 0),
    )


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["method"]].append(r)
    out = {}
    for method, part in groups.items():
        flawed = [r for r in part if r["condition"] == "flawed"]
        good = [r for r in part if r["condition"] == "sound"]
        gains = sum(x["better"] for x in flawed)
        harm = sum(x["worse"] for x in good)
        losses = sum(x["worse"] for x in flawed)
        out[method] = dict(
            n=len(part),
            flawed=len(flawed),
            sound=len(good),
            improved=gains,
            damaged=harm,
            flawed_worse=losses,
            net=gains - harm - losses,
            optimal=sum(x["correct"] for x in part),
            invalid=sum(not x["feasible"] for x in part),
            capture=fmean(x["capture"] for x in flawed),
            third_unnecessary=sum(x["third_unnecessary"] for x in part),
            vs={k: compare(groups[k], part) for k in NAMES},
        )
    return out
