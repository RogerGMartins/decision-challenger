"""Read twelve-project briefs from rendered text, without consulting stored terms."""

from itertools import combinations
import re


def parse(brief):
    opening, goal, header, *details = brief.splitlines()

    def amount(label):
        amounts = re.findall(r"(\d+) " + label, opening)
        if len(amounts) != 1:
            raise ValueError("ambiguous resource rule")
        return int(amounts[0])

    size = amount("distinct projects")
    budget = amount("credits")
    time = amount("hours")
    ((a, b),) = re.findall(r"Never combine ([A-L]) and ([A-L])\.", opening)
    options = {}
    for line in details:
        name, pieces = line.split(" | ")
        fields = pieces.split(" / ")
        key = name[0]
        if key in options:
            raise ValueError("duplicated project")
        options[key] = [int(s) if s.isnumeric() else s for s in fields]
    if sorted(options) != list("ABCDEFGHIJKL") or size != 5:
        raise ValueError("unsupported question")
    if header.endswith("normal points / disrupted points"):
        if "smaller of the two totals" not in goal:
            raise ValueError("unknown objective")

        def score(letters, points, last):
            return min(points, sum(last))

    elif header.endswith("points / units"):
        ((reward, limit),) = re.findall(
            r"single bonus of (\d+) points if total completed units are at least (\d+)\.", goal
        )

        def score(letters, points, last):
            return points + int(reward) * (sum(last) >= int(limit))

    elif header.endswith("base points / groups"):
        weights = {g: int(p) for g, p in re.findall(r"([U-Z])=(\d+)", goal)}
        if len(weights) != 6 or "only once" not in goal:
            raise ValueError("missing weights")

        def score(letters, points, last):
            return points + sum(weights[g] for g in set("".join(last)))

    elif header.endswith("hours / points"):
        ((bonus, x, y),) = re.findall(
            r"Add (\d+) points once if both ([A-L]) and ([A-L]) are chosen\.", goal
        )

        def score(letters, points, last):
            return points + int(bonus) * (x in letters and y in letters)

    else:
        raise ValueError("unreadable project type")
    answers = {}
    for choice in combinations(sorted(options), size):
        if a in choice and b in choice:
            continue
        cost, hours, gain, *rest = zip(*(options[k] for k in choice), strict=True)
        if sum(cost) <= budget and sum(hours) <= time:
            answers["".join(choice)] = score(choice, sum(gain), *([()] if not rest else rest))
    return answers
