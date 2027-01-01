"""Operational packing rules, uncertainty controls and independent scoring."""

from collections import Counter, defaultdict
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from itertools import product
import io
import json
from pathlib import Path
from random import Random
import tempfile
import unittest

from decision_challenger import cartons, robust, portfolio
from study.round2 import pack_reader, packing, revision, revision_stats, uncertainty
from study.round2.batches import ROSTER

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def read(name):
    return json.loads((EXAMPLES / (name + ".json")).read_bytes())


def answer_sheet(t):
    return dict(
        quantity=t["quantity"],
        deadline=t["deadline"],
        change=t["change"],
        **{k + "_" + field: v for k, offer in t["offers"].items() for field, v in offer.items()}
    )


class PackChecker(unittest.TestCase):
    def test_examples_and_cli(self):
        for module, name, key, value in [
            (cartons, "cartons", "status", "keep"),
            (portfolio, "portfolio", "gain", 4),
            (robust, "robust", "minimum_saving", 7),
        ]:
            with self.subTest(name=name), redirect_stdout(io.StringIO()) as stdout:
                module.main([str(EXAMPLES / (name + ".json"))])
                result = json.loads(stdout.getvalue())
                self.assertTrue(result["advisory_only"])
                self.assertEqual(value, result[key])

    def test_switching_is_once_and_ties_preserve(self):
        data = read("cartons")
        t, order = data["terms"], data["current"]
        out = cartons.review(t, order)
        self.assertEqual(
            (out["status"], out["candidate_total"], out["net_saving_if_switched"]), ("keep", 64, 0)
        )
        self.assertEqual(out["recommended"], {"A": 4})
        t["change"] -= 1
        out = cartons.review(t, order)
        self.assertEqual(out["recommended"], {"B": 3})
        self.assertEqual(out["net_saving_if_switched"], 1)
        self.assertEqual(cartons.compare(t, order, {"A": 4, "B": 0})["change_fee_if_switched"], 0)
        self.assertEqual(cartons.compare(t, order, {"C": 2})["status"], "keep")
        self.assertEqual(cartons.compare(t, {"C": 2}, order)["status"], "clarify")

    def test_invalid_inputs_do_not_get_prices(self):
        t = read("cartons")["terms"]
        for order in ({"A": 1}, {"A": 5}, {"C": 2}, {}, {"A": 4, "B": 2}):
            r = cartons.audit(t, order)
            self.assertIsNone(r["invoice"])
            self.assertFalse(r["feasible"])
        for order in ({"a": 1}, {"A": -1}, {"X": 0}, {"A": True}, {"B": 3.0}, None, []):
            with self.assertRaises(ValueError):
                cartons.audit(t, order)
        for prop, bad in [
            ("quantity", 0),
            ("quantity", 1001),
            ("change", -9),
            ("deadline", False),
            ("offers", {}),
            ("new", 0),
        ]:
            with self.assertRaises(ValueError):
                cartons.validate({**t, prop: bad})
        for k, bad in [
            ("day", -1),
            ("low", 0),
            ("low", 5),
            ("max", 0),
            ("pack", 0),
            ("price", True),
            ("freight", 1.2),
        ]:
            bad_terms = deepcopy(t)
            bad_terms["offers"]["A"][k] = bad
            with self.assertRaises(ValueError):
                cartons.validate(bad_terms)

    def test_duplicate_json_input(self):
        for mod in (cartons, robust, portfolio):
            with tempfile.TemporaryDirectory() as folder:
                f = Path(folder) / "duplicate.json"
                f.write_text('{"terms":{},"terms":{}}', encoding="utf-8")
                with redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
                    mod.main([str(f)])
                self.assertIn("duplicate", err.getvalue().lower())

    def test_no_exact_quantity_and_zero_freight(self):
        t = read("cartons")["terms"]
        t["quantity"] = 1
        self.assertIsNone(cartons.minimum(t))
        self.assertEqual(cartons.review(t, {"B": 2})["status"], "no_feasible_order")
        t.update(quantity=24, change=0)
        t["offers"]["B"].update(freight=0, price=0)
        result = cartons.review(t, {"A": 4})
        self.assertEqual((result["status"], result["candidate_total"]), ("revise", 0))

    def test_dynamic_program_against_independent_random_grid(self):
        r = Random(17884)
        for i in range(100):
            codes = "ABCDE"[: r.randint(1, 5)]
            t = dict(quantity=r.randint(1, 31), deadline=3, change=r.randint(0, 10), offers={})
            for k in codes:
                t["offers"][k] = dict(
                    pack=r.randint(1, 6),
                    low=r.randint(1, 2),
                    max=r.randint(2, 5),
                    day=r.randint(1, 4),
                    price=r.randint(0, 15),
                    freight=r.randint(0, 12),
                )
            choices = product(*(range(t["offers"][k]["max"] + 1) for k in codes))
            by_value = defaultdict(list)
            for choice in choices:
                order = {k: x for k, x in zip(codes, choice) if x}
                bill = packing.invoice(t, order)
                if bill is not None:
                    by_value[bill].append(order)
            result = cartons.minimum(t)
            if not by_value:
                self.assertIsNone(result)
                continue
            low = min(by_value)
            self.assertIn(result, by_value[low])
            for current_cost, orders in by_value.items():
                before = orders[0]
                rec = cartons.review(t, before)
                self.assertEqual(rec["status"] == "revise", low + t["change"] < current_cost)
                if rec["status"] == "keep":
                    self.assertEqual(rec["recommended"], before)


