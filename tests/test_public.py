"""Tests for the statistical release and its boundaries, using no original responses."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from study import bundle, pages, preflight, publish, reproduce
from study.round2 import rerun
from study.run import ROOT


class PublicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = dict(bundle.checked_files(ROOT))
        cls.stats = json.loads(cls.files["results/followup.json"])

    def test_no_unreviewed_evidence(self):
        self.assertEqual(
            [n for n in self.files if n.startswith("evidence/")], ["evidence/design.json"]
        )
        self.assertEqual({n for n in self.files if n.startswith("results/")}, bundle.PUBLIC_DATA)
        self.assertNotIn("subprocess", self.files["study/round2/host.py"].decode())
        for n in self.files:
            self.assertFalse(n.endswith((".pdf", ".gz", ".whl", ".zip")))
            if n.endswith(".jsonl"):
                self.assertEqual(n, "examples/outcomes.jsonl")

    def test_block_forbidden_files_even_in_manifest(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name in (
                "report/experiments.pdf",
                "results/all.csv",
                "results/field.json",
                "evidence/round2/a.jsonl.gz",
                "evidence/open/open-qwen.jsonl",
                "docs/export.jsonl",
                "report/hidden.html",
                "docs/backup.gz",
            ):
                path = root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.touch()
                with self.assertRaises(ValueError):
                    bundle.validate_name(root, name)
            with self.assertRaises(ValueError):
                preflight.clean_tree(root, {})

    def test_html_and_tables_are_pinned(self):
        for key in ("results/blocks.csv", "results/followup.json", "report/index.html"):
            with self.assertRaises(ValueError):
                preflight.validate({**self.files, key: self.files[key] + b" "})

    def test_token_check_does_not_echo_payload(self):
        fake = b"sk-" + b"z" * 32
        with self.assertRaises(ValueError) as e:
            preflight.validate({**self.files, "README.md": fake})
        self.assertNotIn(fake.decode(), str(e.exception))

    def test_public_site_has_only_fixed_targets(self):
        output = pages.site({**self.files, "report/private.txt": b"", "results/other.csv": b""})
        self.assertEqual(
            set(output),
            {n[7:] for n in bundle.PAGES}
            | bundle.PUBLIC_DATA
            | {"LICENSE.txt", "NOTICE.txt", "THIRD_PARTY_NOTICES.txt", ".nojekyll"},
        )
        for name in bundle.PAGES:
            self.assertNotIn(b"../results/", output[name[7:]])
            self.assertNotIn(b"evidence/", output[name[7:]])

    def test_fresh_html(self):
        for k, v in publish.render().items():
            self.assertEqual(v.encode(), self.files["report/" + k])
            self.assertIn("licenses.html", v)
            self.assertNotIn("fetch(", v)
            self.assertNotIn("localStorage", v)

    def test_local_interval(self):
        r = reproduce.local(json.loads(self.files["results/primary.json"]))
        self.assertAlmostEqual(r["estimate"], 13 / 1152)
        self.assertLess(r["ci95"][0], 0)

    def test_ten_planned_comparisons(self):
        by_stage = reproduce.blocks()
        rows = [r for k, v in by_stage.items() for r in reproduce.contrasts(k, v, self.stats[k])]
        self.assertEqual(len(rows), 10)
        self.assertFalse(any(r["passes"] for r in rows))
        self.assertAlmostEqual(max(r["estimate"] for r in rows), 100 * 26 / 576)

    def test_groups_cannot_be_dropped(self):
        rows = reproduce.blocks()["panel"]
        rows.popitem()
        with self.assertRaises(ValueError):
            list(reproduce.contrasts("panel", rows, self.stats["panel"]))

    def test_offline_guard(self):
        for event in ("subprocess.Popen", "socket.connect", "os.system"):
            with self.assertRaises(RuntimeError):
                reproduce.offline(event, ())

    def test_no_response_dependent_stages_exported(self):
        self.assertEqual(sum(len(rerun.schedule(k)) for k in rerun.STAGES), 2072)
        self.assertFalse(set(rerun.STAGES) & {"ratings", "bridge", "advice", "ballots"})

    def test_packet_contract(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "packets.jsonl"
            self.assertEqual(rerun.export("confirm", p), 432)
            with p.open(encoding="utf8") as f:
                self.assertEqual(
                    set(json.loads(next(f))), {"request", "model", "effort", "prompt", "schema"}
                )
            with self.assertRaises(FileExistsError):
                rerun.export("confirm", p)

    def test_retain_invalid_slots(self):
        packet = rerun.schedule("confirm")[0]
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "trial.jsonl"
            row = json.dumps({"request": packet.request, "output": None}) + "\n"
            p.write_text(row, encoding="utf8")
            items, bad = rerun.read_answers(p, [packet])
            self.assertEqual(bad, len(packet.slots))
            self.assertTrue(all(x is None for x in items.values()))
            for invalid in ("", row + row, '{"request":"wrong","output":null}\n'):
                p.write_text(invalid, encoding="utf8")
                with self.assertRaises(ValueError):
                    rerun.read_answers(p, [packet])
