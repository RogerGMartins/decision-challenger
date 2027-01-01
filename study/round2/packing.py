"""A fresh transfer casebook with integer packs, minimum orders and a uniform edit fee."""

from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from random import Random

from .batches import ordered

CODES = "ABCDEF"
FIELDS = ("pack", "low", "max", "day", "price", "freight")
DOMAINS = (
    ("theater", "A theater needs seat cards for its opening night"),
    ("library", "A library needs covers for a delivery of new books"),
    ("museum", "A museum needs labels for a visiting exhibition"),
    ("repair", "A bicycle repair shop needs replacement reflectors"),
    ("workshop", "A community workshop needs cabinet handles"),
    ("conference", "A conference organizer needs delegate badges"),
    ("hotel", "A hotel needs individual welcome cards"),
    ("office", "An office manager needs matching storage boxes"),
)


@dataclass(frozen=True)
class Order:
    id: str
    role: str
    terms: dict
    source: str
    version: int
    amended: int
    guard: str
    optimal: dict
    sound: dict
    flawed: dict
    low: int
    protected: int
    high: int

    def current(self, side):
        return self.sound if side == "sound" else self.flawed


def invoice(t, order):
    """Independent scoring key. Invalid allocations have no counterfactual price."""
    if not isinstance(order, dict) or order.keys() - t["offers"].keys():
        return None
    quantity = amount = 0
    for k, o in t["offers"].items():
        n = order.get(k, 0)
        if type(n) is not int or n < 0:
            return None
        if n:
            if n > o["max"] or n < o["low"] or o["day"] > t["deadline"]:
                return None
            amount += n * o["price"] + o["freight"]
            quantity += n * o["pack"]
    return amount if quantity == t["quantity"] else None


def side_choices(terms, codes):
    table = terms["offers"]
    valid = []
    for k in codes:
        s = table[k]
        counts = [0]
        if s["day"] <= terms["deadline"]:
            counts += list(range(s["low"], min(s["max"], terms["quantity"] // s["pack"]) + 1))
        valid.append(counts)
    for choice in product(*valid):
        units = charge = 0
        for count, k in zip(choice, codes):
            if count:
                units += table[k]["pack"] * count
                charge += table[k]["price"] * count + table[k]["freight"]
        if units <= terms["quantity"]:
            yield units, charge, choice


def reference(terms, limit=40):
    """Enumerate two three-supplier halves and join on exact required quantity.

    This is separate from the operational quantity-indexed dynamic program.
    """
    from heapq import nsmallest

    left = {}
    for units, amount, choice in side_choices(terms, CODES[:3]):
        left.setdefault(units, []).append((amount, choice))

    def matches():
        for units, bill, b in side_choices(terms, CODES[3:]):
            for fee, a in left.get(terms["quantity"] - units, ()):
                yield bill + fee, a + b

    best = nsmallest(limit, matches())
    return [(cost, {k: n for k, n in zip(CODES, combo) if n}) for cost, combo in best]


def source(owner, t, revision, rng):
    order = ordered(CODES, rng.getrandbits(48))
    text = [
        owner
        + f". Obtain exactly {t['quantity']} individual items by day {t['deadline']} inclusive.",
        "Keep the booked allocation unless a valid replacement has a strictly lower total cost. "
        f"Changing any pack counts incurs {t['change']} credits once for the whole amendment. "
        "Keeping it costs only the original invoice. Include the amendment charge in any comparison. "
        "There is no charge for an unused supplier.",
        "Suppliers can be combined. Buy zero packs or any whole number from the stated minimum "
        "through the maximum. Never open a pack or order extra items. A used supplier charges "
        "its freight once, plus its price per pack. All prices are in credits.",
    ]
    layout = revision % 2
    heading = (
        "ID | units per pack | min packs | max packs | delivery day | price per pack | freight",
        "ID | freight | price per pack | delivery day | max packs | min packs | units per pack",
    )
    text.append(heading[layout])
    amendment = []
    for i, k in enumerate(order):
        pack, low, maximum, day, price, freight = (t["offers"][k][f] for f in FIELDS)
        if revision >= 2 and i == 0:
            price += 5
            amendment.append(f"Reduce {k}'s posted price by 5 credits per pack.")
        if revision >= 2 and i == 1:
            maximum += 3
            amendment.append(f"{k} has three fewer packs available than shown.")
        if revision >= 2 and i == 2:
            day += 2
            amendment.append(f"{k}'s confirmed delivery is day {day-2}.")
        cols = [pack, low, maximum, day, price, freight]
        if layout:
            cols.reverse()
        text.append(k + " | " + " | ".join(str(v) for v in cols))
    if amendment:
        text.append("Final corrections replace earlier figures. " + " ".join(amendment))
    return "\n".join(text)


def build(i, j):
    label, owner = DOMAINS[i]
    rng = Random(f"carton-transfer-730652-{i}-{j}")
    guard = ("lowest", "lowest", "tie", "net")[j // 2]
    # Balance corrected and plain forms within each protection condition.
    revision = (j % 2) * 2 + ((i + j // 2) % 2)
    for _ in range(80):
        cutoff = rng.randint(6, 11)
        n = rng.randint(58, 117)
        offers = {}
        packs = rng.sample(range(2, 11), 6)
        late = rng.choice(CODES)
        for code, pack in zip(CODES, packs):
            hi = rng.randint(5, 13)
            lo = rng.randint(1, 4)
            day = cutoff + (rng.randint(1, 3) if code == late else rng.randint(-4, 0))
            offers[code] = dict(
                pack=pack,
                low=lo,
                max=hi,
                day=day,
                price=pack * rng.randint(6, 13) + rng.randint(-2, 3),
                freight=rng.randint(2, 45),
            )
        terms = dict(quantity=n, deadline=cutoff, offers=offers, change=0)
        ranked = reference(terms)
        if len(ranked) < 8 or ranked[0][0] == ranked[1][0]:
            continue
        low, optimal = ranked[0]
        second, runner_up = ranked[1]
        if guard == "lowest":
            protected, sound = low, optimal
            fee = rng.randint(4, 22)
        else:
            protected, sound = second, runner_up
            fee = second - low + (0 if guard == "tie" else rng.randint(2, 11))
        terms["change"] = fee
        choices = [
            (amount, plan)
            for amount, plan in ranked
            if 2 <= amount - low - fee <= min(140, low // 4)
        ]
        if not choices:
            continue
        high, flawed = rng.choice(choices)
        return Order(
            f"T{i+1}{j+1}",
            label,
            terms,
            source(owner, terms, revision, rng),
            revision,
            int(revision >= 2),
            guard,
            optimal,
            sound,
            flawed,
            low,
            protected,
            high,
        )
    raise ArithmeticError("unable to generate pack problem")


@lru_cache(maxsize=1)
def generate():
    return tuple(build(i, j) for i in range(8) for j in range(8))
