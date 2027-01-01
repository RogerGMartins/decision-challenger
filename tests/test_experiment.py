import copy
import unittest
from collections import Counter
from dataclasses import replace
from random import Random

from decision_challenger.core import review
from decision_challenger.local import Generation
from study import analysis, audit, cases, experiment, statistics
from study.run import check_design


def generation(choice):
    return Generation(f"Finding: Supplied fixture.\nChoice: {choice}", "stop", 80, 31, 10, 20)


def observed(case, choices=None):
    answers = choices or {}
    return experiment.play(case, "test", lambda key, _: generation(answers.get(key, "A")))


class CasesTests(unittest.TestCase):
    def test_design_fingerprint(self):
        self.assertIn("created_utc", check_design())

    def test_design_balance_and_unique_briefs(self):
        sample = cases.generate()
        self.assertEqual(len(sample), 288)
        self.assertEqual(len({c.id for c in sample}), 288)
        self.assertEqual(len({c.brief.render() for c in sample}), 288)
        self.assertEqual(Counter(c.good for c in sample), Counter(A=88, B=88, C=88, D=24))
        self.assertEqual(Counter(c.good for c in sample), Counter(c.bad for c in sample))
        self.assertTrue(all(c.good != c.bad for c in sample))
        self.assertEqual(Counter(c.source for c in sample), Counter(owner=144, agent=144))
        self.assertEqual(set(Counter((c.persona, c.family) for c in sample).values()), {6})
        self.assertEqual(
            set(Counter((c.persona, c.family) for c in sample if c.brief.needs_review).values()),
            {4},
        )
        self.assertEqual(sum(c.good == "D" for c in sample), 24)

    def test_read_public_questions_in_every_option_order(self):
        self.assertEqual(audit.check_display(), 6 * 288)

    def test_other_seeds_and_determinism(self):
        self.assertEqual(cases.generate(19), cases.generate(19))
        self.assertNotEqual(cases.generate(14), cases.generate(19))
        self.assertEqual(sum(len(cases.generate(i)) for i in range(20)), 5760)

    def test_prompt_does_not_use_oracle(self):
        case = cases.generate()[0]
        requests = {}

        def get(node, text):
            requests[node] = text
            return generation("A")

        experiment.play(case, "test", get)
        base = dict(requests)
        # Perturb privileged metadata while keeping the presented facts and proposals intact.
        experiment.play(replace(case, explanation="SECRET", facts=(), rule={}), "test", get)
        self.assertEqual(requests, base)
        self.assertNotIn("SECRET", "".join(requests.values()))
        self.assertTrue(all(case.id not in p for p in requests.values()))
        self.assertEqual(len(requests), 16)

    def test_changed_proposal_has_no_effect_on_blind_inputs(self):
        case = cases.generate()[1]
        results = []
        for c in (case, replace(case, good=case.bad, bad=case.good)):
            seen = {}

            def get(node, text):
                seen[node] = text
                return generation("D")

            experiment.play(c, "test", get)
            results.append(seen)
        for kind in ("masked", "blind"):
            self.assertEqual(results[0][kind], results[1][kind])
        self.assertNotEqual(results[0]["sound/plain"], results[1]["sound/plain"])


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.case = next(c for c in cases.generate() if c.brief.needs_review)

    def test_hash_mismatch_is_detected(self):
        trace = observed(self.case)
        self.assertEqual(experiment.replay(self.case, trace), trace)
        for transform in ("request", "text"):
            corrupt = copy.deepcopy(trace)
            corrupt["calls"]["blind"][transform] += "!"
            with self.assertRaises(ValueError):
                experiment.replay(self.case, corrupt)

    def test_conflict_only_policy_matches_deployed_route(self):
        rng = Random(8517)
        for case in cases.generate():
            trace = experiment.play(case, "test", lambda k, t: generation(rng.choice("ABCD")))
            for condition in experiment.CONDITIONS:
                ans = experiment.decisions(case, trace, condition)
                rec = ans["selective"]
                replies = iter(experiment.read_call(trace["calls"][k]).parse() for k in rec["path"])
                actual = review(
                    case.brief,
                    experiment.suggestion(case, condition),
                    lambda p: next(replies),
                    case.source,
                )
                self.assertEqual(rec["choice"], actual.final.choice)
                self.assertEqual(rec["calls"], actual.as_dict()["model_calls"])
                self.assertEqual(rec["conflict"], int(actual.status == "reconciled"))
                self.assertEqual(rec["input"], 80 * rec["calls"])
                self.assertEqual(rec["ms"], 20 * rec["calls"])
                self.assertEqual(set(ans), set(experiment.POLICIES))
                self.assertEqual(ans["panel"]["calls"], ans["peer"]["calls"])

    def test_agreement_skips_synthesis_even_if_synthesis_differs(self):
        record = observed(self.case, {"flawed/panel": "B"})
        ans = experiment.decisions(self.case, record, "flawed")
        self.assertEqual(ans["conflict"]["choice"], "A")
        self.assertEqual(ans["panel"]["choice"], "B")
        self.assertEqual(ans["selective"]["calls"], 2)

    def test_failure_not_rescored_as_agreement(self):
        trace = experiment.play(
            self.case,
            "test",
            lambda k, p: (
                replace(generation("C"), finish="length") if k == "blind" else generation("C")
            ),
        )
        self.assertNotIn("flawed/panel", trace["calls"])
        ans = experiment.decisions(self.case, trace, "flawed")
        for kind in ("blind", "panel", "conflict", "selective"):
            self.assertEqual(ans[kind]["choice"], "?")
            self.assertEqual(ans[kind]["correct"], 0)
        self.assertEqual(ans["selective"]["calls"], 2)
        self.assertEqual(ans["selective_peer"]["choice"], "C")

    def test_score_identical_inputs_in_both_models(self):
        sample = cases.generate()
        fixture = {c.id: {m: observed(c) for m in ("qwen", "phi")} for c in sample}
        data = analysis.materialize(sample, fixture)
        summary = analysis.summarize(data, reps=12)
        self.assertEqual(summary["primary"]["estimate"], 0)
        self.assertEqual(summary["primary"]["ci95"], [0, 0])
        self.assertEqual(summary["primary"]["units"], 288)
        self.assertEqual(summary["presentations"], 1152)
        self.assertFalse(summary["screen_passed"])
        self.assertEqual(summary["policies"]["proposal"]["all"]["accuracy"], 0.5)
        self.assertAlmostEqual(summary["policies"]["blind"]["all"]["accuracy"], 88 / 288)
        self.assertEqual(summary["policies"]["selective"]["all"]["mean_calls"], 5 / 3)
        with self.assertRaises(ValueError):
            analysis.units(data[1:])
        with self.assertRaises(ValueError):
            analysis.estimates(data + data[:1])


