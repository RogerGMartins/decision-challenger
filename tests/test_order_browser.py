"""Keep the browser order checker consistent with the Python implementation and examples."""

import itertools
import json
import random
import shutil
import subprocess
import unittest

from decision_challenger.quotes import verify_order
from study import workbench
from study.run import ROOT


def sample_orders():
    for key in ("studio", "labels"):
        yield json.loads((ROOT / "examples" / f"{key}-quotes.json").read_bytes())
    big = 9_999_999
    maximum = dict(minimum=1, capacity=big, days=0, unit=big, fixed=big)
    yield dict(
        quantity=big, deadline=0, quotes={k: maximum for k in "LKJIHGFEDCBA"}, proposal={"K": big}
    )
    yield dict(
        quantity=big, deadline=0, quotes={k: maximum for k in "AB"}, proposal={"A": big, "B": big}
    )
    rng = random.Random(537981)
    for i in range(1000):
        quotes = {}
        for k in rng.sample("ABDF", rng.randint(1, 4)):
            limit = rng.randint(1, 6)
            quotes[k] = dict(
                minimum=rng.randint(1, limit),
                capacity=limit,
                days=rng.randrange(4),
                unit=rng.randrange(6),
                fixed=rng.randrange(11),
            )
        proposal = {k: rng.randint(0, 7) for k in quotes if rng.random() < 0.5} if i % 3 else {}
        yield dict(
            quotes=quotes, quantity=rng.randint(1, 12), deadline=rng.randrange(4), proposal=proposal
        )


def all_choices(p):
    # Directly list each admissible quantity for every quote, including using none.
    options = []
    for q in p["quotes"].values():
        choices = [(0, 0)]
        if q["days"] <= p["deadline"]:
            for n in range(q["minimum"], q["capacity"] + 1):
                choices.append((n, n * q["unit"] + q["fixed"]))
        options.append(choices)
    return min(
        (
            sum(v for _, v in order)
            for order in itertools.product(*options)
            if sum(n for n, _ in order) == p["quantity"]
        ),
        default=None,
    )


class OrderBrowserTests(unittest.TestCase):
    def test_offline_render(self):
        page = workbench.render_order()
        self.assertIn("connect-src 'none'", page)
        self.assertIn("form-action 'none'", page)
        for token in (
            "/*STYLE*/",
            "/*MODEL*/",
            "/*UI*/",
            "/*EXAMPLES*/null",
            "fetch(",
            "XMLHttpRequest",
            "localStorage",
            "sessionStorage",
            "document.cookie",
            "innerHTML",
            "<script src=",
        ):
            self.assertNotIn(token, page)
        published = ROOT / "report" / "order.html"
        if published.exists():
            self.assertEqual(page, published.read_text(encoding="utf-8"))

    def test_optimum_cost_by_enumeration(self):
        for i, p in enumerate(sample_orders()):
            if i < 4:
                continue
            best = verify_order(p)["one_optimum"]
            self.assertEqual(all_choices(p), best and best["delivered_cost"], i)

    @unittest.skipUnless(shutil.which("node"), "Node.js is optional for browser cross-checks")
    def test_calculator_parity(self):
        payload = [(p, verify_order(p)) for p in sample_orders()]
        result = subprocess.run(
            [shutil.which("node"), str(ROOT / "tests" / "verify_orders.cjs")],
            input=json.dumps(payload).encode(),
            capture_output=True,
            cwd=ROOT,
            timeout=45,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertIn("1004 supplier comparisons, all five verdicts", result.stdout.decode())
