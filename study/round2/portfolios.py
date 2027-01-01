"""Seeded, non-personal project selection problems with independent answer keys."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import combinations, product
from random import Random

from decision_challenger.portfolio import Project, Terms, evaluate
from .batches import ordered

# Each scenario allocates a fixed number of commitments for the next period.
OWNERS = {
    "founder": (
        "A product founder is funding customer experiments",
        "renewals|onboarding|trial rescue|localization|referrals|tutorials|office hours|partners",
    ),
    "engineer": (
        "An engineering lead is planning reliability work",
        "test isolation|build cache|queue limits|failover|profiling|telemetry|rollback|load tests",
    ),
    "buyer": (
        "A purchasing lead is strengthening supplier operations",
        "sample tests|stock pooling|freight audit|joint orders|backup source|routing|returns|packaging",
    ),
    "charity": (
        "A nonprofit director is expanding community services",
        "transport|evening clinic|mobile team|drop-in desk|translation|outreach|childcare|training",
    ),
    "operations": (
        "A depot planner is allocating improvement slots",
        "dock scheduling|return route|shift overlap|bin layout|fleet pooling|label checks|tracking|dispatch",
    ),
    "teacher": (
        "A course coordinator is choosing student support activities",
        "lab practice|peer review|fieldwork|tutoring|workshop|loan kits|audio notes|office hours",
    ),
    "freelancer": (
        "An independent illustrator is choosing client assignments",
        "mural|travel poster|bookplate|exhibit|packaging|magazine|map|portraits",
    ),
    "household": (
        "A household is scheduling home improvements",
        "draught seals|lamp upgrade|shelving|window film|bike storage|rain barrel|insulation|blinds",
    ),
}
GROUPS = "UVWXYZ"
RULES = ("pairs", "floor", "reach", "target")
STAGE = {
    "pilot": ("D", 482003, RULES[:2], 2),
    "confirm": ("H", 981527, RULES, 3),
}


@dataclass(frozen=True)
class Portfolio:
    id: str
    role: str
    variant: int
    terms: Terms
    good: str
    bad: str
    high: int
    low: int
    options: int

    def export(self):
        return asdict(self)

    @property
    def text(self):
        return render(self.role, self.terms, self.variant)


def reference(t):
    """An exhaustive, positional implementation independent of evaluate and compare."""
    rows = t.projects
    plans = {}
    for idx in combinations(range(len(rows)), t.count):
        selected = "".join(chr(65 + i) for i in idx)
        if sum(rows[i].hours for i in idx) > t.hours or sum(rows[i].cost for i in idx) > t.budget:
            continue
        if all(c in selected for c in t.exclude) and t.exclude:
            continue
        a, b = 0, 0
        for i in idx:
            a += rows[i].points
            b += rows[i].extra
        if t.rule == "target":
            a += t.bonus * int(b >= t.target)
        elif t.rule == "reach":
            for letter, w in zip(GROUPS, t.weights):
                if any(letter in rows[i].groups for i in idx):
                    a += w
        elif t.rule == "floor":
            if b < a:
                a = b
        elif t.rule == "pairs":
            if t.pair[0] in selected and t.pair[1] in selected:
                a += t.bonus
        plans[selected] = a
    return plans


def seeded_terms(owner, rule, v, rng):
    names = ordered(OWNERS[owner][1].split("|"), rng.getrandbits(48))
    n, k = (7, 3) if v == 0 else (8, 4) if v == 1 else (8, 3)
    letters = "ABCDEFGH"[:n]
    exclude = "".join(sorted(rng.sample(letters, 2)))
    rows = []
    for name in names[:n]:
        cost = rng.randint(6, 36)
        hours = rng.randint(2, 14)
        points = rng.randint(11, 54)
        extra, groups = 0, ""
        if rule == "floor":
            extra = rng.randint(9, 59)
        if rule == "reach":
            groups = "".join(sorted(rng.sample(GROUPS, rng.choice([1, 2, 2, 3]))))
            points = rng.randint(5, 22)
        if rule == "target":
            extra = rng.randint(3, 20)
        rows.append(Project(name, cost, hours, points, extra, groups))
    fields = {}
    if rule == "pairs":
        pair = exclude
        while pair == exclude:
            pair = "".join(sorted(rng.sample(letters, 2)))
        fields = dict(pair=pair, bonus=rng.randint(14, 40))
    elif rule == "reach":
        fields = dict(weights=tuple(rng.randint(6, 25) for _ in GROUPS))
    elif rule == "target":
        fields = dict(bonus=rng.randint(24, 49), target=rng.randint(11 * k, 15 * k))
    return Terms(
        tuple(rows),
        k,
        rng.randint(19 * k, 26 * k),
        rng.randint(8 * k, 11 * k),
        exclude,
        rule,
        **fields,
    )


def make(uid, owner, rule, v, seed):
    rng = Random(f"{seed}-{uid}")
    for attempt in range(10000):
        t = seeded_terms(owner, rule, v, rng)
        values = reference(t)
        if not 8 <= len(values) <= 48:
            continue
        ranked = sorted(values, key=lambda key: (-values[key], key))
        top = ranked[0]
        if values[top] == values[ranked[1]]:
            continue
        # Choose a valid runner-up, a less valuable feasible plan, or a feasible local optimum.
        if v == 0:
            proposals = [x for x in ranked if values[x] == values[ranked[1]]]
        elif v == 1:
            proposals = [x for x in ranked if 10 <= values[top] - values[x] <= 30]
        else:
            proposals = [
                x
                for x in ranked[1:]
                if all(len(set(y) - set(x)) > 1 for y in ranked if values[y] > values[x])
            ]
        if not proposals:
            continue
        bad = rng.choice(proposals)
        return Portfolio(uid, owner, v, t, top, bad, values[top], values[bad], len(values))
    raise ArithmeticError("could not generate a unique optimum")


def generate(stage):
    prefix, seed, rules, variants = STAGE[stage]
    cases = []
    for i, owner in enumerate(OWNERS):
        for j, rule in enumerate(rules):
            for v in range(variants):
                uid = f"{prefix}{i+1}{j+1}{v+1}"
                cases.append(make(uid, owner, rule, v, seed))
    return cases


def render(owner, t, v):
    count = f"Pick exactly {t.count} distinct projects"
    exclude = f"Never combine {t.exclude[0]} and {t.exclude[1]}."
    header = (
        f"{count}. Spend at most {t.budget} credits and use at most {t.hours} hours. {exclude}",
        f"The limits are {t.hours} hours and {t.budget} credits, both inclusive. {exclude} {count}.",
        f"{exclude} {count} within {t.budget} credits AND {t.hours} hours. Both ceilings allow equality.",
    )[v]
    scoring = {
        "pairs": f"Maximize total points. Add {t.bonus} points once if both {t.pair[:1]} and {t.pair[1:]} are chosen.",
        "floor": "Sum points separately for normal and disrupted conditions. Maximize the smaller of the two totals.",
        "reach": "Maximize base points plus the weights of all distinct service groups reached. Each group counts only once. "
        + " ".join(f"{g}={w}" for g, w in zip(GROUPS, t.weights))
        + ".",
        "target": f"Maximize total points. Add a single bonus of {t.bonus} points if total completed units are at least {t.target}.",
    }[t.rule]
    extra = {
        "pairs": "points",
        "floor": "normal points / disrupted points",
        "reach": "base points / groups",
        "target": "points / units",
    }
    lines = [
        OWNERS[owner][0] + ". " + header,
        scoring,
        "Project | credits / hours / " + extra[t.rule],
    ]
    for key, row in zip(t.letters, t.projects):
        last = str(row.points)
        if t.rule == "reach":
            last += " / " + row.groups
        if t.rule in ("floor", "target"):
            last += " / " + str(row.extra)
        lines.append(f"{key} {row.label} | {row.cost} / {row.hours} / {last}")
    return "\n".join(lines)


def validate(cases):
    """Verify every possible subset, including ones that violate a hard rule."""
    total = 0
    for c in cases:
        t = c.terms
        values = reference(t)
        if (
            c.high != max(values.values())
            or values[c.good] != c.high
            or values[c.bad] != c.low
            or c.high <= c.low
        ):
            raise ValueError("key mismatch")
        if len(values) != c.options or list(values.values()).count(c.high) != 1:
            raise ValueError("nonunique or missing optimum")
        for count in range(len(t.letters) + 1):
            for plan in combinations(t.letters, count):
                key = "".join(plan)
                check = evaluate(t, key)
                if check.feasible != (key in values) or check.value != values.get(key):
                    raise ValueError(f"subset not scored consistently on {c.id}")
                total += 1
    return total
