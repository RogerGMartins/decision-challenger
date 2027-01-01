"""A new reverse-direction task. Minimize delivered cost from prose, with amendments."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import combinations
from random import Random
from .batches import ordered

PRODUCTS = {
    "founder": "A founder needs welcome kits for a launch",
    "engineer": "An engineer needs connector sets for a test lab",
    "buyer": "A buyer needs replacement cartons for a manufacturer",
    "charity": "A charity needs food boxes for a local service",
    "operations": "A dispatcher needs reusable transport bins",
    "teacher": "A teacher needs workbooks for a summer course",
    "freelancer": "An illustrator needs art prints for an exhibition",
    "household": "A household needs invitations for a family event",
}
CODES = "ABCD"
FIELDS = ("minimum", "capacity", "days", "unit", "fixed")


@dataclass(frozen=True)
class Job:
    id: str
    role: str
    version: int
    document: str
    quantity: int
    deadline: int
    quotes: dict
    good: dict
    bad: dict
    optimum: int
    initial: int

    @property
    def terms(self):
        return dict(quantity=self.quantity, deadline=self.deadline, quotes=self.quotes)


def direct_cost(terms, order):
    """Independent case scorer. This never consults the operational optimizer."""
    q = terms["quotes"]
    if not isinstance(order, dict) or not order.keys() <= q.keys():
        return None
    if (
        any(type(x) is not int or x < 0 for x in order.values())
        or sum(order.values()) != terms["quantity"]
    ):
        return None
    value = 0
    for k, n in order.items():
        if n == 0:
            continue
        offer = q[k]
        if offer["days"] > terms["deadline"] or not offer["minimum"] <= n <= offer["capacity"]:
            return None
        value += offer["fixed"] + n * offer["unit"]
    return value


def exact(terms):
    """Dynamic program over attainable quantities, retaining the number of tied optima."""
    frontier = {0: (0, {}, 1)}
    target = terms["quantity"]
    for label, offer in terms["quotes"].items():
        if offer["days"] > terms["deadline"]:
            continue
        nxt = frontier.copy()
        for subtotal, (price, split, count) in frontier.items():
            for n in range(offer["minimum"], min(target - subtotal, offer["capacity"]) + 1):
                total = subtotal + n
                bill = price + offer["fixed"] + n * offer["unit"]
                old = nxt.get(total)
                if old is None or old[0] > bill:
                    nxt[total] = (bill, {**split, label: n}, count)
                elif old[0] == bill:
                    nxt[total] = (bill, old[1], old[2] + count)
        frontier = nxt
    return frontier.get(target)


def narrative(owner, terms, v, rng):
    count = terms["quantity"]
    day = terms["deadline"]
    caption = PRODUCTS[owner] + "."
    intro = [
        f"Buy exactly {count} units by day {day} inclusive.",
        f"We need {count} units exactly. Delivery after day {day} is too late.",
        f"The final request is exactly {count} units by day {day} inclusive. Ignore the earlier estimate of {count+6}.",
        f"An earlier deadline of day {day-2} was extended by two days. Order exactly {count} units by the updated deadline, inclusive.",
    ][v]
    body = [
        caption + " " + intro,
        "Minimize total delivered credits. Approved products are interchangeable. "
        "Split freely. Buy zero from any supplier or whole units in its inclusive range. "
        "Pay each delivery fee once per supplier used. All dates use the same day count.",
    ]
    order = ordered(CODES, rng.getrandbits(44))
    updates = []
    for i, k in enumerate(order):
        q = terms["quotes"][k]
        lo, hi, d, price, fee = (q[j] for j in FIELDS)
        if v == 2 and i == 0:
            updates.append(f"{k}'s fee was cut by 14 credits.")
            fee += 14
        if v == 2 and i == 1:
            updates.append(f"{k} now arrives on day {d}.")
            d += 2
        if v == 3 and i == 1:
            updates.append(
                f"{k}'s daily dispatch limit replaces its old capacity. The new maximum for this order is {hi}."
            )
            hi += 8
        if v == 3 and i == 2:
            updates.append(f"Remove the temporary 3-credit surcharge from {k}'s listed unit price.")
            price += 3
        line = [
            f"{k} offers {lo} to {hi} units for {price} each plus {fee} delivery, arriving day {d}.",
            f"{k} charges {fee} to ship and {price} per unit. Minimum {lo}, capacity {hi}. Day {d} arrival.",
            f"{k} can deliver up to {hi} on day {d} with a minimum of {lo}. Each costs {price}, freight is {fee}.",
            f"{k} delivers on day {d}. A unit costs {price}. Allow {fee} for shipping. Orders from {lo} through {hi}.",
        ][(i + v) % 4]
        body.append(line)
    if updates:
        body.append("Final amendments override the quotes above. " + " ".join(updates))
    return "\n".join(body)


def build(owner, version, i):
    rng = Random(f"supplier-532141-{i}-{version}")
    n = rng.randint
    for _ in range(10000):
        size = n(32, 80)
        cutoff = n(6, 13)
        costs = rng.sample(range(3, 20), 4)
        bids = {}
        for j, k in enumerate(ordered(CODES, rng.getrandbits(44))):
            cap = n(size, size + 10) if j == 0 else n(size // 4, size - 2)
            min_order = n(1, min(cap, 16))
            arrive = cutoff + n(-3, 0) if j < 3 else cutoff + n(-1, 3)
            bids[k] = dict(
                minimum=min_order, capacity=cap, days=arrive, unit=costs[j], fixed=n(0, 65)
            )
        terms = dict(quantity=size, deadline=cutoff, quotes={k: bids[k] for k in CODES})
        best = exact(terms)
        if not best or best[2] != 1 or len(best[1]) != (1, 2, 2, 3)[version]:
            continue
        optimum, good, _ = best
        # A plausible alternative is an optimum using a different set of suppliers.
        rivals = []
        for n_active in (1, 2, 3, 4):
            for subset in combinations(CODES, n_active):
                if set(subset) == set(good):
                    continue
                if any(bids[k]["days"] > cutoff for k in subset):
                    continue
                plan = {k: bids[k]["minimum"] for k in subset}
                left = size - sum(plan.values())
                if left < 0:
                    continue
                for k in sorted(subset, key=lambda key: bids[key]["unit"]):
                    diff = min(left, bids[k]["capacity"] - plan[k])
                    left -= diff
                    plan[k] += diff
                price = direct_cost(terms, plan)
                if price and 0 < price - optimum <= optimum * 0.45:
                    rivals.append((price, plan))
        if not rivals:
            continue
        price, bad = min(rivals, key=lambda pair: pair[0])
        text = narrative(owner, terms, version, rng)
        return Job(
            f"Q{i+1}{version+1}",
            owner,
            version,
            text,
            size,
            cutoff,
            terms["quotes"],
            good,
            bad,
            optimum,
            price,
        )
    raise ArithmeticError("could not construct supplier problem")


def generate():
    return [build(owner, v, i) for i, owner in enumerate(PRODUCTS) for v in range(4)]
