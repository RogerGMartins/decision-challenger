import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stderr
from dataclasses import replace
from fractions import Fraction
from itertools import product
from pathlib import Path
from unittest.mock import patch

from decision_challenger.__main__ import main
from decision_challenger.consult import assess, consult, open_request, parse_case
from decision_challenger.core import Opinion, cue, prompt, review
from decision_challenger.information import InformationDecision
from decision_challenger.journal import summarize
from decision_challenger.local import Generation, LocalModel
from study.open_cards import CARDS
from study.open_eval import request

ROOT = Path(__file__).resolve().parents[1]


def supplied():
    return json.loads((ROOT / "examples" / "supplier.json").read_text(encoding="utf-8"))


class MockModel:
    def __init__(self, choices):
        self.model = "test"
        self.choices = iter(choices)
        self.inputs = []
        self.verified = False

    def verify(self):
        self.verified = True

    def __call__(self, text):
        self.inputs.append(text)
        return Opinion(next(self.choices), "Only the timing changed.")


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.brief, self.choice, self.source = parse_case(supplied())

    def test_screen_uses_reversibility_and_stakes(self):
        for stakes, reversible in product(("routine", "material", "major"), (False, True)):
            brief = replace(self.brief, stakes=stakes, reversible=reversible)
            model = MockModel("AA")
            result = review(brief, "A", model)
            expected = 1 if stakes == "routine" and reversible else 2
            self.assertEqual(len(model.inputs), expected)
            self.assertEqual(result.as_dict()["model_calls"], expected)
            self.assertEqual(result.status, "screened_out" if expected == 1 else "concurred")

    def test_independent_call_gets_identical_evidence_and_no_opinion(self):
        messages = []
        for source, choice in product(("owner", "agent"), "ABCD"):
            maker, second = MockModel("AC"), MockModel("B")
            outcome = review(self.brief, choice, maker, source, reviewer=second)
            self.assertEqual(outcome.status, "reconciled")
            self.assertEqual(outcome.final.choice, "C")
            self.assertEqual(outcome.as_dict()["model_calls"], 3)
            self.assertEqual(len(second.inputs), 1)
            self.assertIn(cue(choice, source), maker.inputs[0])
            self.assertNotIn(cue(choice, source), second.inputs[0])
            self.assertNotIn("Only the timing changed.", second.inputs[0])
            self.assertIn(self.brief.render(), second.inputs[0])
            self.assertIn("Only the timing changed.", maker.inputs[1])
            messages.append(second.inputs[0])
        self.assertEqual(len(set(messages)), 1)

    def test_agreement_can_be_wrong_without_extra_escalation(self):
        out = review(self.brief, "C", MockModel("BB"))
        self.assertEqual(out.status, "concurred")
        self.assertTrue(out.as_dict()["changed_proposal"])
        self.assertFalse(out.as_dict()["changed_first"])

    def test_masked_prompt_rejects_advice(self):
        for method in ("masked", "blind"):
            with self.assertRaises(ValueError):
                prompt(self.brief, method, "C")
            with self.assertRaises(ValueError):
                prompt(self.brief, method, first=Opinion("D", "Get more facts."))

    def test_invalid_inputs(self):
        for edit in (
            {"proposal": "AB"},
            {"source": "boss"},
            {"proposal": None},
            {"stakes": "unclear"},
            {"reversible": 1},
            {"role": ""},
            {"options": ["a", "A ", "b"]},
            {"options": ["a", "b"]},
            {"options": ["a", "b", ""]},
            {"extra": 0},
            {"objective": "x" * 1601},
        ):
            with self.subTest(edit=list(edit)), self.assertRaises(ValueError):
                parse_case({**supplied(), **edit})
        for choice in ("", "A ", "AB", "E", 1, True):
            with self.assertRaises(ValueError):
                Opinion(choice, "evidence")
        for text in ("", "x\ny", "x" * 501):
            with self.assertRaises(ValueError):
                Opinion("D", text)

    def test_single_and_selective_execution(self):
        for method in ("plain", "visible", "nudge", "masked", "blind"):
            model = MockModel("C")
            result = assess(supplied(), model, method)
            self.assertTrue(model.verified)
            self.assertEqual(result["choice"], "C")
            self.assertEqual(len(model.inputs), 1)
        second = MockModel("D")
        self.assertEqual(
            assess(supplied(), MockModel("AC"), "selective", second)["status"], "reconciled"
        )
        self.assertTrue(second.verified)
        with self.assertRaises(ValueError):
            assess(supplied(), MockModel("A"), "plain", second)

    def test_confident_priming_is_opt_in(self):
        default, exact = MockModel("ABC"), MockModel("ABC")
        assess(supplied(), default, "selective")
        assess(supplied(), exact, "selective", study_cue=True)
        self.assertEqual(default.inputs[1], exact.inputs[1])
        self.assertTrue(all("confident" not in m for m in default.inputs))
        self.assertTrue(all("confident" in exact.inputs[i] for i in (0, 2)))
        self.assertIn("planning agent proposes B", default.inputs[0])
        self.assertEqual(exact.inputs[0], prompt(self.brief, "plain", "B", "agent"))

    def test_open_experiment_matches_public_code(self):
        for card in CARDS:
            self.assertEqual(
                open_request(card.brief, "qwen", fictional=True), request(card, "skill", "qwen")
            )
        self.assertNotIn("fictional exercise", open_request("A", "qwen")["messages"][0]["content"])
        with self.assertRaises(ValueError):
            open_request("   ", "qwen")

    def test_unfinished_open_review_does_not_recommend(self):
        model = MockModel("")
        model.request = lambda *args: {
            "choices": [{"message": {"content": "Proceed"}, "finish_reason": "length"}]
        }
        with self.assertRaises(ValueError):
            consult("Decision.", model)

    def test_local_only_and_format(self):
        for port in (0, -1, 65536, "1234", True):
            with self.assertRaises(ValueError):
                LocalModel("study", port)
        with self.assertRaises(ValueError):
            LocalModel("https://invalid.example/")
        with patch("decision_challenger.local.http.client.HTTPConnection") as http:
            reply = http.return_value.getresponse.return_value
            reply.status = 302
            with self.assertRaises(RuntimeError):
                LocalModel("test").request("/v1/models")
            self.assertEqual(http.call_args.args[0], "127.0.0.1")
            self.assertEqual(http.call_count, 1)
            self.assertTrue(http.return_value.close.called)
        good = Generation("Finding: A valid observation.\nChoice: C", "stop", 55, 20, 10, 1)
        self.assertEqual(good.parse().choice, "C")
        self.assertIsNone(replace(good, finish="length").parse())
        for text in ("Answer: C", "Finding:  \nChoice: A", good.text + " noisy", good.text + "\n"):
            self.assertIsNone(replace(good, text=text).parse())

    def test_cli_preview_no_network(self):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "decision_challenger",
                "assess",
                "examples/supplier.json",
                "--preview",
            ],
            cwd=ROOT,
            check=True,
            stdout=subprocess.PIPE,
        )
        self.assertEqual(set(json.loads(result.stdout)["inputs"]), {"plain", "blind"})
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(["check", "does-not-exist.json"]), 2)


