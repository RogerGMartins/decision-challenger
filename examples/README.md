# Fictional inputs

Run these from the project root. No server is needed for any command here.

```sh
python -m decision_challenger check examples/record-check.json
python -m decision_challenger assess examples/supplier.json --preview
python -m decision_challenger consult examples/brief.txt --fictional --preview
python -m decision_challenger journal examples/outcomes.jsonl
python -m decision_challenger.quotes examples/labels-quotes.json
python -m decision_challenger.quotes examples/studio-quotes.json
python -m decision_challenger.plan_review examples/brief.txt --fictional
python -m decision_challenger.plan_review examples/brief.txt --fictional --method change-test
python -m decision_challenger.portfolio examples/portfolio.json
python -m decision_challenger.cartons examples/cartons.json
python -m decision_challenger.robust examples/robust.json
python -m decision_challenger.signals examples/signal.json
```

## Four ways to check a change

* The [project selection](portfolio.json) compares AB, worth 16 points, with three suggested alternatives. BD is forbidden and over budget. AE is over budget. CD fits and receives a five-point bonus for a total of 20. The checker only examines those submissions.
* In the [packing example](cartons.json), four packs from A cost 64. Three from B cost 54. The fee of 10 makes changing a tie, so keep A. C would arrive late. Reduce the fee to 9 to make the switch worthwhile. Add a `"candidate"` allocation alongside `"current"` to check a specific change without searching.
* In [two conflicting readings](robust.json), changing to B would save eight credits on the first reading and cost seven more on the second. Two packs from C cost 52 before a fee of five and save seven under either reading. The rule assumes at least one complete set of terms is right. It compares the invoice minimizer from each sheet plus any user-supplied `"alternatives"`. An unlisted compromise could still be better.

* In the [paid signal example](signal.json), a free immediate choice produces 55 points. Paying three points for the report, choosing B on X and C on Y yields 64.5 expected points after fees. Paying 13 for the same report would make keeping the booking preferable.

The two `plan_review` commands produce text for a model. They never contact a model.

## First study examples

* **Record check.** Without the read, B averages 118. With a perfect read, choose A in the first state and B in the second for a mean of 123 before the fee. Pay 1 to gain 4 net. At a fee of 5 the rule skips the check. Probabilities must describe the same exhaustive states for both options.
* **Supplier.** B is late. A costs 480 and C costs 440. The model may err, so verify the deciding fact. The preview exposes the two initial messages. The second omits the recommendation. Keep advocacy out of the objective and options or it can still bias the reviewer.
* **Studio.** Split the run, 140 in-house and 60 nearby. That costs 260, a saving of 120 relative to the quoted rush job. This example was written for illustration. It is outside the experiment.

* **Journal.** One of the two adopted changes has a comparison. Its observed gap is +6. Both forecasts together are +21. There are four review costs totaling 5. The gap, forecast and cost refer to different populations. They cannot be combined into an attribution or return on investment.

Use invented codes like D0001, one line per distinct case, and metrics expressed so larger is better. A positive cost is an expense in the same units. Use null when an outcome is unavailable. A comparison is an observed comparison value, never an assumed benefit. Do not include names, contact details, proprietary text or actual participant data in a release. Keep any private journal outside the repository.
