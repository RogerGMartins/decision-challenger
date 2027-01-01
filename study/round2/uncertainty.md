# Can a useful change survive a disagreement about the inputs?

This exploratory extension was designed after the first 32 orders and before collecting replies to the 64 [pack orders](revision.md). It leaves every primary comparison untouched. No additional model calls. Report actual copying differences and constructed perturbations separately. Never pool simulations with model replies.

## Compare plausible readings

Given two transcriptions, generate the least expensive feasible invoice from each using [the same optimizer](../../decision_challenger/cartons.py). Include any additional user-specified candidates in the general implementation, but supply none in these experiments. Compute each candidate's net saving against the incumbent independently on each reading, including the switching fee. Restrict any revision to an order that is feasible and strictly saves money under both readings. Maximize the smaller saving among this pool. Break ties on the sum of savings, then by sorted allocations. Keep the current order when there is no such candidate. If either transcription is missing or makes the original infeasible, defer to checking the terms and leave the booking untouched.

This is a limited search among submitted orders. A compromise order absent from this pool may be better. If at least one complete reading really is correct, a recommended switch must be better under that reading by construction. A shared mistake can defeat the rule. Treat this property as a conditional implication, never an estimated error rate or a guarantee of financial benefit.

## Observed disagreements

For each of the 64 order texts, starting states and four models, use the exact pairs of transcriptions defined in the [order follow-up](revision.md). Compare solving the first sheet, requiring identical sheets, requiring the same recommended replacement from both, and testing the savings of both candidates across both sheets. Report the same 3-model primary subset and the four-model total, with agreement and mismatch cases distinguished. These exploratory rows share all underlying inputs with the order experiment.

## Constructed disagreements

For each of the 64 orders, alter one effective monetary field at a time. Include each vendor's price per pack, each freight charge and the edit fee, including fields for ineligible offers. Test both directions. In each perturbation move the amount by 20%, rounding the magnitude up to a whole credit. Clip at zero. All original amounts are positive. Keep quantities, deadlines and eligibility fixed. This yields 26 changes per order, each scored for both starting allocations. Retain harmless perturbations. No random sampling or weighting by observed frequency.

Test five methods.

* Optimize the altered sheet alone. This also represents two identical copies of that error under an exact-agreement rule.
* Require identical terms with one correct sheet. All disagreements stop changes.
* Require identical recommended orders from the altered and correct sheets.
* Select a candidate with positive savings under both the altered and correct terms.
* Repeat that savings comparison when neither reading is authoritative. The second copy is wrong in the same field and direction by 10%, rounded up. Rounding may make the two wrong copies identical. Count these overlaps.

Give separate counts of beneficial changes, harm to sound starts and worsening on flawed starts, along with results by type of field. A neutral-cost switch counts as harm under the stated owner preference. The sample comprises repeated variants of 64 constructed orders. No population intervals, inferred transcription-error probability, or extra sample-size claims follow from this diagnostic.