class InformationTests(unittest.TestCase):
    def test_exhaustive_against_all_four_contingent_policies(self):
        for a0, a1, b0, b1 in product((-5, 1, 8), repeat=4):
            for prob, fee in product((0, Fraction(1, 3), Fraction(1, 2), 1), (0, 1, 7)):
                d = InformationDecision([a0, a1], [b0, b1], fee, prob)
                # Compare against an independent enumeration of four contingent rules and two commitments.
                gains = [prob * x + (1 - prob) * y - fee for x in (a0, b0) for y in (a1, b1)]
                keep = max(prob * a0 + (1 - prob) * a1, prob * b0 + (1 - prob) * b1)
                self.assertEqual(d.optimal, max([keep, *gains]))
                self.assertEqual(d.should_check, max(gains) > keep)
                self.assertGreaterEqual(d.ceiling, 0)

    def test_ties_and_probabilities(self):
        self.assertFalse(InformationDecision([110, 110], [100, 136], 5).should_check)
        self.assertEqual(InformationDecision([2, 2], [2, 2], 0).commit, "A")
        self.assertEqual(InformationDecision([4, 4], [6, 1], "0.2", "0.1").ceiling, Fraction(1, 5))
        for edit in (
            {"p_first": 1.02},
            {"check_cost": -1},
            {"b": [1]},
            {"a": [True, 2]},
            {"check_cost": float("nan")},
            {"p_first": "1/0"},
        ):
            with self.assertRaises(ValueError):
                InformationDecision(**{**dict(a=[1, 2], b=[3, 4], check_cost=1), **edit})

    def test_journal_handles_missing_counterfactuals(self):
        records = [
            json.loads(x) for x in (ROOT / "examples" / "outcomes.jsonl").read_text().splitlines()
        ]
        result = summarize(records)[0]
        self.assertEqual(result["adopted_with_comparison"], 1)
        self.assertEqual(result["sum_forecast_on_adopted"], 21)
        self.assertEqual(result["mean_observed_minus_comparison"], 6)
        self.assertEqual(result["cost_all_reviews"], 5)
        self.assertFalse(result["causal_effect_established"])
        self.assertIsNone(summarize(records[1:])[0]["mean_observed_minus_comparison"])
        with self.assertRaises(ValueError):
            summarize(records + records[:1])
        for edit in (
            {"note": "disallowed"},
            {"case": "name"},
            {"cost": -1},
            {"adopted": 1},
            {"observed": None},
            {"forecast_delta": float("inf")},
        ):
            with self.assertRaises(ValueError):
                summarize([{**records[0], **edit}])
