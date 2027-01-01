# Reproducing Decision Challenger 0.2.1

Use the full source directory with Python 3.11 or newer. Keep the extracted directory unchanged, including dotfiles and line endings. All paths below are relative to the source root. Put new runs, answers and temporary environments in a separate private directory.

## Recalculate the published comparisons

```sh
python -B -m study.preflight --clean-tree
python -B -m study.reproduce
python -B -m unittest discover -s tests -q
```

No sign-in, API key, weights or network access is needed. Node.js is optional for cross-checking interface calculations. The strict check rejects unlisted files including caches. Run it before installing packages or building a wheel. The reproduction command checks the reviewed files, original local study design, nine request schedules and regenerated web pages.

The first experiment uses 10,000 stratified resamples of 288 paired units (seed 47031). Expect **+1.13 percentage points** with a 95% interval of −1.04 to +3.30. For the ten later comparisons resample entire blocks 20,000 times. Each draw preserves the pairing across methods. Apply a two-sided Bonferroni adjustment within each experiment using linear percentile interpolation. Checking all three alternatives versus the one-line prompt should yield **+4.51 per 100**, with a 97.5% interval of +1.91 to +7.81.

See the [data dictionary](data.md) and [calculation code](../study/reproduce.py). This verifies statistics conditional on supplied counts. Individual responses, choices, explanations, transcriptions and grader records are withheld. You cannot replay the original parsing or regrade the writing from this release. Fresh runs will generally differ.

## Reconstruct follow-up prompts without calling a model

```sh
python -B -m study.round2.rerun export confirm --out ../confirm.jsonl
```

The export contains one JSON object per request. `request` identifies a packet. `prompt` is the complete user message. `schema` is the structured-output contract. `model` and `effort` describe the requested route. Only the message and schema belong in model input. Never attach a reference solution or the full file. The generator verifies each ordered schedule against a separate digest of the original request metadata.

| Stage | Requests | Export | New-run scoring command |
|---|---:|---|---|
| pilot | 144 | Yes | — |
| confirm | 432 | Yes | Yes |
| suppliers | 160 | Yes | — |
| solo | 360 | Yes | — |
| field | 120 | Yes | — |
| revision | 448 | Yes | Yes |
| signal | 192 | Yes | Yes |
| sequence | 144 | Yes | Yes |
| panel | 72 | Yes | Yes |

The remaining 598 scheduled calls came from bridge, advice, ballots and ratings. Those stages include follow-ups built from earlier model responses. Their original schedules cannot be exported independently. Their protocols, generators or grading rules and aggregate findings remain available. One rejected invocation accounts for 12 missing rating slots. Four other slots were malformed. The 15,562 scheduled slots include grading and controls and are not independent samples.

## Run a new comparison on the same inputs

1. Choose an authorized inference system and record model, date, settings, cost limit and failure policy. The original CLI reported `0.180.0-alpha.5.1` with ChatGPT sign-in. It requested an ephemeral read-only context with user settings, memories, project instructions, shell, web, apps, plugins and subagents disabled. The requested models were GPT-6.1 Terra, GPT-6.2 Sol, GPT-6.3 Astra and, on selected tasks, GPT-6 Luna. Effort was low except for the medium arm of `solo`. The public tool does not invoke Codex. Provider availability, hidden settings and model weights cannot be guaranteed.
2. Submit each packet separately. Keep the item order and integer slots. Keep the same reviewer substitution for every occurrence of a requested route. Disclose substitutions. Record failures explicitly and avoid retrying based on answer quality.
3. Save one JSON line per packet outside the checkout with exactly two fields. Copy the `request` digest unchanged. Store the complete structured reply as a JSON **string** in `output`, or use JSON null for a missing reply. A missing line, duplicate request or unknown digest fails validation. The decoder treats malformed slots as invalid according to the study rules.
4. Run the scorer below. Compare `summary.planned` in your result to the corresponding stage’s `planned` section in `results/followup.json`. The confirmation scorer keeps the original development selection fixed. No historical responses are needed.

```sh
python -B -m study.round2.rerun score confirm --answers ../my-answers.jsonl --out ../my-summary.json
```

Use the same workflow with `revision`, `signal`, `sequence` or `panel`. Each summary includes missing and invalid slot counts. Keep the entire run private, including result files. Review the applicable provider terms before any collection or redistribution.

## Test a new reviewer

For new scenarios follow the [fresh test protocol](future-tests.md). This freezes an instruction, draws new portfolios and scores both arms. A repeat on published cases cannot demonstrate out-of-sample performance.

For the first study, see the [pinned local model settings and run order](local.md). To benchmark a pair of arbitrary policies on its 576 presentations, start with this offline format check.

```sh
python -B -m study.compare export ../tasks.local.json
python -B -m study.compare example ../demo.local.json
python -B -m study.compare score ../demo.local.json
```

Both example policies keep the proposed choice. They get 288 of 576 right and tie. Replace each policy outcome privately with its selected letter (A–D or null for a failure) and nonnegative call count. Keep every task ID once and submit a complete file. The scorer reports fixes, spoils, a paired interval and subgroup results.

## Regenerate the report

```sh
python -B -m study.publish --out ../preview
python -B -m study.pages --out ../site.zip
```

Use fresh output paths. The preview is a set of standalone HTML files. Data links assume a sibling `results` directory. The site ZIP contains both the pages and the linked summaries, ready to serve under a repository subpath. See [release instructions](../RELEASE.md).
