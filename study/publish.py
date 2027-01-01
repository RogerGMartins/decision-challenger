"""Render only numeric summaries, original scenarios and deterministic examples."""

import argparse
from html import escape
import json
from pathlib import Path
from . import workbench, html_policy
from .cases import generate
from .round2 import portfolios
from .run import ROOT
from .reproduce import DESIGNS, policies

UI = ROOT / "study/ui"
LABELS = {
    "keep": "Keep proposal",
    "ordinary": "Ordinary request",
    "nudge": "One-line challenge",
    "original": "Original skill",
    "compact": "Plan Review",
    "repair": "Exchange search",
    "blind": "Independent solution",
    "first": "First of three",
    "agree": "Agree with blind solution",
    "same_value": "Agree on solution and score",
    "shortlist": "Plan Review on shortlist",
    "simple_list": "One-line on shortlist",
    "paired": "Agree with exchange search",
    "eligible": "Feasibility check only",
    "check_nudge": "Check one-line answer",
    "check_compact": "Check Plan Review",
    "check_first": "Check first of three",
    "check_list": "Check all three",
    "check_all": "Check three and Plan Review",
    "three_swaps": "Test three random swaps",
    "one_swap": "Test every single swap",
    "exact": "Search all combinations",
}
TITLES = [
    "Projects · Plan Review",
    "Projects · Check all three",
    "Orders · Plan Review",
    "Orders · Check Plan Review",
    "Orders · Solve from copy",
    "Information · Change Test",
    "Information · Ledger",
    "Information · Solve from copy",
    "Verdict last vs first",
    "Majority vs Sol",
]
FOCUS = [
    "ordinary",
    "nudge",
    "original",
    "compact",
    "check_nudge",
    "check_first",
    "check_list",
    "exact",
]


def read(name):
    return (UI / name).read_text(encoding="utf8")


def table(header, rows):
    def row(tag, values):
        return "<tr>" + "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values) + "</tr>"

    return (
        '<div class="table"><table><thead>'
        + row("th", header)
        + "</thead><tbody>"
        + "".join(row("td", r) for r in rows)
        + "</tbody></table></div>"
    )


def page(title, body, script="", data=None):
    policy = "default-src 'none'; connect-src 'none'; script-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    doc = f"""<!doctype html><html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<title>{escape(title)} · Decision Challenger</title><style>{read("report.css")}</style></head>
