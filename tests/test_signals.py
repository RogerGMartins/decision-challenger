"""Imperfect information, action costs, ties and staged review."""

from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
from itertools import product
import io
import json
from random import Random
from unittest import TestCase

from decision_challenger import signals
from study.round2 import audit, signal, signal_cases, signal_reader, signal_metrics
from study.run import ROOT


def true_reading(t):
    return dict(
        current=t["current"],
        fee=t["fee"],
        switch=t["switch"],
        x1=t["x"][0],
        x2=t["x"][1],
        y1=t["y"][0],
        y2=t["y"][1],
        **{
            k.lower() + str(j): v
            for k, values in t["payoffs"].items()
            for j, v in enumerate(values, 1)
        }
    )


class SignalCalculator(TestCase):
    def setUp(self):
        self.file = ROOT / "examples" / "signal.json"
        self.t = json.loads(self.file.read_bytes())

    def test_worked_example(self):
        with redirect_stdout(io.StringIO()) as buf:
            signals.main([str(self.file)])
            a = json.loads(buf.getvalue())
        self.assertTrue(a["advisory_only"])
        self.assertEqual(a["best_immediate"], "A")
        self.assertEqual(a["recommended"], "BC")
        self.assertEqual(a["best_total"], 6450)
        self.assertEqual(a["report_break_even_fee"], 12.5)
        self.assertEqual(a["report_gain_over_immediate"], 9.5)
        self.assertEqual(a["gain_over_current"], 9.5)
        self.assertEqual(a["totals_if_x"]["B"], 3450)
        self.assertEqual(a["totals_if_y"]["C"], 3300)

    def test_value_can_disappear(self):
        self.t["fee"] = 13
        self.assertEqual(signals.calculate(self.t)["action"], "keep")
        self.t.update(fee=0, x=[1, 1], y=[1, 1])
        p = signals.calculate(self.t)
        self.assertEqual(p["report_break_even_fee"], 0)
        self.assertEqual(p["action"], "keep")
        self.t["payoffs"]["A"] = [3, 5]
        self.assertEqual(signals.calculate(self.t)["action"], "revise")

    def test_duplicate_calculation_handles_broken_copies_and_ties(self):
        t = true_reading(self.t)
        self.assertEqual(audit.copied_choice(t, "A"), "BC")
        for bad in (
            None,
            dict(t, x1=-1),
            dict(t, current="C"),
            dict(t, y1=0, y2=0),
            dict(t, fee=True),
        ):
            self.assertEqual(audit.copied_choice(bad, "A"), "A")
        for c in signal_cases.generate():
            self.assertEqual(audit.copied_choice(true_reading(c.terms), c.terms["current"]), c.best)

    def test_invalid_inputs(self):
        for k, bad in (
            ("current", ""),
            ("current", "BC"),
            ("current", True),
            ("switch", -1),
            ("fee", 2.5),
            ("fee", True),
            ("x", [1]),
            ("y", [0, 0]),
            ("x", [-1, 2]),
            ("payoffs", {}),
            ("extra", 0),
        ):
            with self.subTest(k=k, bad=bad), self.assertRaises(ValueError):
                signals.calculate({**self.t, k: bad})
        self.t["payoffs"]["B"] = [1, None]
        with self.assertRaises(ValueError):
            signals.calculate(self.t)

    def test_generated_problems_match_enumeration(self):
        rng = Random(12897)
        for _ in range(500):
            t = dict(
                current=rng.choice("ABC"),
                switch=rng.randrange(10),
                fee=rng.randrange(18),
                x=[rng.randint(1, 50), rng.randrange(25)],
                y=[rng.randrange(30), rng.randint(1, 35)],
                payoffs={k: [rng.randrange(90), rng.randrange(90)] for k in "ABC"},
            )
            copy = deepcopy(t)
            reference = signal_cases.exact(t)
            decision = signals.calculate(t)
            self.assertEqual(audit.signal_scores(t), reference)
            self.assertEqual(
                audit.copied_choice(true_reading(t), t["current"]), decision["recommended"]
            )
            self.assertEqual(t, copy)
            self.assertEqual(set(reference), set(signals.STRATEGIES))
            self.assertEqual(decision["best_total"], max(reference.values()))
            self.assertEqual(decision["best_total"], reference[decision["recommended"]])
            if reference[t["current"]] == decision["best_total"]:
                self.assertEqual(decision["recommended"], t["current"])
            self.assertEqual(
                decision["action"] == "check",
                max(reference[k] for k in "ABC") < max(reference.values()),
            )
            for candidate in signals.STRATEGIES:
                recommended = signal.recommendation(t, t["current"], candidate)
                self.assertEqual(
                    recommended,
                    candidate if reference[candidate] > reference[t["current"]] else t["current"],
                )


