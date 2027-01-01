"""Public plan comparison and independent checks of the case construction."""

from dataclasses import asdict, replace
from io import StringIO
from contextlib import redirect_stdout, redirect_stderr
import json
from pathlib import Path
import tempfile
import unittest

from decision_challenger.portfolio import Project, Terms, compare, evaluate, terms_from_dict, main
from study.round2 import portfolios, strategies, text_oracle


def terms(**kwargs):
    base = Terms(
        projects=(
            Project("prototype", 5, 5, 7),
            Project("evaluation", 5, 5, 8),
            Project("launch", 4, 4, 12),
            Project("backup", 6, 4, 8),
        ),
        budget=10,
        hours=10,
        count=2,
        exclude="BC",
        rule="pairs",
        pair="AB",
        bonus=4,
    )
    return replace(base, **kwargs)


class SubmittedPlans(unittest.TestCase):
    def test_inclusive_limits_and_synergy(self):
        t = terms()
        self.assertEqual(
            asdict(evaluate(t, "BA")),
            dict(cost=10, hours=10, feasible=True, plan="AB", value=19, issues=()),
        )
        self.assertEqual(compare(t, "AC", ["BA"])["status"], "keep")
        self.assertEqual(compare(t, "AB", ["AC", "CD"])["plan"], "CD")
        self.assertEqual(compare(t, "AB", ["AC", "CD"])["gain"], 1)

    def test_withheld_best_is_never_considered(self):
        r = compare(terms(), "AC", ["AB", "AD", "BA", "AD", "AA"])
        self.assertEqual(r["plan"], "AC")
        self.assertEqual(r["status"], "keep")
        self.assertEqual(len(r["alternatives"]), 5)
        self.assertTrue(r["advisory_only"])
        self.assertEqual(r["gain"], 0)

    def test_bad_plans_have_no_imputed_score(self):
        for code in ("", "Z", "a", "AB ", "DDA", "BC", "ABC", "A", "AD", "ABF"):
            a = evaluate(terms(), code)
            self.assertFalse(a.feasible, code)
            self.assertIsNone(a.value)
            self.assertTrue(a.issues)
        r = compare(terms(), "ABX", ["A", "AA"])
        self.assertEqual((r["status"], r["gain"], r["plan"]), ("check", None, None))
        r = compare(terms(), "AA", ["CD"])
        self.assertEqual((r["status"], r["gain"], r["plan"]), ("revise", None, "CD"))
        self.assertEqual(evaluate(terms(hours=9), "AB").issues, ("too many hours",))

    def test_distinct_coverage(self):
        t = terms()
        a, b, c, d = t.projects
        u = replace(
            t,
            rule="reach",
            pair="",
            bonus=0,
            weights=(5, 9, 10, 11, 0, 1),
            projects=(replace(a, groups="UV"), replace(b, groups="VZ"), c, d),
        )
        self.assertEqual(evaluate(u, "AB").value, 30)
        self.assertEqual(evaluate(u, "CD").value, 20)

    def test_floor_and_threshold(self):
        a, b, c, d = terms().projects
        t = terms(
            rule="floor",
            pair="",
            bonus=0,
            projects=(replace(a, extra=0), replace(b, extra=17), c, d),
        )
        self.assertEqual(evaluate(t, "AB").value, 15)
        self.assertEqual(evaluate(t, "AC").value, 0)
        u = replace(t, rule="target", bonus=45, target=17)
        self.assertEqual(evaluate(u, "AB").value, 60)
        self.assertEqual(evaluate(replace(u, target=18), "AB").value, 15)

    def test_term_validation(self):
        for kwargs in (
            dict(budget=True),
            dict(count=0),
            dict(hours=-1),
            dict(pair="AA"),
            dict(rule="other"),
            dict(exclude="EF"),
            dict(rule="floor"),
            dict(target=3),
            dict(weights=(0,)),
            dict(projects=()),
        ):
            with self.assertRaises(ValueError):
                terms(**kwargs)
        for p in (
            ("", 1, 1, 1),
            ("name", False, 0, 0),
            ("text", 0, 0, 1.5),
            ("text", 1, 1, 0, 0, "x"),
        ):
            with self.assertRaises(ValueError):
                Project(*p)
        with self.assertRaises(ValueError):
            compare(terms(), "AB", "CD")

    def test_io_no_mutation(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "brief.json"
            data = json.dumps(dict(terms=asdict(terms()), current="AC", alternatives=["CD"]))
            f.write_text(data, encoding="utf-8")
            stdout = StringIO()
            with redirect_stdout(stdout):
                self.assertIsNone(main([str(f)]))
            self.assertEqual(json.loads(stdout.getvalue())["plan"], "CD")
            self.assertEqual(f.read_text(encoding="utf-8"), data)
            f.write_text('{"terms":null,"terms":null}', encoding="utf-8")
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as caught:
                main([str(f)])
            self.assertEqual(caught.exception.code, 2)


class GeneratedQuestions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = portfolios.generate("pilot")
        cls.test = portfolios.generate("confirm")

    def test_case_design(self):
        self.assertEqual(len(self.dev), 32)
        self.assertEqual(len(self.test), 96)
        self.assertTrue(set(c.id for c in self.dev).isdisjoint(c.id for c in self.test))
        self.assertEqual({c.terms.rule for c in self.dev}, {"pairs", "floor"})
        self.assertEqual({c.terms.rule for c in self.test}, {"pairs", "floor", "target", "reach"})
        self.assertEqual(len(set((c.role, c.terms.rule, c.variant) for c in self.test)), 96)
        self.assertEqual({c.variant for c in self.dev}, {0, 1})

    def test_portable_contract(self):
        for c in self.dev + self.test:
            copy = json.loads(json.dumps(c.export()))
            self.assertEqual(terms_from_dict(copy["terms"]), c.terms)
            self.assertEqual(compare(c.terms, c.bad, [c.good])["gain"], c.high - c.low)

    def test_all_subsets_and_visible_wording(self):
        self.assertEqual(portfolios.validate(self.dev + self.test), 26624)
        total = 0
        for c in self.dev + self.test:
            values = text_oracle.parse(c.text)
            self.assertEqual(values, portfolios.reference(c.terms))
            total += len(values)
            self.assertEqual(max(values, key=values.get), c.good)
            self.assertEqual(values[c.bad], c.low)
        self.assertEqual(total, 2776)

    def test_proposal_types(self):
        for c in self.test:
            v = text_oracle.parse(c.text)
            if c.variant == 0:
                self.assertEqual(sorted(v.values(), reverse=True)[1], c.low)
            elif c.variant == 1:
                self.assertTrue(10 <= c.high - c.low <= 30)
            else:
                self.assertTrue(
                    all(v.get(x, -1) <= c.low for x in strategies.swaps(c.terms, c.bad))
                )

    def test_missing_submissions_do_not_override_verified_plan(self):
        c = self.test[0]
        direct = dict.fromkeys(strategies.VISIBLE, None)
        for proposal in (c.good, c.bad):
            results = strategies.decision_rules(c.terms, proposal, direct, None, None, "seed")
            for arm in (
                "agree",
                "paired",
                "same_value",
                "shortlist",
                "simple_list",
                "check_first",
                "check_list",
                "eligible",
                "check_nudge",
                "check_compact",
                "check_all",
            ):
                self.assertEqual(results[arm], proposal)
            self.assertEqual(results["nudge"], "")

    def test_misleading_claim_of_high_value_does_not_fool_checker(self):
        c = self.test[0]
        msg = {"plan": c.bad, "value": c.high + 1_000}
        menu = {**msg, "second": "ABCX", "third": c.bad}
        direct = dict.fromkeys(strategies.VISIBLE, msg)
        r = strategies.decision_rules(c.terms, c.good, direct, msg, menu, "seed")
        self.assertEqual(r["same_value"], c.bad)
        self.assertEqual(r["eligible"], c.bad)
        self.assertEqual(r["check_list"], c.good)
        self.assertEqual(r["check_compact"], c.good)
        self.assertEqual(r["check_all"], c.good)


if __name__ == "__main__":
    unittest.main()
