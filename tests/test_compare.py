"""Check reusable evaluation inputs with fabricated example choices."""

import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest

from decision_challenger.local import payload
from study import compare
from study.experiment import digest
from study.run import ROOT, read_lines


class CompareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = compare._tasks()
        cls.example = compare.example()
        cls.saved = json.loads((ROOT / "results/primary.json").read_bytes())

    def test_unlabeled_prompt_shape(self):
        data = compare.packet()
        self.assertEqual(len(data["tasks"]), 576)
        self.assertEqual([x["id"] for x in data["tasks"]], sorted(self.tasks))
        for row in data["tasks"]:
            self.assertEqual(
                set(row),
                {
                    "id",
                    "proposal",
                    "source",
                    "brief",
                    "plain_prompt",
                    "nudge_prompt",
                    "blind_prompt",
                },
            )
            self.assertEqual(
                set(row["brief"]), {"role", "objective", "options", "stakes", "reversible"}
            )
            self.assertNotIn("confident", row["blind_prompt"])

    def test_synthetic_example(self):
        self.assertEqual(
            compare.score(self.example, reps=100)["candidate_minus_baseline"]["all"]["estimate"], 0
        )

    def test_failure_is_retained_and_zero_calls_can_be_valid(self):
        data = copy.deepcopy(self.example)
        for row in data["answers"]:
            row["baseline"] = {"choice": None, "calls": 1}
            row["candidate"] = {"choice": self.tasks[row["id"]][2]["proposal"], "calls": 0}
        report = compare.score(data, reps=8)
        self.assertEqual(report["all"]["baseline"]["invalid"], 576)
        self.assertEqual(report["all"]["candidate"]["correct"], 288)
        self.assertEqual(report["all"]["candidate"]["calls"], 0)
        self.assertEqual(report["candidate_minus_baseline"]["all"]["ci95"], [0.5, 0.5])
        self.assertEqual(report["groups"]["condition"]["sound"]["fixes"], 288)
        self.assertEqual(report["groups"]["condition"]["flawed"]["both_wrong"], 288)

    def test_reject_unknown_duplicate_incomplete_or_extra_records(self):
        rows = self.example["answers"]
        for answers in (
            rows[:-1],
            rows[1:] + [rows[1]],
            [dict(rows[0], id="off_key")] + rows[1:],
            [dict(rows[0], notes="extra")] + rows[1:],
        ):
            with self.assertRaises(ValueError):
                compare.score(dict(self.example, answers=answers), reps=1)
        with self.assertRaises(ValueError):
            compare.score(dict(self.example, format="different"), reps=1)
        with self.assertRaises(ValueError):
            json.loads('{"choice":"C","choice":"A"}', object_pairs_hook=compare._unique)

    def test_reject_malformed_choices_or_call_counts(self):
        for field, value in (
            ("calls", -1),
            ("calls", False),
            ("calls", 1.5),
            ("calls", None),
            ("choice", "A/B"),
            ("choice", ""),
            ("choice", True),
        ):
            row = copy.deepcopy(self.example["answers"][0])
            row["candidate"][field] = value
            with self.assertRaises(ValueError):
                compare.score(
                    dict(self.example, answers=[row] + self.example["answers"][1:]), reps=1
                )

    def test_outputs_guard_against_overwriting_or_mixing_into_study(self):
        with self.assertRaises(ValueError):
            compare.write_new(ROOT / "local-test.local.json", {})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "candidate.local.json"
            with contextlib.redirect_stdout(io.StringIO()):
                compare.main(["example", str(path)])
            self.assertEqual(json.loads(path.read_bytes()), self.example)
            with self.assertRaises(FileExistsError):
                compare.write_new(path, {})
            self.assertEqual(json.loads(path.read_bytes()), self.example)
