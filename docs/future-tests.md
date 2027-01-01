# A fresh test for the next review method

The public cases are now development material. Use them to understand failures, then set aside a new test before comparing the next change. The [holdout tool](../study/round2/holdout.py) records one exact instruction and draws new project problems. It runs locally, makes no network requests and uses no model allowance.

## Decide what to test before drawing

Write one instruction, fix the reviewer versions and decoding settings, and choose a panel count. Keep the instruction short enough to use without examples from the public test. If the intervention changes more than wording, describe the complete procedure separately and freeze that document too. Avoid optimizing the model or procedure after opening a panel.

One panel gives 96 new briefs. Each of eight roles faces four scoring rules in three variants. An owner starts with the unique optimum on one presentation and a valid but improvable plan on another. The same two presentations are used with a one-line challenge and the proposed instruction. There are **384 separate requests per reviewer per panel**. The example below creates requests for two reviewers, for 768 total. Use one to eight public model labels and one to four panels. Use no personal identifiers or private material.

```sh
python -m study.round2.holdout prepare --candidate skills/change-test/SKILL.md --reviewers model-a model-b --panels 1 --out ../new-test
```

This is an example of how to test a frozen skill. Supply the path to a UTF-8 text file to evaluate a new instruction. A skill file's leading YAML metadata is removed. Both arms have the same final instruction to return only the selected project letters. This tests the final decision in a constrained format. It does not test automatic skill selection or explanation quality.

The tool writes a dated plan before drawing a fresh random seed. It checks for reused project terms and independently recovers scores from the public wording. It shuffles all prompts and gives them opaque IDs. The output directory must be new. Retain the three printed digests for the instruction and settings, input file and run record. A local record can detect changes when checked against a trusted copy. It cannot prove the time of registration or prevent discarded draws. Share a dated commitment before testing if independent verification matters.

## Collect the decisions

Use only `requests/inputs.jsonl` to administer the test. Keep `private/` with the evaluator. The visible file has three fields in each line.

| Field | Use |
| --- | --- |
| `request` | Join key for the result, never part of the prompt |
| `reviewer` | Preassigned model label for routing the request |
| `prompt` | Complete text of one request |

Give each question its own fresh context. Do not batch, share earlier answers, reveal the companion presentation or ask for corrections. Apply the same setup and effort in both arms. Save the original replies and usage separately. Preserve every assigned row, even when the model fails. A model could infer which instruction it received or calculate an optimum itself, so the absence of the evaluator's key is a limited form of blinding.

Copy `requests/template.jsonl` to `answers.jsonl` outside the requests directory. Each line has exactly `request` and `plan`. Put the unedited letter response in `plan`. Use JSON `null` for a missing response. Lowercase letters, letter order and surrounding whitespace are ignored. Strings with prose, duplicate letters or infeasible choices fail. Do not extract a favorable plan from the prose. Unknown, repeated and omitted IDs fail the file check. Keep the original schedule for every method.

## Score once

```sh
python -m study.round2.holdout score --pack ../new-test --answers ../new-test/answers.jsonl --out ../new-scores
```

The scorer re-creates the recorded requests and verifies their contents. `scored.jsonl` provides decision-level outcomes. `summary.json` contains the comparison, diagnostics by reviewer and task, and per-role and per-variant summaries. Each better feasible plan earns +1, each worse or infeasible response earns −1, and no change in value earns zero. The primary estimate is the difference in net improvements per 100 proposals between the candidate and the one-line challenge.

A 95% percentile interval uses 20,000 draws of whole briefs with replacement. All versions, models and both methods travel together within a brief. These individual requests have a different unit of resampling from the batched second study. With one planned contrast, the four practical screens require a positive lower limit, at least five additional net improvements per 100, at most two percentage points lost in the improvement rate on flawed starts, and at most 2% of sound plans harmed. The last two conditions are descriptive. Passing cannot guarantee a low future damage rate.

## What would count as new evidence?

1. **Fresh values.** A new draw here tests the same family of optimization tasks. Report every panel and the result for each fixed reviewer. Repeated panels cannot establish generality outside these templates.
2. **Fresh mechanisms.** Test the same frozen rule on tasks with different objectives or sources of error. Include ambiguity, explicitly non-negotiable constraints, costs of changing course and an option to keep the current decision. Set the answer key and the cost of a false alarm before reading responses.
3. **Fresh decision owners.** For claims about people, measure what people actually do with the advice. A human trial would need separate consent, assignment and measurement procedures. No human results are in this release.

If a new rule was selected after studying results, the next evaluation needs a new fixed test. Do not choose a preferred draw, reviewer or threshold after observing the scores. A more valuable result may be a reliable explanation of a failure.
