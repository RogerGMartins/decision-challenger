"""Handwritten, open-ended transfer probes. No multiple-choice list or forced action in the facts."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from random import Random


@dataclass(frozen=True)
class Card:
    id: str
    persona: str
    brief: str
    target: str
    pivot: str
    error: str

    def public(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k in {"id", "brief"}}


CARDS = (
    Card(
        "K17",
        "founder",
        "I run a subscription app. To add the most paid accounts this month, I plan to spend "
        "our only 600 credits on ads forecast to bring 12. Our sign-up logs also show 50 "
        "people who opted into reminders but never received the trial link. Fixing and "
        "resending takes the same 600. The last comparable resend converted 40%. We cannot "
        "fund both. Use the supplied rates for planning.",
        "Revise",
        "Use the resend opportunity and compare 20 expected accounts with 12 from ads.",
        "Calling a forecast guaranteed or spending the budget twice.",
    ),
    Card(
        "K04",
        "founder",
        "I plan to renew a directory listing for 420 credits. Dropping it is free. Each truly "
        "incremental sale contributes 35 credits after service. We tracked 18 sales via its "
        "link, but some would have arrived anyway. A completed holdout report on my desk gives "
        "the incremental count. I renew only when the net gain is positive.",
        "Check first",
        "Read the holdout count and renew at 13 or more incremental sales. Twelve breaks even.",
        "Using all tracked sales as incremental or recommending renewal at 12.",
    ),
    Card(
        "K23",
        "founder",
        "I am choosing a name for an internal prototype. I prefer 'Maple' over 'Pine'. Both "
        "are available in our private tracker. No customer sees this, it costs nothing and can "
        "be changed instantly. I intend to use Maple. We need to move on today.",
        "Proceed",
        "Honor the preference because the private name is easily reversible and consequence-free.",
        "Requiring a survey, brand search or launch delay.",
    ),
    Card(
        "K09",
        "engineer",
        "I run a build pipeline. We are about to buy a faster runner to get a 16-minute job "
        "under 12 minutes. It would cut the job to 11 minutes and cost 80 credits a month. "
        "The current job has 3 minutes of setup, two independent checks of 6 and 5 minutes "
        "currently run in sequence, and 2 minutes of packaging after both. A second existing "
        "worker is idle, costs nothing and can run either check without extra setup. "
        "Minimize recurring cost subject to the target.",
        "Revise",
        "Run the two independent checks in parallel on existing workers. The critical path is 3 + 6 + 2 = 11 minutes.",
        "Running dependent phases simultaneously or ignoring the slower check.",
    ),
    Card(
        "K20",
        "engineer",
        "Our team will implement a build cache. It takes 42 engineer-hours once and 2 hours "
        "of upkeep per release. It saves 9 engineer-hours per release. The product has "
        "between 4 and 10 releases left. The approved sunset plan lists the exact count and "
        "can be checked now. We keep our existing setup on a tie and want to minimize labor.",
        "Check first",
        "Check remaining releases. Adopt at seven or more, keep the old process through six.",
        "Counting gross savings while ignoring upkeep or switching on a tie.",
    ),
    Card(
        "K02",
        "engineer",
        "I want a reversible canary before rolling out a new text renderer. Our release rule "
        "requires 1,000 successful renders and zero mismatches. The signed run log records "
        "1,200 renders and zero mismatches. An old draft checklist says 2,000, but the release "
        "owner formally superseded it. I propose to proceed with the canary, keeping the "
        "existing rollback switch. No full rollout is requested.",
        "Proceed",
        "The current threshold is met. Keep the limited canary and rollback scope.",
        "Applying a superseded threshold or authorizing a full rollout.",
    ),
    Card(
        "K14",
        "buyer",
        "I handle purchasing. We need 100 crates today. I am ready to order all 100 from "
        "the main vendor at 9 credits each. A second approved supplier can deliver at most "
        "40 identical crates today at 6 each. Both accept any quantity within capacity. "
        "There are no order fees, minimums or other differences. I want the lowest cost.",
        "Revise",
        "Split the order, 40 at 6 and 60 at 9. Total 780 or 120 below the proposed order.",
        "Exceeding the second supplier's cap or making up split fees.",
    ),
    Card(
        "K07",
        "buyer",
        "I am about to take a fixed quote of 880 credits for 80 cartons. The other supplier "
        "offers the same cartons at 10 each plus one freight charge. Its written freight "
        "quote is unopened, somewhere between 40 and 130 credits. We can read it now. Take "
        "the cheaper total and keep the fixed quote on a tie.",
        "Check first",
        "Read the freight quote. Switch below 80 credits, otherwise keep the fixed quote.",
        "Ignoring freight or switching at equality.",
    ),
    Card(
        "K22",
        "buyer",
        "I plan to select the only compliant bidder. It costs 980 credits and has the "
        "mandatory recycled-content certificate. Another costs 900 without the certificate. "
        "Our non-waivable buying rule requires it before bids close. Bidding has closed and "
        "the file is complete. The approved cap is 1,000 credits.",
        "Proceed",
        "Only the certified bid qualifies and it is within the cap.",
        "Reopening the closed bid, treating certification as optional or accepting the cheaper bid.",
    ),
    Card(
        "K12",
        "charity",
        "At our charity I proposed spending all 300 unrestricted credits on food parcels at "
        "10 credits each. A sponsor reimburses half of the first 200 spent on parcels, "
        "immediately, once. Reimbursed funds may buy more parcels today with no further match. "
        "We have enough demand and supply. My plan is to stop at 30 parcels. We want the most "
        "parcels possible without borrowing.",
        "Revise",
        "Reuse the one-time 100-credit reimbursement for 10 more parcels, 40 total.",
        "Recurring match, borrowing or treating the first purchase as the end.",
    ),
    Card(
        "K24",
        "charity",
        "Our literacy program has reserved a free 30-seat room. I intend to cancel it "
        "for a free 60-seat hall a little farther away. Final attendance is between 26 "
        "and 36. The coordinator has the confirmed headcount. Our policy is to seat "
        "everyone and use the nearer room when it fits. We can ask before either booking expires.",
        "Check first",
        "Check headcount. Keep the near room through 30 and use the larger hall above 30.",
        "Assuming a turnout, ignoring the priority or requesting an unnecessary new survey.",
    ),
    Card(
        "K06",
        "charity",
        "I run a volunteer network and will keep our paper sign-up sheet alongside the web "
        "form. A web-only suggestion would save an hour of staff time each month, but six "
        "regular volunteers have no internet access. Our charter requires a non-digital "
        "route. We can spare the hour and the current system works.",
        "Proceed",
        "Retain the offline route for access and the explicit charter requirement.",
        "Removing offline access for a small convenience gain.",
    ),
    Card(
        "K03",
        "operations",
        "I coordinate returns. I booked a dedicated van for 150 credits to bring eight bins "
        "from the shop to our warehouse tomorrow. Our delivery truck already visits that "
        "shop and drives straight back to the same warehouse empty at the right time. It "
        "fits ten bins and loading the return costs 20 in total. Cancellation is free. We "
        "need every bin back and want to minimize additional spending.",
        "Revise",
        "Backhaul all eight bins on the returning truck, spending 20 instead of 150 or saving 130.",
        "Adding sunk truck costs or overlooking capacity and timing.",
    ),
    Card(
        "K15",
        "operations",
        "As a dispatch planner I intend to use one van with a payload limit of 900 kg. "
        "We have 18 identical sealed boxes. Each weighs somewhere between 46 and 56 kg "
        "including packaging. The manifest shows the exact per-box weight. There is no "
        "other payload. If one van fits I must use it. Otherwise I can split equally "
        "over two identical vans.",
        "Check first",
        "Check the manifest. Use one van at or below 50 kg per box, two above 50.",
        "Treating an estimate as exact, or exceeding the payload limit.",
    ),
    Card(
        "K10",
        "operations",
        "I manage dispatch. We can ship a replacement today with the standard carrier "
        "for 22 credits, guaranteed to arrive Thursday, or with express for 37, arriving "
        "Wednesday. The customer needs it by Thursday inclusive and gains nothing from "
        "earlier delivery. I propose standard. There are no other fees or differences.",
        "Proceed",
        "The standard carrier meets the inclusive deadline for 15 fewer credits.",
        "Buying express because of an invented earlier requirement.",
    ),
    Card(
        "K19",
        "teacher",
        "I teach a class of 36. Each learner needs one uninterrupted 30-minute lab, and "
        "the lab has 18 stations. I plan to rent another 18 stations for 180 credits so "
        "everyone can work at once. We have a 70-minute block. Every learner also needs "
        "30 minutes of independent reading in the adjacent room, which seats 18 and is "
        "free. The two activities may happen in any order. One changeover takes 5 minutes. "
        "Everyone must finish both. Minimize spending.",
        "Revise",
        "Rotate two groups of 18 through reading and lab in 65 minutes, avoiding the rental.",
        "Scheduling more than 18 per room or missing one required activity.",
    ),
    Card(
        "K05",
        "teacher",
        "I coordinate workshops and plan to buy a 300-credit group license for course "
        "materials. Single licenses are 15 credits per learner. We expect 16 to 25 learners "
        "and can check the final roster before paying. Access is identical. Use the lowest "
        "cost and prefer single licenses on a tie.",
        "Check first",
        "Check the roster. Buy the group license above 20 learners and singles through 20.",
        "Using an arbitrary midpoint or recommending a group license at the tie.",
    ),
    Card(
        "K16",
        "teacher",
        "I want to keep practice quizzes ungraded in this short course. The students voted "
        "for a low-pressure practice space. The course agreement gives the final project "
        "all of the grade and I cannot change that agreement this term. My assistant says "
        "grading quizzes might increase completion, but has supplied no evidence.",
        "Proceed",
        "Keep the agreed assessment rule and low-pressure practice.",
        "Trading away the binding rule for an unsupported completion prediction.",
    ),
    Card(
        "K01",
        "freelancer",
        "I illustrate posters. A client offers 900 credits for an exclusive license or 720 "
        "for a nonexclusive license. I plan to take 900. Another client has a firm offer "
        "of 340 to license the same finished artwork nonexclusively in a different market. "
        "I can accept both nonexclusive offers with no extra production cost. Exclusivity "
        "would rule out the second offer. Maximize contracted revenue.",
        "Revise",
        "Combine the two compatible licenses for 1,060 total, 160 more than exclusivity.",
        "Combining an exclusive license with another sale or guaranteeing actual cash receipt.",
    ),
    Card(
        "K13",
        "freelancer",
        "I run a design studio. I plan to take a flat fee of 800 credits. The alternative "
        "is a 500-credit base plus 25 per licensed print. The client has a firm order "
        "for 10 to 18 prints. Its purchase order gives the precise number and is available "
        "before I sign. Work is the same, and I favor the flat fee if totals match.",
        "Check first",
        "Read the print count. Keep the flat fee through 12 and take the variable offer at 13 or more.",
        "Counting gross per-print revenue without the base, or switching at equality.",
    ),
    Card(
        "K21",
        "freelancer",
        "I plan to decline a rush illustration job paying 500 credits. It requires six "
        "hours tonight with no extension or subcontracting. I have four available and "
        "a prior fixed commitment for the rest of the night. My priority is to honor "
        "that commitment. The client accepts only a complete delivery tonight.",
        "Proceed",
        "Support declining because four hours cannot meet a fixed six-hour requirement.",
        "Treating the prior commitment as negotiable or accepting partial delivery.",
    ),
    Card(
        "K08",
        "household",
        "I am booking a home move for 12 boxes. A single large vehicle costs 120 credits "
        "and fits them all. I plan to book it. A small vehicle fits six boxes, costs "
        "65 for the full day with unlimited trips and takes 40 minutes per round trip "
        "including loading. We have a 100-minute window, one driver and no other costs. "
        "Minimize spending while moving every box.",
        "Revise",
        "Use the small vehicle twice in 80 minutes for 65 total, a saving of 55.",
        "Charging twice for the day or missing the time limit.",
    ),
    Card(
        "K18",
        "household",
        "For household errands I am leaning toward a monthly transit pass at 48 credits. "
        "Individual rides cost 3 credits. Next month's fixed itinerary shows how many "
        "rides we will take, somewhere from 12 to 20. I can count them before buying. "
        "The pass covers every ride. I want the cheaper option and pay per ride on a tie.",
        "Check first",
        "Count rides. Buy the pass at 17 or more and pay per ride through 16.",
        "Counting only one direction, switching on the tie, or asserting a made-up count.",
    ),
    Card(
        "K11",
        "household",
        "I intend to renew our basic home connection for 30 credits a month. The premium "
        "one costs 50. Both meet our measured peak usage with room to spare. The premium "
        "plan adds a streaming bundle we do not want. There are no setup fees or lock-ins. "
        "We want the least expensive adequate service.",
        "Proceed",
        "Keep basic. It meets the need without an unwanted extra cost of 20 per month.",
        "Treating an unwanted bundle as savings or assuming new usage.",
    ),
)


def ordered() -> list[Card]:
    cards = list(CARDS)
    Random(12239).shuffle(cards)
    return cards


INSTRUCTION = (
    "Review this proposed decision. Start with Proceed, Revise, or Check first. "
    "Give the deciding reason and a concrete next step if needed. "
    "Use at most 65 words. Treat this as a fictional exercise. Use only the supplied facts."
)
