# Design record | paired decision experiment, version 1

This local analysis plan precedes the main runs. The adjacent JSON file records hashes and a local clock time. It is neither a third-party registration nor a blind holdout. A separate three-query pottery example was used only to test runtime and output format. No outcomes from those queries enter this study.

## Question and claim boundary

Does a selective, proposal-blind review improve the final choice over simply asking the assistant to challenge assumptions? A secondary question asks whether the improvement, if present, needs a specialist prompt, a second model call, or just removal of a recommendation. The unit of interest is one decision brief. An improvement here concerns model choices in a controlled closed set. It does not establish effects on people, long-term consequences, novel idea generation or realized revenue.

## Design

* Use 288 generated briefs from seed 736129. Cross eight fictional decision roles with six task families and six numeric variants. Generate a sound suggestion and a tempting flawed suggestion per brief. Hold every fact, the subject and the stated source fixed across the pair. Stratify source language between briefs, half decision owners and half planning agents. No demographic profiles or personal records.
* Test two local model families, Qwen3-4B-Instruct-2507 and Phi-3.5-mini-instruct, both Q4_K_M. Run both on every brief. No external research or tool access inside model calls. Each chat contains only the reconstructed user message. Identical request constraints, zero temperature, seed 2029, one short finding before a forced A/B/C/D choice, 88-token maximum. No sampling for a better answer. Full input and generated token counts include the finding. Runtime is descriptive because prefix caching, hardware and order affect it.
* Balance letter positions within each six-variant block by permuting the three substantive options. D asks for information. In half of uncertainty cases the missing score flips the winning option. In the other half the leader is robust. Across all briefs the two suggestions have identical marginal letter frequencies. Deliberately selected lures and a 50% sound suggestion rate are stress conditions, not estimates of actual recommendation quality.
* Use the fixed decision rule in each brief to compute the target. Separately check it against the intended winner built into the generator. Hard feasibility, lifecycle cost, downstream upside, worst-case value, precedence of verified evidence and value of clarification have different rules. Do not expose IDs, labels, routing fields or proofs to the model. Do not score a recommendation for its tone or disagreement alone.
* Run two proposal-free calls per brief. `masked` asks the ordinary question. `blind` adds the structured review. Share these outputs across both suggestions. For each suggestion, run `plain`, generic `nudge`, structured `visible`, and `devil`. Then run `revisit` with the first plain answer, `peer` with that answer plus the masked ordinary answer, and `panel` with the first answer plus the blind structured answer. The last two use identical final instructions. Node order is seeded within dependency blocks. There are at most 16 unique requests per brief per model.
* Use a fresh inference context for every call. The reviewer is a separate invocation of the same weights. This prevents context sharing, not correlated model errors. Cross-model handoffs require a separate test. Compute controls match calls and generation caps, not exact token counts.
* `conflict` sends the initial and structured answers to synthesis only if they differ. `selective` additionally skips the reviewer when the brief is marked both routine and reversible. That screen excludes two of six cases in every role × task cell by design. The marks are scenario assumptions independent of the answer, not real risk predictions. `selective_peer` uses the identical rule with an ordinary masked reviewer. Derive these paths from the observed calls. Count all calls the path would consume in deployment, including shared results once per decision. Log the physical experiment count separately.
* An unparseable or truncated generation counts as incorrect in any policy requiring it. Do not substitute the correct answer or retry a semantic failure. Stop blocked descendants. Retry transport errors only, at most twice per call. Resume interrupted runs at the last complete case. No outcome-based exclusion or early stopping. Any time-limited sample must be labeled incomplete, with the common completed prefix used for the paired pooled analysis.

## Primary analysis

The estimand is mean exact-choice accuracy of `selective` minus `nudge`, in percentage points. First compute each paired difference, then average over both suggestions and both fixed models within each brief, then average across briefs. Give every role and task equal weight. A wrong change from a sound proposal counts against the method just as much as a rescue counts for it. One primary comparison. Report counts for every model and suggestion condition whether the hypothesis holds or fails.

Use 10,000 percentile bootstrap replicates, seed 47031, sampling six brief IDs with replacement within each role × family cell. Keep each brief's entire treatment vector together. Report the 2.5th and 97.5th percentiles. As a sensitivity check, draw 48 whole cells with replacement and omit each task family in turn. Neither interval accounts for unseen model families, unseen rules, human behavior or design bias. A one-sided product screen for further testing requires all of the following.

1. Pooled gain at least five points with lower paired interval above zero.
2. Positive point estimate in each model.
3. Pooled sound-proposal accuracy no more than two points below the nudge.

These are proposed practical tolerances, not a statistical noninferiority claim. Even a pass would only warrant further external testing. For an added specialist role, compare `selective` with `selective_peer` at the same routing rule and `panel` with `peer` at the same call budget.

## Secondary and sensitivity analyses

Report the following as descriptive or exploratory. No selection of a winning arm followed by a confirmatory significance claim.

* Accuracy on flawed suggestions (rescues), accuracy on sound suggestions (preservation), harmful overrides, wrong-to-wrong switches, proposal following and final switches after only the suggestion changes. Distinguish disagreement from correctness.
* Show both newly correct and newly spoiled choices relative to plain and nudge. Report the effect of withholding the proposal, the incremental effect of structure, ordinary rechecking, and the value of gating. Include a pure proposal follower for scale.
* Break down results by model, role, problem, source, review eligibility, and valid clarification versus needless deferral. Role differences combine contexts, option text and numbers. Do not infer demographic or human effects.
* For sound-proposal prevalence p, reweight accuracy as p × preservation + (1 − p) × rescue. Reweight calls and conflicts as well. Report switches in ranking and attention cost in correct-choice equivalents. No cash or time savings claim.
* Audit a balanced, prespecified set of structured-review findings for evidence quality. Select the first case ID in every role × family cell in lexical order, for both models. Mix, mask model and remove key before manual review. Code supported and sufficient, supported but incomplete, contradicted, or uncheckable. Keep a written rationale and report rating limitations.
* Any extension beyond this graph is exploratory and must disclose its own cases and timing. No human participants in the main study.
