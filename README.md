# Decision Challenger

When does an AI reviewer improve a plan, and when does it spoil one that already works? This project tests three review skills, alternative prompting techniques and decision rules that check a change before accepting it.

[Read the interactive report](https://rogergmartins.github.io/decision-challenger/) · [Reproduce the results](docs/replay.md) · [Design a fresh test](docs/future-tests.md) · [Try the tools](examples/README.md)

## What worked best?

**Keep the current plan unless you can verify a better one.** Asking an AI to challenge a plan sometimes spoiled a good decision. No review prompt consistently won across the tasks we tested.

* **If you can check every option, use an exact solver.** On the portfolio tasks, exhaustive search improved all 288 flawed plans and preserved all 288 sound ones.
* **If you can only check a few options, ask the AI for three distinct plans** without showing it your current choice. Use the [portfolio checker](decision_challenger/portfolio.py) or your own calculation to reject infeasible options and score the rest. Switch only if the best one beats your current plan. This improved **278 of 288** flawed plans and spoiled **0 of 288** sound ones.

Those checks relied on complete, accurate rules. If a key fact is uncertain, use [Change Test](skills/change-test/SKILL.md) to identify what to verify before switching. We haven't established a best method for judgment calls.

**Public research edition 0.2.1** · Decision Challenger contributors. AI tools assisted the study design, implementation, evaluation and writing. The decisions are fictional. Models supplied the experimental responses and some judgments. No humans participated as study subjects. This release contains aggregate statistics, task generators and scoring code. It excludes individual model responses, grading records and model-generated examples.

## What changed after review?

Three models reviewed 96 held-out portfolios with both an optimal and an improvable start. A better feasible plan earns one point, a worse or invalid change loses one, and a tie earns zero.

| Review method | Flawed improved / 288 | Sound spoiled / 288 | Flawed worsened / 288 | Net |
|---|---:|---:|---:|---:|
| Ordinary request | 273 | 9 | 3 | 261 |
| One-line challenge | 266 | 10 | 4 | 252 |
| Decision Challenger | 272 | 11 | 3 | 258 |
| Plan Review | 266 | 9 | 5 | 252 |
| Check the one-line answer | 266 | 0 | 0 | 266 |
| Check first of three | 277 | 0 | 0 | 277 |
| Check all three | 278 | 0 | 0 | 278 |
| Exhaustive search | 288 | 0 | 0 | 288 |

Checking three suggestions gained **4.51 net improvements per 100 starts** relative to a one-line challenge (97.5% interval +1.91 to +7.81). All 26 extra net improvements came from Terra. The point estimate missed the five-point target. The zero observed damage follows from checking against complete, accurate terms. That protection can disappear when the terms are missing or copied incorrectly.

The first study tested two local models on 288 briefs across eight fictional roles. Selective review improved accuracy by 1.13 percentage points relative to a single challenge (95% interval −1.04 to +3.30). It corrected 54 more flawed proposals and kept 41 fewer sound ones.

The follow-up tested 22 portfolio methods, independent scoring, supplier orders, paid information, verdict order and voting. None of the ten planned comparisons passed all four practical thresholds. Written advice and model grading are exploratory. No human or financial benefit has been established.

## Verify the public release

Extract the source ZIP, keep its hidden files and run from the directory containing `SHA256SUMS`. Use Python 3.11 or newer.

```sh
python -B -m study.reproduce
python -B -m unittest discover -s tests -q
```

The first command checks the reviewed files, reconstructs 2,072 request identities, recomputes the primary accuracy interval and all ten follow-up comparisons, and regenerates the HTML in memory. No account, model or third-party package is required. The public data cannot verify individual answer parsing, model judgments or original inference provenance. See the [reproduction guide](docs/replay.md) for those limits and for scoring new, private runs.

Open `report/index.html` locally or use the [static site build](RELEASE.md). The report includes all 96 project cases with computed reference solutions, a cost-of-harm sensitivity control and printable results. [Practice](report/practice.html) uses the 288 first-study questions. Examples in the [review worksheet](report/review.html) are invented.

## Use the techniques

* [Decision Challenger](skills/decision-challenger/SKILL.md) requests a separate assessment when the stakes and reversibility warrant it.
* [Plan Review](skills/plan-review/SKILL.md) compares an existing plan with alternatives.
* [Change Test](skills/change-test/SKILL.md) asks which fact would change the recommendation.

```sh
python -m decision_challenger consult examples/brief.txt --fictional --preview
python -m decision_challenger.plan_review examples/brief.txt --fictional --method change-test
python -m decision_challenger.portfolio examples/portfolio.json
```

The examples above do not contact a model. The wheel contains the CLI and skills. Use the full source for research. See [security boundaries](SECURITY.md) before processing private inputs.

## Research materials

* [First protocol](study/protocol.md) · [Development](study/round2/pilot.md) · [Held-out portfolios](study/round2/confirm.md) · [Anonymous scoring](study/round2/ballots.md)
* [Orders](study/round2/revision.md) · [Information](study/round2/signal.md) · [Verdict position](study/round2/sequence.md) · [Voting](study/round2/panel.md) · [Written advice](study/round2/field.md) · [Rating rubric](study/round2/ratings.md)
* [Data dictionary](docs/data.md) · [Sources](docs/research.md) · [Local model settings](docs/local.md) · [Fresh evaluation guide](docs/future-tests.md)

## License

The original software, reusable skill instructions and templates are licensed under [Apache-2.0](LICENSE). The original report text, figures, fictional scenarios and published statistics are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) to the extent the contributors hold rights. The HTML combines the two. Credit **Decision Challenger contributors, Decision Challenger, version 0.2.1**, link to the copy used and identify changes. [Third-party materials and marks](THIRD_PARTY_NOTICES.md) are excluded. See the [notice](NOTICE).

Please keep evaluation cases out of training datasets to reduce contamination. This is a research request and adds no license restriction.
