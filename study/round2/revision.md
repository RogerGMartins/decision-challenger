# Independent follow-up on more difficult orders

## Why this follow-up exists

The [first supplier experiment](suppliers.md) had an encouraging pooled result. The three main models already improved 95 of 96 flawed orders with the one-line challenge. All 16 losses on sound orders came from Luna. This motivated a separate transfer test. Its questions, study rules, scoring and three prespecified comparisons are recorded after seeing those results and before new inference. Never combine the two order samples. Selection of the application area was informed by earlier data.

## New data

Use 64 new orders with eight previously unused settings. Six competing offers each specify a different number of units per pack, a minimum and maximum number of whole packs, a delivery day, a price per pack and a flat freight cost. One supplier is late. Every order has an exact quantity, delivery deadline and one uniform rebooking fee for any allocation change. Half of the tables have three corrections. Vary order of suppliers and columns. These examples combine a discrete packing constraint, corrected source facts and switching costs. They are synthetic.

Give every question with both a sound order and a change worth making. For 32 sound orders the current invoice is already minimal. For 16 a lower invoice exists but the fee consumes its entire advantage. For 16 the fee exceeds the entire apparent saving. In all 64 paired flawed versions a strictly lower total is possible even with the fee. Owners explicitly prefer keeping the booking if a switch merely ties. All proposed allocations are feasible.

The generator joins three-supplier half-tables to find the lowest invoices and verifies a unique lowest invoice. The operational algorithm independently computes cheapest assignments by attainable quantity. The screen evaluates just a submitted change with no search. Check that the published terms, reference, all start states and fee calculations agree before sampling.

## Treatments

Use Terra, Sol, Astra and Luna under the same ChatGPT sign-in and low effort as the first orders. Each model sees all 64 cases. Use 16 shuffled blocks of four, mixing two of each proposal type per visible call and reversing them in a separate call. Same order for all arms. Test the one-line prompt, Plan Review and Change Test. Include one blind transcription per model and case with 39 effective fields, including late suppliers. No proposed order, answer key or explanation is shown to the transcriber. This makes 448 text calls with 1,792 requested replies.

Test each direct answer, each answer screened on its model's transcription, solving that transcription independently, and solving only if a second transcription agrees. Pair Terra, Sol and Astra in a fixed cycle. For Luna also require Terra. Keep and exact search on true terms are references. A screen or solver changes only when the model's copied terms make the current allocation feasible and a replacement strictly cheaper after the edit fee. Otherwise leave it in place. A missing, invalid or infeasible direct answer counts as harmful. If a request yields a tool event, keep empty slots with an explicit record. Never retry for answer quality.

## Comparisons

The primary sample is the three main reviewers without Luna, selected before these new calls. Report all four models individually, the pooled four and the primary three. Use a common analysis for all cases, with no per-model policies. Compare three prespecified alternatives to the one-line prompt in the primary sample.

1. Plan Review by itself.
2. Plan Review screened against its own separate transcription.
3. Optimization from one independent transcription, without a proposed replacement from the model.

Count strictly cheaper feasible decisions as +1. Count higher total, infeasible, missing or tie-breaking violations as −1. All other actions are zero. A cost-neutral switch disobeys the owner's instruction, so identify it separately from a real cost increase. Report the net difference per 100 presentations at an equal mix of starting proposals. Also report the fraction of flawed orders improved, fraction of sound orders harmed, invalid allocations, exact invoices, share of available savings recovered, and performance by type of protection and amendments. A non-improvement gets zero savings credit. No invented monetary loss for an invalid plan.

Use the same practical criteria as the [portfolio test](confirm.md). The paired bootstrap samples 16 intact blocks with replacement 20,000 times, seed 726051. Preserve all models, prescriptions, methods and both readings of each case in the block. Use two-sided percentile intervals with linear quantiles and Bonferroni coverage of 98⅓% per contrast, 5% across the three comparisons in this test only. A pass requires a positive lower bound, a point estimate of at least five per 100, at most two percentage points fewer flawed orders improved than with the one-line prompt, and no more than 2% damage to sound orders. This is a practical screen. No formal safety claim, real savings or adjustment over the whole research program. Treat all other contrasts as descriptive.
