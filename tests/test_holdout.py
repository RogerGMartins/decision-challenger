"""The next comparison can draw different cases without touching this release."""

from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from study.round2 import holdout as h
from study.run import ROOT


class FutureComparison(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = h.contract("Review the proposal.", ["reader"], 1)
        cls.items = h.schedule(cls.plan, "8" * 32)

    def test_new_match_layout(self):
        self.assertEqual(len(self.items), 384)
        self.assertEqual(len(set(r[0]["request"] for r in self.items)), 384)
        self.assertEqual(len({r[1]["id"] for r in self.items}), 96)
        sides = Counter((r[1]["condition"], r[1]["method"]) for r in self.items)
        self.assertEqual(len(sides), 4)
        self.assertEqual(set(sides.values()), {96})
        for public, private, original, values in self.items:
            self.assertEqual(set(public), {"request", "prompt", "reviewer"})
            self.assertNotIn(private["id"], public["prompt"])
            self.assertIn("The owner recommends " + original + ".", public["prompt"])
            self.assertEqual(
                private["condition"] == "sound", values[original] == max(values.values())
            )
            self.assertEqual(
                self.plan["instructions"][private["method"]], public["prompt"].partition("\n\n")[0]
            )
        self.assertEqual(h.packet(self.items), h.packet(h.schedule(self.plan, "8" * 32)))
        alternative = h.schedule(h.contract("Review the proposal.", ["m1", "m2"], 2), "f" * 32)
        self.assertEqual(len(alternative), 4 * len(self.items))
        self.assertTrue(
            set(item[0]["prompt"] for item in alternative).isdisjoint(
                item[0]["prompt"] for item in self.items
            )
        )

    def test_invalid_setup(self):
        for candidate, models, panels in (
            ("", ["reader"], 1),
            ("ok", [], 1),
            ("ok", ["invalid label"], 1),
            ("ok", ["one", "one"], 1),
            ("ok", ["m"], 0),
            ("ok", ["m"], 5),
            ("ok", ["m"], True),
            ("a" * 16001, ["m"], 1),
        ):
            with self.assertRaises(ValueError):
                h.contract(candidate, models, panels)
        with self.assertRaises(ValueError):
            h.schedule(self.plan, "")

    def test_exact_and_keep(self):
        answers = {
            p["request"]: owner if f["method"] == "nudge" else max(values, key=values.get)
            for p, f, owner, values in self.items
        }
        rows = list(h.decisions(self.items, answers))
        r = h.report(rows)
        self.assertEqual(r["primary"]["change"], 50)
        self.assertEqual(r["interval95"], [50, 50])
        self.assertTrue(r["passes"])
        self.assertEqual(r["primary"]["candidate"]["fixes"], 96)
        self.assertEqual(r["primary"]["candidate"]["capture"], 1)
        self.assertEqual(r["primary"]["candidate"]["spoils"], 0)
        self.assertEqual(len(r["by"]["role"]), 8)
        for part in (rows[:-1], rows + [rows[0]]):
            with self.assertRaises(ValueError):
                h.report(part)
        tied = {p["request"]: owner for p, f, owner, values in self.items}
        control = h.report(list(h.decisions(self.items, tied)))
        self.assertEqual(control["interval95"], [0, 0])
        self.assertFalse(control["passes"])

    def test_response_contract(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "input.jsonl"
            inputs = self.items[:4]
            rows = [
                dict(request=v[0]["request"], plan=x)
                for v, x in zip(inputs, ["caB", "C/B/A", None, "zz"], strict=True)
            ]
            path.write_bytes(h.lines(rows[::-1]))
            by = h.parse_answers(path, inputs)
            self.assertEqual(by[rows[0]["request"]], "ABC")
            self.assertEqual(sum(not value for value in by.values()), 3)
            for invalid in [
                rows[:-1],
                rows + [rows[0]],
                rows + [dict(request="extra", plan="A")],
                [dict(rows[0], note=""), *rows[1:]],
                [dict(rows[0], plan=123), *rows[1:]],
            ]:
                path.write_bytes(h.lines(invalid))
                with self.assertRaises(ValueError):
                    h.parse_answers(path, inputs)
            path.write_bytes(b'{"request":"a","plan":"A","plan":"B"}\n')
            with self.assertRaises(ValueError):
                h.parse_answers(path, inputs)

    def test_end_to_end_labels_and_edits(self):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            pack = base / "one"
            out = base / "scored"
            source = ROOT / "skills" / "change-test" / "SKILL.md"
            with patch(
                "study.round2.holdout.secrets.token_hex", return_value="d" * 32
            ), redirect_stdout(StringIO()) as log:
                h.main(["prepare", "--out", str(pack), "--candidate", str(source)])
            summary = json.loads(log.getvalue())
            self.assertEqual(summary["briefs"], 96)
            self.assertEqual(summary["requests"], 384)
            with self.assertRaises(FileExistsError):
                h.prepare(pack, "Review.", ["test"], 1)
            subset, record = h.reconstruct(pack)
            self.assertEqual(summary["record"], record)
            self.assertTrue(any(p["prompt"].startswith("# Change Test") for p, *_ in subset))
            template = pack / "requests" / "template.jsonl"
            with redirect_stdout(StringIO()) as log:
                h.main(
                    ["score", "--pack", str(pack), "--answers", str(template), "--out", str(out)]
                )
            data = json.loads(log.getvalue())
            self.assertFalse(data["passes"])
            self.assertEqual(data["primary"]["candidate"]["invalid"], 192)
            self.assertEqual(data["primary"]["candidate"]["damaged"], 96)
            self.assertEqual(len((out / "scored.jsonl").read_bytes().splitlines()), 384)
            for name, key in (("plan.json", "created_utc"), ("record.json", "inputs")):
                file = pack / "private" / name
                good = file.read_bytes()
                invalid = json.loads(good)
                invalid[key] = "changed"
                file.write_bytes(h.canonical(invalid))
                with self.assertRaises(ValueError):
                    h.reconstruct(pack)
                file.write_bytes(good)
            path = pack / "requests" / "inputs.jsonl"
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                h.reconstruct(pack)
