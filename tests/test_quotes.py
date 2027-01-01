"""Independent exhaustive validation of the opt-in delivered-cost calculator."""

from __future__ import annotations

import contextlib
import io
from itertools import product
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase

from decision_challenger.quotes import main, verify_order

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def example(name):
    return json.loads((EXAMPLES / f"{name}-quotes.json").read_bytes())


def brute_force(problem):
    """Visit all quantities directly, with no production validator or optimizer."""
    quotes = list(problem["quotes"].values())
    ranges = [range(q["capacity"] + 1) for q in quotes]
    minimum = None
    for counts in product(*ranges):
        if sum(counts) != problem["quantity"]:
            continue
        price = 0
        for n, q in zip(counts, quotes):
            if n:
                if n < q["minimum"] or q["days"] > problem["deadline"]:
                    break
                price += q["fixed"] + n * q["unit"]
        else:
            if minimum is None or price < minimum:
                minimum = price
    return minimum


class QuoteTests(TestCase):
    def test_latest_eligible_date_and_invalid_proposal(self):
        p = example("labels")
        result = verify_order(p)
        self.assertEqual(result["verdict"], "infeasible_proposal")
        self.assertIn("B is late by 2 days", result["proposed"]["violations"])
        self.assertIsNone(result["excess_cost_if_feasible"])
        self.assertEqual(result["one_optimum"]["allocation"], {"C": 1})
        self.assertEqual(result["one_optimum"]["delivered_cost"], 440)
        self.assertEqual(verify_order(dict(p, deadline=7))["verdict"], "no_feasible_order")

    def test_minimum_batch_size_and_overproduction(self):
        p = example("studio")
        result = verify_order(p)
        self.assertEqual(result["verdict"], "cheaper_order")
        self.assertEqual(result["excess_cost_if_feasible"], 120)
        self.assertEqual(result["one_optimum"]["allocation"], {"B": 140, "C": 60})
        self.assertEqual(result["one_optimum"]["delivered_cost"], 260)
        over = verify_order(dict(p, proposal={"B": 140, "C": 100}))
        self.assertFalse(over["proposed"]["feasible"])
        self.assertIn("quantity 240", over["proposed"]["violations"][0])
        p["quotes"]["C"]["minimum"] = 80
        self.assertEqual(verify_order(p)["one_optimum"]["allocation"], {"B": 120, "C": 80})

    def test_ties_and_unavailable_quantity(self):
        p = example("labels")
        p["quotes"]["A"]["unit"] = 420
        p["proposal"] = {"C": 1}
        self.assertEqual(verify_order(p)["verdict"], "optimal_proposal")
        p["proposal"] = {"A": 1, "C": 0}
        self.assertEqual(verify_order(p)["excess_cost_if_feasible"], 0)
        self.assertIsNone(verify_order(dict(p, quantity=4))["one_optimum"])

    def test_no_prior_plan_underordering_and_fixed_charge(self):
        p = example("studio")
        solution = verify_order(dict(p, proposal={}))
        self.assertEqual(solution["verdict"], "solution_found")
        self.assertIsNone(solution["proposed"])
        under = verify_order(dict(p, proposal={"B": 140, "C": 55}))
        self.assertEqual(under["verdict"], "infeasible_proposal")
        self.assertEqual(len(under["proposed"]["violations"]), 1)
        p["quotes"]["B"]["fixed"] = 125
        self.assertEqual(verify_order(p)["one_optimum"]["allocation"], {"A": 200})

    def test_exhaustive_oracle_for_1000_small_instances(self):
        rng = Random(461055)
        seen = set()
        for trial in range(1000):
            bids = {}
            for key in "ABCD"[: rng.randrange(1, 5)]:
                cap = rng.randrange(1, 7)
                bids[key] = dict(
                    capacity=cap,
                    minimum=rng.randrange(1, cap + 1),
                    fixed=rng.randrange(21),
                    unit=rng.randrange(10),
                    days=rng.randrange(5),
                )
            p = dict(
                quantity=rng.randrange(1, 13), deadline=rng.randrange(5), quotes=bids, proposal={}
            )
            best = verify_order(p)["one_optimum"]
            expected = brute_force(p)
            self.assertEqual(None if best is None else best["delivered_cost"], expected, trial)
            seen.add(best is None)
            if best is not None:
                self.assertTrue(best["feasible"])
                solution = best["allocation"]
                self.assertEqual(sum(solution.values()), p["quantity"])
                for k, n in solution.items():
                    self.assertTrue(bids[k]["minimum"] <= n <= bids[k]["capacity"])
                    self.assertLessEqual(bids[k]["days"], p["deadline"])
                self.assertEqual(
                    expected,
                    sum(n * bids[k]["unit"] + bids[k]["fixed"] for k, n in solution.items()),
                )
        self.assertEqual(seen, {True, False})

    def test_refuse_malformed_records(self):
        p = example("studio")
        for adjustment in [
            dict(quantity=True),
            dict(proposal={"B": -1}),
            dict(proposal={"X": 0}),
            dict(deadline=2.5),
            dict(quotes={}),
            dict(quotes={k: p["quotes"]["B"] for k in "ABCDEFGHIJKLM"}),
            dict(unpriced_conditions=True),
        ]:
            with self.assertRaises(ValueError):
                verify_order(dict(p, **adjustment))
        for change in [
            dict(minimum=0),
            dict(capacity=0),
            dict(minimum=141),
            dict(unit=0.9),
            dict(days=-1),
        ]:
            with self.assertRaises(ValueError):
                verify_order(dict(p, quotes={**p["quotes"], "B": dict(p["quotes"]["B"], **change)}))

    def test_cli_and_repeated_keys(self):
        result = io.StringIO()
        with contextlib.redirect_stdout(result):
            self.assertEqual(main([str(EXAMPLES / "labels-quotes.json")]), 0)
        self.assertEqual(json.loads(result.getvalue())["verdict"], "infeasible_proposal")
        with TemporaryDirectory() as folder, contextlib.redirect_stderr(io.StringIO()) as errors:
            file = Path(folder) / "bad.json"
            file.write_text('{"B":1,"B":1}', encoding="utf-8")
            self.assertEqual(main([str(file)]), 2)
            self.assertIn("duplicate", errors.getvalue())
