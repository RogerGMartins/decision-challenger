"""Cross-check the offline browser calculations and prompts against the Python package."""

import itertools
import json
import shutil
import subprocess
import unittest
from dataclasses import asdict

from decision_challenger.consult import open_request, present, single_prompt
from decision_challenger.core import Opinion, prompt
from decision_challenger.information import InformationDecision
from decision_challenger.worksheet import calculate
from study import workbench
from study.cases import generate
from study.run import ROOT


def vectors():
    config = workbench.config()
    cases = []
    first = Opinion("B", "Observed $5 {other_fact} from the quote.")
    other = Opinion("D", "The other case needs {role} checked.")
    for c in generate():
        proposal = c.good
        b = c.brief
        source = c.source
        full = prompt(b, "synthesis", proposal, source, first, other)
        cases.append(
            {
                "input": dict(**asdict(b), proposal=proposal, source=source),
                "initial": single_prompt(b, proposal, source, "plain"),
                "review": single_prompt(b, proposal, source, "blind") if b.needs_review else None,
                "final": (
                    present(full, b, proposal, source, study_cue=False) if b.needs_review else None
                ),
            }
        )
    free = config["brief"] + " {role} $& $1 {standalone}."
    open_text = open_request(free, "local")["messages"][0]["content"]
    calculations = []
    for a, b, p, fee in itertools.product(
        ((-4, 9), (1, 1), (80, 90), (110, 110)),
        ((0, 1), (9, -2), (100, 136), (105, 120)),
        (0, 0.15, 0.5, 0.95, 1),
        (0, 0.5, 1, 5, 15),
    ):
        d = InformationDecision(a, b, fee, p)
        calculations.append(dict(data=(*a, *b, p, fee), result=d.explain()))
    return dict(
        config=config,
        cases=cases,
        first=asdict(first),
        other=asdict(other),
        openInput=free,
        openText=open_text,
        calculations=calculations,
    )


class BrowserTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js is optional for browser cross-checks")
    def test_fixture(self):
        example, = workbench.score_examples()
        self.assertEqual(example["actual"], [32, 39, 36])

    def test_worksheet_offline(self):
        text = workbench.render_worksheet()
        self.assertIn("connect-src 'none'", text)
        for token in (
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
            self.assertNotIn(token, text)

    @unittest.skipUnless(shutil.which("node"), "Node.js is optional for browser cross-checks")
    def test_worksheets(self):
        payload = [
            dict(
                clean=workbench.worksheet_case(c),
                shifted=workbench.worksheet_case(c, shifted=True),
                totals=calculate(c.brief).totals,
                key=c.good,
            )
            for c in generate()
            if c.family in ("ownership", "upside")
        ]
        result = subprocess.run(
            [shutil.which("node"), str(ROOT / "tests" / "verify_worksheets.cjs")],
            input=json.dumps(payload).encode(),
            capture_output=True,
            cwd=ROOT,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf8", errors="replace"))
        self.assertIn("96 correct worksheets, 96 shifted worksheets", result.stdout.decode())

    def test_offline_page_has_no_external_service(self):
        content = workbench.render()
        self.assertIn("connect-src 'none'", content)
        for token in (
            "/*MODEL*/",
            "/*CONFIG*/null",
            "fetch(",
            "XMLHttpRequest",
            "localStorage",
            "sessionStorage",
            "document.cookie",
            "innerHTML",
            "<script src=",
        ):
            self.assertNotIn(token, content)
        self.assertEqual(len(workbench.presets()), 9)

    @unittest.skipUnless(shutil.which("node"), "Node.js is optional for browser cross-checks")
    def test_cross_language_vectors(self):
        node = shutil.which("node")
        exercise = subprocess.run(
            [node, str(ROOT / "tests" / "verify_app.cjs")],
            input=json.dumps(vectors()).encode(),
            capture_output=True,
            cwd=ROOT,
            timeout=65,
        )
        self.assertEqual(exercise.returncode, 0, exercise.stderr.decode("utf-8", errors="replace"))
        self.assertIn("288 prompt sets, 400 calculations", exercise.stdout.decode())

    @unittest.skipUnless(shutil.which("node"), "Node.js is optional for browser cross-checks")
    def test_no_script_syntax_errors(self):
        for name in (
            "report.js",
            "review.js",
            "metrics.js",
            "review-model.js",
            "worksheet-model.js",
            "worksheet.js",
            "order-model.js",
            "order.js",
        ):
            checked = subprocess.run(
                [shutil.which("node"), "--check", str(ROOT / "study" / "ui" / name)],
                capture_output=True,
                timeout=15,
            )
            self.assertEqual(checked.returncode, 0, checked.stderr.decode(errors="replace"))