class TwoReadings(unittest.TestCase):
    def test_reversal_and_cost_ranges(self):
        d = read("robust")
        a, b = d["sheets"]
        outcome = robust.review(**d)
        self.assertEqual(outcome["status"], "revise")
        self.assertEqual(outcome["recommended"], {"C": 2})
        self.assertEqual(outcome["minimum_saving"], 7)
        self.assertEqual(outcome["candidates"][0]["net_savings"], [8, -7])
        backwards = robust.review([b, a], d["current"])
        self.assertEqual(backwards["recommended"], outcome["recommended"])
        self.assertEqual(backwards["minimum_saving"], outcome["minimum_saving"])
        self.assertEqual(robust.review([a, a], d["current"])["recommended"], {"B": 3})

    def test_ties_and_missing_authority(self):
        d = read("robust")
        a, b = d["sheets"]
        b["change"] = 12
        self.assertEqual(robust.review(**d)["status"], "keep")
        b["offers"]["A"]["day"] = 9
        self.assertEqual(robust.review(**d)["status"], "clarify")
        del b["offers"]["A"]
        with self.assertRaises(ValueError):
            robust.review(**d)
        for pair in ([], [a], [a, a, a], None):
            with self.assertRaises(ValueError):
                robust.review(pair, d["current"])

    def test_unlisted_compromise_can_improve_the_search(self):
        d = read("robust")
        a, b = d["sheets"]
        a["offers"]["C"]["price"] = 37
        for sheet in [a, b]:
            sheet["offers"]["D"] = dict(day=3, pack=24, low=1, max=1, price=55, freight=0)
        self.assertEqual(robust.review(**d)["status"], "keep")
        extra = robust.review(**d, alternatives=[{"D": 1}, {"D": 1}, {"C": 1}])
        self.assertEqual(extra["recommended"], {"D": 1})
        self.assertEqual(extra["minimum_saving"], 4)
        self.assertEqual(len(extra["candidates"]), 4)
        self.assertFalse(
            any(r["acceptable"] and None in r["net_savings"] for r in extra["candidates"])
        )

    def test_perturbations_are_complete_and_absent_from_collection(self):
        case = packing.generate()[0]
        clean = deepcopy(case.terms)
        variants = list(uncertainty.changes(case.terms))
        self.assertEqual(len(variants), 26)
        self.assertEqual(len(set((key, field, sign) for key, field, sign, *_ in variants)), 26)
        for key, field, sign, large, small in variants:
            loc = lambda t: t["offers"][key][field] if key else t[field]
            self.assertGreater((loc(small) - loc(clean)) * sign, 0)
            self.assertGreaterEqual(abs(loc(large) - loc(clean)), abs(loc(small) - loc(clean)))
            for current in (case.flawed, case.sound):
                test = uncertainty.choices(large, clean, current)
                self.assertEqual(test["agree"], current)
                for rule in ("match", "robust"):
                    self.assertFalse(revision.score(clean, current, test[rule])[2])
        self.assertEqual(clean, case.terms)