<body>{body}
<footer>Decision Challenger contributors · AI-assisted research <a href="licenses.html">Licenses and credits</a> <a href="index.html">Study</a></footer>"""
    if not script:
        return doc + "</body></html>\n"
    blob = (
        json.dumps(data, ensure_ascii=True, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    code = read(script).replace("/*DATA*/null", blob)
    return html_policy.protect(doc + "<script>" + code + "</script></body></html>\n")


def chart(summary):
    ranges = []
    rows = []
    for key, (_, n, _, _, ref, arms) in DESIGNS.items():
        d = summary[key]
        counts = policies(key, d)
        for arm in arms:
            q = d["planned"] if len(arms) == 1 else d["planned"][arm]
            left, right = q.get("interval", q.get("ci975"))
            point = q.get("estimate", q.get("net_per_100_difference"))
            label = TITLES[len(rows)]
            if not -5 <= left <= point <= right <= 9:
                raise ValueError("Update the chart scale")
            ranges.append(
                f'<div>{label}</div><div class="line"><i style="left:{(left+5)*100/14:.4f}%;width:{(right-left)*100/14:.4f}%"></i><em style="left:{(point+5)*100/14:.4f}%"></em></div><span>{point:+.2f} [{left:+.2f}, {right:+.2f}]</span>'
            )
            rows.append(
                [label, n, counts[ref]["net"], counts[arm]["net"], "Yes" if q["passes"] else "No"]
            )
    return "".join(ranges), table(
        ["Comparison", "Starts per arm", "Reference net", "Test net", "Passed"], rows
    )


def index():
    d = json.loads((ROOT / "results/followup.json").read_bytes())
    a = json.loads((ROOT / "results/primary.json").read_bytes())["policies"]
    fields = ("improved", "damaged", "flawed_worse", "net", "per_start")
    groups = {}

    def add(key, title, rows):
        groups[key] = dict(name=title, data={k: {z: rows[k][z] for z in fields} for k in LABELS})

    add("all", "All three models", d["confirm"]["policies"])
    for key in ("model", "role", "task", "variant"):
        for k, g in d["confirm"]["groups"][key].items():
            name = {
                "0": "Runner-up",
                "1": "10–30 points behind",
                "2": "No improving single swap",
            }.get(k, k)
            add(key + "-" + k, key.title() + " · " + name, g)
    add("pilot", "Development sample", d["pilot"]["policies"])
    cases = [
        dict(id=c.id, text=c.text, role=c.role, bad=c.bad, good=c.good, low=c.low, high=c.high)
        for c in sorted(portfolios.generate("confirm"), key=lambda c: c.id)
    ]
    forest, transfer = chart(d)
    votes = table(
        ["Anonymous scoring", "Improved", "Sound spoiled", "Flawed worsened", "Net"],
        [
            [label, *[d["ballots"]["policies"][k][f] for f in fields[:4]]]
            for k, label in (
                ("audit", "First reading"),
                ("reverse", "Reverse reading"),
                ("concur", "Same winner twice"),
                ("strict", "Same winner and scores"),
            )
        ],
    )
    field = table(
        ["Writing method", "All three / 48", "Strict / 144", "Sound spoiled / 48"],
        [
            [LABELS.get(k, "Change Test"), r["all_three"], r["strict"], r["spoiled"]]
            for k, r in d["field"]["all"].items()
        ],
    )
    local = table(
        ["Review", "Flawed fixed / 576", "Sound preserved / 576", "Correct / 1,152"],
        [
            [title, *[a[k][cond]["correct"] for cond in ("flawed", "sound", "all")]]
            for k, title in (
                ("plain", "Ordinary request"),
                ("nudge", "One-line challenge"),
                ("selective", "Selective review"),
                ("conflict", "Review every conflict"),
            )
        ],
    )
    text = read("index.html")
    for key, value in dict(
        forest=forest, transfer=transfer, votes=votes, field=field, local=local
    ).items():
        text = text.replace("{{" + key + "}}", value)
    return page(
        "When should AI challenge a plan?",
        text,
        "report.js",
        dict(groups=groups, labels=LABELS, focus=FOCUS, cases=cases),
    )


def practice():
    return page(
        "Practice",
        """<nav><strong>Decision Challenger</strong><a href="index.html">Study</a></nav><main>
    <header><div class="over">Practice · 288 fictional decisions</div><h1>What would you choose?</h1>
    <p>Work through a brief, then compare your choice with the task’s reference rule. Nothing is sent or saved.</p>
    <label>Brief <select id="brief"></select></label> <button id="next" type="button">Next →</button></header>
    <section><h2 id="role"></h2><p id="task"></p><div id="options"></div><p id="status" role="status"></p>
    <p class="note">These are generated practice questions. They contain no historical model choices or feedback from participants.</p></section></main>""",
        "practice.js",
        [
            dict(
                id=c.id,
                role=c.brief.role,
                task=c.brief.objective,
                options=c.brief.options,
                key=c.good,
                reason=c.explanation,
            )
            for c in sorted(generate(), key=lambda c: c.id)
        ],
    )


def licenses():
    return page(
        "Licenses",
        """<main><header><div class="over">Decision Challenger · 0.2.1</div><h1>Licenses and credits</h1>
    <p>Credit the Decision Challenger contributors, version 0.2.1. Include a link to the source you used and identify any changes. Reuse does not imply endorsement.</p>
    <p>AI tools helped design the experiments, implement the software, evaluate decisions and draft the report. Models supplied the study decisions and some judgments. All scenarios are fictional. No human trial took place.</p>
    <p>Original research text, figures, fictional cases and aggregate data are available under <a href="https://creativecommons.org/licenses/by/4.0/">Creative Commons Attribution 4.0 International</a> where the contributors hold rights. Individual replies are withheld. Third-party material and marks remain outside this grant.</p>
    <p>Software, templates, scripts and reusable skill instructions use Apache License 2.0. The software notice and license follow.</p>
    <p>The external transfer study used <a href="https://github.com/suzgunmirac/BIG-Bench-Hard">BIG-Bench Hard</a> and the <a href="https://github.com/google/BIG-bench/tree/main/bigbench/benchmark_tasks/logical_deduction">original logical deduction task</a>. Question text and model weights are excluded.</p>
    </header><section><h2>Software terms</h2><pre>"""
        + escape("\n".join((ROOT / n).read_text(encoding="utf8") for n in ("NOTICE", "LICENSE")))
        + "</pre></section></main>",
    )


def render():
    return {
        "index.html": index(),
        "practice.html": practice(),
        "order.html": workbench.render_order(),
        "review.html": workbench.render(),
        "worksheet.html": workbench.render_worksheet(),
        "licenses.html": licenses(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out.resolve()
    if out.is_relative_to(ROOT):
        parser.error("Use a fresh directory outside the checkout")
    out.mkdir(exist_ok=False)
    for filename, content in render().items():
        (out / filename).write_bytes(content.encode("utf8"))
