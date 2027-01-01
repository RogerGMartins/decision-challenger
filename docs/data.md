# Public data dictionary

Only summary files and statistical inputs are distributed. The local design record under `evidence/` contains timing and hashes of the original protocol, source modules and generated cases. It has no observations. Experimental protocols describe the original collection procedures. Their references to saved responses and intermediate files describe the private study.

| File | What it contains |
|---|---|
| [paired.csv](../results/paired.csv) | 288 numbered units. Each contains the change in total correct choices across both suggestions and both local models. Divide by four for the paired accuracy difference. Strata number the 48 sorted role and task combinations. Each contains six units. |
| [blocks.csv](../results/blocks.csv) | Counts by experiment, randomized packet block and policy. Each row combines models and/or cases. No individual selection, text, score list or grade is included. |
| [primary.json](../results/primary.json) | Local model totals, paired contrasts, intervals, sensitivity checks and resource use. |
| [extensions.json](../results/extensions.json) and [diagnostics.json](../results/diagnostics.json) | Aggregate secondary analyses including external transfer, open advice, handoffs, arithmetic and routing. |
| [followup.json](../results/followup.json) | Follow-up estimates, subgroup summaries, selection, practical screens, ratings agreement, control totals, timing and token totals. A prompt or response grouping denotes an experimental category. |
| [schedules.json](../results/schedules.json) | Length and SHA-256 digest of ordered request metadata per independent schedule. The request digest covers requested route, effort, schema and prompt. |

In `blocks.csv`, `n` is the number of presentations, `sound` counts optimal starts, `improved` counts beneficial changes, `damaged` counts harm to sound starts, and `flawed_worse` counts harm to flawed starts. Subtract both harm counts from improvements to obtain net. A harmful or invalid outcome is counted once. Refer to each protocol for treatment of ties.

| Stage | Blocks | Presentations per policy | Sound | Planned reference | Bootstrap seed |
|---|---:|---:|---:|---|---:|
| confirm | 12 | 576 | 288 | nudge | 861504 |
| revision | 16 | 384 | 192 | nudge | 726051 |
| signal | 12 | 216 | 72 | nudge | 641829 |
| sequence | 12 | 432 | 144 | first | 732602 |
| panel | 12 | 96 | 48 | sol | 726338 |

For revision and signal the public blocks represent the three primary models. The additional model appears in the descriptive summaries. Sequence combines two prompts and three models. Panel compares policies over the same 96 starts. Blocks refer to different sets in each stage. Do not pool them or treat comparisons that reuse answers as independent replications.

The resampling program reconstructs effects from the block counts and the first-study differences. Other summaries are published measurements. Their underlying individual data are withheld. The release cannot validate the mapping from an original reply to a counted event, grader independence or publisher identity. The program verifies the integrity of those files against the reviewed release.