class PackDesign(unittest.TestCase):
    def test_sources_and_strata(self):
        self.assertEqual(pack_reader.verify(), 64)
        jobs = packing.generate()
        self.assertEqual(Counter(c.guard for c in jobs), {"lowest": 32, "tie": 16, "net": 16})
        self.assertEqual(set(Counter(c.role for c in jobs).values()), {8})
        self.assertEqual(set(Counter(c.version for c in jobs).values()), {16})
        self.assertEqual(len({c.source for c in jobs}), 64)
        for c in jobs:
            self.assertEqual(
                sum(o["day"] > c.terms["deadline"] for o in c.terms["offers"].values()), 1
            )
            self.assertEqual(len(set(o["pack"] for o in c.terms["offers"].values())), 6)
            self.assertEqual(revision.terms(answer_sheet(c.terms)), c.terms)
            self.assertEqual(revision.score(c.terms, c.flawed, c.optimal)[1:], (True, False, False))
            self.assertEqual(
                revision.score(c.terms, c.sound, c.optimal)[1:],
                (False, c.guard != "lowest", c.guard == "tie"),
            )
            self.assertEqual(revision.score(c.terms, c.sound, None), (None, False, True, False))

    def test_packets_and_holdout(self):
        packets = list(revision.plan({}))
        self.assertEqual(len(packets), 448)
        self.assertEqual(len(set(p.key for p in packets)), 448)
        keys = set()
        for p in packets:
            self.assertEqual(len(p.slots), 4)
            self.assertEqual(p.effort, "low")
            if p.arm == "extract":
                self.assertNotIn("Booked packs:", p.prompt)
                self.assertEqual(len(p.spec["properties"]["answers"]["items"]["properties"]), 40)
            else:
                self.assertEqual(sum(s.endswith("/sound") for s in p.slots), 2)
                self.assertEqual(p.prompt.count("Booked packs:"), 4)
            for s in p.slots:
                keys.add((p.model, p.arm, s))
        self.assertEqual(len(keys), 1792)

    def test_null_calls_count_as_harm_and_screening_falls_back(self):
        empty = {(p.model, p.arm, k): None for p in revision.plan({}) for k in p.slots}
        rows = revision.decisions(empty)
        self.assertEqual(len(rows), 5120)
        table = revision_stats.summarize(rows)
        p = table["primary"]["policies"]
        self.assertEqual(p["nudge"]["invalid"], 384)
        self.assertEqual(p["nudge"]["damaged"], 192)
        self.assertEqual(p["change"]["flawed_worse"], 192)
        self.assertEqual(p["screen_compact"]["damaged"], 0)
        self.assertEqual(p["screen_compact"]["improved"], 0)
        self.assertEqual(p["gold"]["solved"], 192)
        self.assertEqual(p["gold"]["correct"], 384)
        self.assertEqual(table["planned"]["solve"]["interval"], [100, 100])
        self.assertEqual(table["overall"]["policies"]["nudge"]["per_start"], 256)
        self.assertEqual(set(table["models"]), set(revision.MODELS))
        with self.assertRaises(ValueError):
            revision_stats.planned(rows)
        with self.assertRaises(ValueError):
            revision_stats.planned([r for r in rows if r["block"] > 0 and r["model"] in ROSTER])

    def test_exact_pair_intervention(self):
        perfect = {
            (m, "extract", c.id): answer_sheet(c.terms)
            for m in revision.MODELS
            for c in packing.generate()
        }
        rows = uncertainty.observed(perfect)
        self.assertEqual(len(rows), 2048)
        self.assertEqual(sum(r["better"] for r in rows), 1024)
        self.assertEqual(sum(r["worse"] for r in rows), 0)
        self.assertEqual(set(r["reading"] for r in rows), {"agree"})


if __name__ == "__main__":
    unittest.main()
