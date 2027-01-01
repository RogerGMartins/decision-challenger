# Does putting the verdict last change the decision?

## Why this was added

The [written follow-up](field.md) required an action and an explanation. In some answers a wrong action accompanied a comparison that both graders accepted. The strict scoring rule already counts those as failures. We are keeping those scores. This prompted an experiment about response structure on a separate task. No written reply is used to construct the prompts, select an example, change a skill or tune a model.

We fixed the experiment after grading the written set and during collection of the [paid-information study](signal.md), before inspecting any outcomes on paid information. This is a new randomized comparison of formats on the same 72 questions. Reusing the questions does not increase their number. The original run is excluded from every contrast. Both formats get fresh calls, with interleaved order, so that an earlier run is never used as a historical control.

## Intervention

Use the three main reviewers, the one-line challenge and Change Test exactly as supplied to the earlier studies. Each sees both formats on all 72 questions. Use the same six questions in the same order within each of the twelve blocks. Randomize the sequence of requests for model, format and prompt within block. The text, requested fields, low effort, response vocabulary and settings for a given model and instruction are identical. Change only the property order and parallel required-field order of the JSON response schema.

| Format | Order of the answer fields after the slot number |
|---|---|
| Verdict first | plan, keep, take, report, check |
| Verdict last | keep, take, report, check, plan |

The common format instruction defines the amounts and overrides any presentation directions in a skill. Include only a short public justification. Do not elicit or capture private reasoning. Verify the recorded field order in every available answer. The observable manipulation is the schema. It is impossible to infer the order of internal reasoning from the serialized output.

Each format receives 432 decisions across 72 questions, three models and two prompts. The total is 144 invocations and 864 requested answers. Use the [same host and rejection policy](signal.md) with no tools or quality retries. Report all observations even if the order in a response does not match the contract. Use missing decisions as failures, without filling in a label from the explanation.

## Scoring

The main estimate is verdict last minus verdict first in net improvements per 100 decisions, with equal weights on both prompts and all three models. Apply the same direction of change and owner tie rule as for paid information. Count a strictly better valid policy as +1, a worse, infeasible or missing policy or a change on a tie as −1, and a retained booking as zero. This is one prospective comparison. Resample twelve intact blocks with replacement 20,000 times using Python random choices, seed 732602, and report the linear 2.5th and 97.5th percentiles. The interval concerns these tasks and fixed reviewers, with no adjustment across the research program. The practical screen again requires a positive lower bound, at least five extra net improvements per 100, a drop of at most two percentage points in the improvement rate on flawed bookings and damage to at most 2% of sound bookings.

Report gains, damage, harmful moves from flawed starts, optimal strategies, exact sets of three totals and optimal strategies with all three amounts right. Count a contradiction when a valid proposed change fails to show a positive net gain using its own totals or reports a fee incompatible with its strategy. Count it even if the true strategy is beneficial. For comparison with the direct decisions, reject such contradictions and invalid responses by keeping the booking. Report the beneficial changes and harms this rule removes, and the harms it misses. Show correct choices gained and lost relative to the other format. Show results for each prompt, model, correct action and block. Treat all these breakdowns and the control using reported totals as descriptive. A reporting error can arise even if the strategy is right. Do not attribute a difference to a change in hidden reasoning or assume it transfers to free-form conversation.