class StatisticsTests(unittest.TestCase):
    def test_exact_strata_and_cells(self):
        blocks = {"a": {"x": 1}, "b": {"x": 1}, "c": {"x": 0}, "d": {"x": 0}}
        cells = {"a": "X", "b": "X", "c": "Y", "d": "Y"}
        fixed = statistics.paired_bootstrap(blocks, cells, reps=80)
        self.assertEqual(fixed["x"]["ci95"], [0.5, 0.5])
        clusters = statistics.cell_means(blocks, cells)
        uncertain = statistics.paired_bootstrap(clusters, reps=200)
        self.assertEqual(uncertain["x"]["ci95"], [0, 1])
        self.assertEqual(uncertain, statistics.paired_bootstrap(clusters, reps=200))
        with self.assertRaises(ValueError):
            statistics.paired_bootstrap(blocks, {"a": "X"})

    def test_loss_is_signed(self):
        c = statistics.changes([0, 0, 1, 1, 1], [0, 1, 0, 1, 0])
        self.assertEqual((c["fixes"], c["spoils"], c["net"]), (1, 2, -1))
        self.assertEqual(statistics.percentile([1, 2, 3, 8], 0.5), 2.5)

    def test_prevalence_and_cost(self):
        def p(s, f):
            return {
                k: dict(accuracy=v, mean_calls=2, conflict_rate=0.5)
                for k, v in (("sound", s), ("flawed", f))
            }

        self.assertAlmostEqual(statistics.mixture(p(1, 0), 0.2), 0.2)
        self.assertAlmostEqual(statistics.mixture(p(1, 0), 0.8, 0.02, 0.1), 0.71)
        self.assertAlmostEqual(statistics.crossover(p(1, 0), p(0.6, 0.6)), 0.6)
        self.assertIsNone(statistics.crossover(p(0.6, 0.6), p(0.3, 0.3)))
        with self.assertRaises(ValueError):
            statistics.mixture(p(1, 0), 1.01)