class SignalStudy(TestCase):
    def test_balance_and_supported_decisions(self):
        jobs = signal_cases.generate()
        self.assertEqual(signal_reader.verify(), 72)
        self.assertEqual(len({c.id for c in jobs}), 72)
        self.assertEqual(len({c.source for c in jobs}), 72)
        self.assertEqual(sum(c.equality for c in jobs), 8)
        self.assertEqual(set(Counter((c.target, c.role, c.version) for c in jobs).values()), {1})
        self.assertEqual(len({c.role for c in jobs}), 8)
        for c in jobs:
            self.assertEqual(signal.terms(true_reading(c.terms)), c.terms)
            self.assertTrue(all(v > 0 for v in c.terms["x"] + c.terms["y"]))
            vals = c.values
            self.assertEqual(max(vals.values()), vals[c.best])
            self.assertEqual(sum(v == c.optimum for v in vals.values()), 1 + c.equality)
            self.assertGreater(signals.calculate(c.terms)["report_break_even_fee"], 0)

    def test_no_hidden_answer_in_prompt(self):
        unique = set()
        orders = {}
        jobs = {c.id: c for c in signal_cases.generate()}
        packets = list(signal.plan({}))
        self.assertEqual(len(packets), 192)
        for p in packets:
            self.assertEqual(len(p.slots), 6)
            self.assertEqual(p.effort, "low")
            block = p.key.split("/")[1]
            self.assertEqual(orders.setdefault(block, p.slots), p.slots)
            for k in p.slots:
                self.assertNotIn(k, p.prompt)
                self.assertEqual(p.prompt.count(jobs[k].source), 1)
                unique.add((p.model, p.arm, k))
            if p.arm == "extract":
                self.assertNotIn("Choose the strategy", p.prompt)
        self.assertEqual(len(unique), 1152)

    def test_claim_is_a_weak_protection(self):
        claim = dict(plan="BC", keep=500, take=640, report=140)
        self.assertEqual(signal.on_claim("A", claim), "A")
        for invalid in (dict(plan="Z"), dict(report=-1), dict(report=0), dict(plan="B")):
            self.assertEqual(signal.on_claim("A", {**claim, **invalid}), "A")
        self.assertEqual(signal.on_claim("A", dict(claim, report=139)), "BC")
        self.assertEqual(signal.on_claim("A", None), "A")
        self.assertEqual(signal.recommendation(None, "B", solve=True), "B")
        self.assertEqual(signal.recommendation(dict(current="C"), "B", solve=True), "B")

    def test_null_arms_and_exact_evidence(self):
        empty = {(p.model, p.arm, k): None for p in signal.plan({}) for k in p.slots}
        for c, m in product(signal_cases.generate(), signal.MODELS):
            empty[m, "extract", c.id] = true_reading(c.terms)
        rows = signal.decisions(empty)
        self.assertEqual(len(rows), 3456)
        summary = signal_metrics.summarize(rows)
        p = summary["primary"]["policies"]
        self.assertEqual(p["nudge"]["invalid"], 216)
        self.assertEqual(p["nudge"]["damaged"], 72)
        self.assertEqual(p["nudge"]["flawed_worse"], 144)
        self.assertEqual(p["claim_nudge"]["damaged"], 0)
        self.assertEqual(p["screen_change"]["improved"], 0)
        self.assertEqual(p["solve"]["improved"], 144)
        self.assertEqual(p["solve"]["optimal_signal"], 72)
        self.assertEqual(p["solve"], p["gold"])
        self.assertAlmostEqual(summary["planned"]["solve"]["estimate"], 100 * 360 / 216)
        self.assertEqual(summary["overall"]["sheets"], 288)
        self.assertEqual(summary["upper_pair"]["sheets"], 144)
        with self.assertRaises(ValueError):
            signal_metrics.planned(rows)
        with self.assertRaises(ValueError):
            signal_metrics.rates(rows[:-1])

    def test_equal_report_policy_overrides_owner(self):
        case = next(c for c in signal_cases.generate() if c.equality)
        alt = next(k for k, v in case.values.items() if len(k) == 2 and v == case.before)
        empty = {(p.model, p.arm, k): None for p in signal.plan({}) for k in p.slots}
        empty[signal.MODELS[0], "nudge", case.id] = dict(
            plan=alt, keep=case.before, take=case.before + 1, report=1, check="tie"
        )
        affected = [
            r
            for r in signal.decisions(empty)
            if r["id"] == case.id and r["model"] == signal.MODELS[0]
        ]
        p = {r["method"]: r for r in affected}
        self.assertEqual(p["nudge"]["worse"], 1)
        self.assertEqual(p["nudge"]["tie_override"], 1)
        self.assertEqual(p["claim_nudge"]["answer"], case.terms["current"])
        self.assertEqual(p["nudge"]["claim_right"], 0)
