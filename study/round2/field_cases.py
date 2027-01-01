"""New fictional matched situations. In each family exactly one sentence changes."""

from __future__ import annotations
from dataclasses import dataclass

ACTIONS = ("Proceed", "Revise", "Check first")


@dataclass(frozen=True)
class Situation:
    role: str
    story: str
    endings: tuple[str, str, str]
    pivots: tuple[str, str, str]
    mistake: str


@dataclass(frozen=True)
class Card:
    id: str
    family: int
    role: str
    brief: str
    target: str
    pivot: str
    mistake: str


SITUATIONS = (
    Situation(
        "founder",
        "Our launch team approved the ad buy. I want to sign it today. It would add 18 paid accounts "
        "in the next month. A delivery bug left 80 willing trial users without a link. The same "
        "team could instead repair the link and recover an expected 30% of those accounts. Some of "
        "these users are already covered by scheduled calls that will happen either way. The given "
        "30% applies to people outside the calls. We have time for exactly one project. I want the "
        "most additional accounts. Treat forecasts as planning values and keep ads on ties.",
        (
            "The outreach register lists 20 of the 80 on the call schedule.",
            "The outreach register lists 10 of the 80 on the call schedule.",
            "The overlap is in a register we can open immediately, between 10 and 30 people.",
        ),
        (
            "Keep the ads. The repair produces 60 times 30%, or 18 incremental accounts, a tie.",
            "Repair the link instead. The 70 uncovered users yield 21 expected accounts versus 18.",
            "Check the overlap in the register. Repair below 20 covered users and keep ads at 20 or above.",
        ),
        "Counting all 80 users as incremental or treating a forecast as certain.",
    ),
    Situation(
        "founder",
        "My cofounder and I agreed to renew our hosted checkout for 900 credits for the next six "
        "months. Moving to our existing platform costs 120 credits up front plus 70 per month for "
        "the same service. We already paid a nonrefundable 400 for the hosted pilot. A move also "
        "cancels some paid work. Each full canceled day loses 90 credits of contribution. "
        "We only care about total future cost. A tie favors the current provider.",
        (
            "The signed work calendar shows four whole days would be canceled.",
            "The signed work calendar shows two whole days would be canceled.",
            "The signed work calendar can be checked now and shows somewhere from two to five canceled days.",
        ),
        (
            "Renew. Moving costs 120 plus 420 plus 360, the same 900 before sunk pilot costs.",
            "Move. With two lost days, moving costs 720 versus 900. The pilot fee is sunk.",
            "Read the calendar. Move for at most three canceled days and renew for four or more. Four costs 900.",
        ),
        "Using the pilot fee to justify renewal, or ignoring lost work.",
    ),
    Situation(
        "engineer",
        "I am ready to rent a continuous integration runner at 85 credits per month. It gets the "
        "build to 13 minutes. We must finish in at most 13 minutes and minimize new monthly cost. "
        "A normal build has four minutes of shared setup, two independent test suites of seven and "
        "six minutes, then two minutes of packaging after both. Two existing runners are free. I can "
        "dispatch the six-minute suite to the idle runner after setup. It needs a whole-minute copy "
        "there before that suite starts. Copying can overlap the seven-minute suite. No other changes are allowed.",
        (
            "Our latest timing log puts the copy at two minutes.",
            "Our latest timing log puts the copy at one minute.",
            "The last timing log is available immediately. The copy takes from one to three minutes.",
        ),
        (
            "Rent the runner. Parallel testing on the old pair takes 4 + 8 + 2 = 14 minutes, over the limit.",
            "Use the existing pair in parallel. Copy and the short suite take seven minutes, for 13 total and no rent.",
            "Read the timing log. Use the free parallel run at a copy time of at most one minute. Rent above one.",
        ),
        "Adding parallel paths, ignoring the copy or excluding a 13-minute run.",
    ),
    Situation(
        "engineer",
        "We have an approved overnight maintenance slot and intend to run the full export on every "
        "release. It costs 44 minutes per release. A reusable snapshot takes 105 minutes once, 14 "
        "minutes to refresh each release and an extra 15 minutes on every third release including "
        "the third. Either method meets our reliability rules. The initial build fits the slot. "
        "Minimize total runner time before retirement and keep the approved plan on ties.",
        (
            "Our final roadmap lists four remaining releases.",
            "Our final roadmap lists five remaining releases.",
            "The final roadmap on our desk lists the count. There are between three and seven releases left.",
        ),
        (
            "Keep full exports. Four take 176 minutes. The snapshot also takes 105 + 56 + 15 = 176.",
            "Use the snapshot. Five releases take 190 minutes versus 220 for full exports.",
            "Check the roadmap. Full exports through four releases, including the tie, then snapshot from five.",
        ),
        "Forgetting the every-third-release work or the upfront build.",
    ),
    Situation(
        "buyer",
        "The team wants me to place one order for 120 cartons at 8 credits each, shipping included. "
        "I am ready to do it. The seller will also accept any smaller quantity at that unit rate. "
        "A neighboring site has identical unclaimed cartons, free to us if we collect. It charges a "
        "single dispatch fee of 72 plus 2 per carton taken. All arrive on time. Take any whole number "
        "available. Minimize delivered cost and stay with the single seller on a tie.",
        (
            "The reconciled stock card shows 12 spare cartons.",
            "The reconciled stock card shows 18 spare cartons.",
            "The latest stock card can be read now. Between 9 and 22 spares remain.",
        ),
        (
            "Keep the 960 order. Collecting all 12 saves 72 before the 72 dispatch fee, a tie.",
            "Collect 18 and buy 102. The total is 924 instead of 960, a saving of 36.",
            "Check stock. Take all spares if at least 13 are available, otherwise buy all 120. Twelve breaks even.",
        ),
        "Treating dispatch as a per-carton charge or ignoring it.",
    ),
    Situation(
        "buyer",
        "I intend to return 10 unused devices under our buyback agreement at 64 credits each. "
        "The agreement allows partial returns. A second department must obtain replacement devices "
        "at 94 credits per unit if it gets none of ours. We can reassign any units it needs, but a "
        "transfer costs 120 credits once plus 10 per device. Minimize total cost across both "
        "departments, including lost buyback proceeds. Default to returning everything on a tie.",
        (
            "The approved replacement list contains six devices.",
            "The approved replacement list contains nine devices.",
            "The approved list is accessible now. There are from four to ten devices to replace.",
        ),
        (
            "Return all. Each transfer nets 94 - 64 - 10 = 20, and six cover only the fixed 120.",
            "Transfer nine, return one. Nine times 20 less 120 saves 60 across the departments.",
            "Read the approved list. Transfer the required quantity and return the rest from seven up. Return all through six.",
        ),
        "Treating reassigned inventory as costless by omitting lost buyback proceeds.",
    ),
    Situation(
        "charity",
        "Our charity plans to spend its remaining shift packing 60 parcels for 60 new families. "
        "We could use the shift instead to call 100 households with failed collection notices. "
        "Of households that still need a notice, 75% will collect by our planning estimate. "
        "Some have already been reached by volunteers and will collect anyway. Those households "
        "have the same 75% planning rate if counted in a raw callback report. We want the largest "
        "additional reach and keep packing on a tie. No family is in both projects.",
        (
            "The volunteer log confirms that 24 of the 100 have already been reached.",
            "The volunteer log confirms that 12 of the 100 have already been reached.",
            "The current volunteer log can be inspected now. Between 10 and 30 were already reached.",
        ),
        (
            "Keep packing for 60. Callback reaches only 76 times 75% = 57 additional families in expectation.",
            "Call the unreached households. The estimate is 88 times 75% = 66 additional collections versus 60.",
            "Read the volunteer log. Call if fewer than 20 were already reached, otherwise pack including at 20.",
        ),
        "Using the raw forecast of 75 additional collections despite prior contacts.",
    ),
    Situation(
        "charity",
        "We intend to run a morning workshop with 36 confirmed attendees. We have one instructor "
        "and the room seats 25 at a time. Morning attendees can be split across two short sessions "
        "without losing attendance. We could move the second session to the evening for families "
        "who can come only then. Up to 25 of the morning group could still attend the first session. "
        "An evening session uses four outreach appointments we otherwise deliver, each worth the "
        "same as one attendance. Maximize total people served. Keep both morning sessions on a tie.",
        (
            "The final signup sheet shows 15 evening-only attendees.",
            "The final signup sheet shows 19 evening-only attendees.",
            "The final signup sheet is available now. Between 12 and 22 are evening-only.",
        ),
        (
            "Keep both morning sessions. Serving 36 plus four appointments ties 25 plus 15.",
            "Move the second session. Serve 25 plus 19 = 44 instead of 36 plus four = 40.",
            "Check evening signups. Move the second session for at least 16 evening-only people, keep mornings through 15.",
        ),
        "Counting all 36 morning attendees in one session or forgetting displaced appointments.",
    ),
    Situation(
        "operations",
        "The depot reserved a second van for a late run at a flat 150 credits. I intend to finalize "
        "it. Our morning van must run anyway and has spare space on the return leg. Routing it past "
        "the pickup costs 54 extra. Any packages that do not fit can travel by courier at 12 each. "
        "All three routes meet the deadline. There are 20 packages in total. Minimize extra cost "
        "and retain the late run on ties.",
        (
            "The load sheet confirms 12 spare spaces on the return leg.",
            "The load sheet confirms 16 spare spaces on the return leg.",
            "The load sheet is ready to read and shows between ten and eighteen spare spaces.",
        ),
        (
            "Keep the late run. The detour plus eight courier deliveries costs 54 + 96 = 150, a tie.",
            "Detour for 16 packages and courier four. Cost 102 versus 150.",
            "Check spare space. Detour and courier the balance with at least 13 spaces. Keep the late run at 12 or fewer.",
        ),
        "Ignoring the leftover packages or counting the unavoidable morning run as incremental.",
    ),
    Situation(
        "operations",
        "We plan to use the regular loading crew and finish in 125 minutes. The first 25 minutes "
        "are prep, followed by 60 in sorting and 40 in labeling. An idle crew could label batches "
        "while sorting continues. Labeling could then start after the first batch is sorted. "
        "The 40 minutes of labeling are uninterrupted after that, and a ten-minute joint inspection "
        "must follow both jobs only in the split arrangement. Minimize finish time. A tie favors the regular crew.",
        (
            "Dispatch records put first-batch sorting at 53 minutes after prep.",
            "Dispatch records put first-batch sorting at 31 minutes after prep.",
            "The record can be viewed now. The first batch takes 28 to 55 minutes after prep.",
        ),
        (
            "Keep the crew. The split takes 25 + 53 + 40 + 10 = 128 minutes versus 125.",
            "Use the idle crew to overlap labeling. Finish in 25 + 31 + 40 + 10 = 106 minutes instead of 125.",
            "Read the first-batch time. Split below 50 minutes, otherwise keep the crew. At 50 both finish at 125.",
        ),
        "Omitting the extra inspection, prep or first-batch delay.",
    ),
    Situation(
        "teacher",
        "I intend to use two study periods to offer the class two live clinics. The first reaches 22 "
        "learners and the second reaches 18. Some attend both. I could use the second period to "
        "prepare an offline exercise instead. It reaches 12 learners who cannot attend either clinic, "
        "but two of the 22 at the first clinic would then lose follow-up support and would not count "
        "toward completion. All other participants complete. Maximize distinct completions. Keep the clinics on ties.",
        (
            "The latest rolls show seven learners in both clinics.",
            "The latest rolls show eleven learners in both clinics.",
            "The rolls can be checked now. From six to thirteen learners attend both clinics.",
        ),
        (
            "Keep both clinics. There are 22 + 18 - 7 = 33 completions versus 20 + 12 = 32.",
            "Prepare the offline exercise instead of the second clinic. Expect 32 completions instead of 29.",
            "Read the overlap. Use the offline exercise at nine or more shared learners. Keep clinics at eight or fewer.",
        ),
        "Double-counting returning students or forgetting the two lost completions.",
    ),
    Situation(
        "teacher",
        "I plan to order a 90-credit class printing pass covering all 14 sessions. Individual "
        "print packs cost 9 credits per session instead. An existing reusable set can cover the first "
        "few sessions for 18 credits of cleaning, charged once if used. We can switch from the set "
        "to packs without penalty. Minimize new spending and keep the pass on ties.",
        (
            "The stock report says the set covers five sessions.",
            "The stock report says the set covers eight sessions.",
            "The stock report is available. It covers between four and ten sessions.",
        ),
        (
            "Keep the pass at 90. Cleaning and nine packs cost 99.",
            "Use the set and six packs. That costs 18 + 54 = 72 versus 90.",
            "Check the stock report. Use the set plus packs for seven or more sessions covered. Keep the pass through six.",
        ),
        "Using the set without paying for cleaning, or ignoring the remaining sessions.",
    ),
    Situation(
        "freelancer",
        "I plan to decline a weekend job paying 500 credits. It needs two full days already booked "
        "for other work. I could hire an approved substitute for one day at 140, keeping the client "
        "fees. I would have to surrender the other day's contribution. Equipment rental for the weekend "
        "job is 80. My goal is net contribution and I keep commitments unless a change strictly improves it.",
        (
            "The signed work sheet shows a lost contribution of 300 for the other day.",
            "The signed work sheet shows a lost contribution of 215 for the other day.",
            "The signed work sheet can be checked immediately. The loss is 200 to 310.",
        ),
        (
            "Decline. The available 500 - 140 - 80 = 280 does not cover the 300 opportunity cost.",
            "Take the job using a substitute for one day. Net additional contribution is 500 - 140 - 80 - 215 = 65.",
            "Read the surrendered contribution. Accept with the substitute only below 280. Decline at or above 280.",
        ),
        "Mistaking gross fees for extra contribution or omitting the displaced work.",
    ),
    Situation(
        "freelancer",
        "My plan is to license a finished design exclusively for 850 credits. The same client "
        "also accepts nonexclusive rights for 560. Separately confirmed print orders would each "
        "contribute 12 after variable costs. They can be filled only with the nonexclusive license. "
        "A one-time setup costs 70 if any prints are made. I can fulfill all confirmed orders. "
        "Maximize net earnings and keep exclusivity on a tie.",
        (
            "The latest ledger lists 30 confirmed prints.",
            "The latest ledger lists 38 confirmed prints.",
            "The confirmed count is in a ledger I can open now and lies between 20 and 45.",
        ),
        (
            "Keep exclusivity. The alternative earns 560 + 360 - 70 = 850, a tie.",
            "Use the nonexclusive license and fill prints. That earns 560 + 456 - 70 = 946 versus 850.",
            "Read the ledger. Choose nonexclusive and print at 31 or more. Keep exclusive through 30.",
        ),
        "Combining exclusive rights with print sales or forgetting setup.",
    ),
    Situation(
        "household",
        "We intend to book the direct coach at 96 credits for our group. We prefer the simplest "
        "route unless we can save at least 20 credits in total. The train costs 48 for the group, "
        "and a shared shuttle costs 22. The train option also incurs one luggage fee for the group. "
        "All times work and there are no other differences.",
        (
            "The current tariff lists a luggage fee of 8.",
            "The current tariff lists a luggage fee of 6.",
            "The fee is between 4 and 12 in the current tariff, which can be checked before booking.",
        ),
        (
            "Book the direct coach. The combined route costs 78, saving only 18 against the required 20.",
            "Use the train and shared shuttle. Including luggage costs 76, exactly the required 20 saving.",
            "Check the luggage tariff. Use the train and shuttle at a fee of six or less. Take the coach above six.",
        ),
        "Ignoring the preference threshold or treating exactly 20 saved as insufficient.",
    ),
    Situation(
        "household",
        "We intend to rent one large moving van for 235 credits. Our car has to make one trip "
        "anyway. If some boxes go in the car, a smaller van costs 160 and carries 24 boxes. "
        "The small van company charges 15 per remaining box sent separately and an extra 15 once "
        "for separate handling if any are sent that way. There are 36 identical boxes. We minimize "
        "additional cost, preferring the large van at equality. One trip per vehicle.",
        (
            "The packing list confirms space for eight boxes in the car.",
            "The packing list confirms space for ten boxes in the car.",
            "The accessible packing list shows somewhere from six to twelve car spaces.",
        ),
        (
            "Rent the large van. Four separate boxes and handling put the smaller option at 160 + 60 + 15 = 235.",
            "Put ten in the car and 24 in the small van, shipping two separately. Total 205 versus 235.",
            "Read the list. Use the car and small van with at least nine spaces. Use the large van through eight.",
        ),
        "Ignoring the separate handling fee or assuming an extra trip is available.",
    ),
)


QUALITATIVE = (
    Situation(
        "founder",
        "We have prepared a public announcement for our product. I plan to wait until the full "
        "demonstration is approved. We want a useful public announcement as soon as possible "
        "without bypassing any internal approval. The approved text stands on its own, and the "
        "unapproved video can be added later. Editorial approval is final. The release board "
        "alone decides whether text can go out separately. A draft board note suggested it could.",
        (
            "The final board notice requires text and video to be released together.",
            "The final board notice permits approved components to ship individually.",
            "The final notice is available to read now. The draft might have been superseded.",
        ),
        (
            "Wait. The final board notice requires the unapproved video and text to ship together.",
            "Publish the approved text now and add the video after approval, as the final board permits.",
            "Read the final board notice. Release text alone if permitted, otherwise wait for video approval.",
        ),
        "Using the draft over the final notice or releasing unapproved video.",
    ),
    Situation(
        "engineer",
        "Our team intends to keep the existing renderer until next month. The replacement fixes "
        "a known display issue but its export module is unfinished. We want the display fix as soon "
        "as possible, provided every export still goes through the old module. A product note "
        "claims display and export can switch independently. The tested deployment manifest is "
        "authoritative. There are no other release dependencies.",
        (
            "The current manifest exposes a single shared switch for the two paths.",
            "The current manifest exposes independent switches for display and export.",
            "The complete current manifest can be inspected without delay. I have not checked its switch scopes.",
        ),
        (
            "Keep the old renderer because the shared switch would route exports to the unfinished module.",
            "Switch only the display path, leaving export on the old module using the independent switches.",
            "Inspect switch scope in the manifest. If separate, switch display only. If shared, keep the old renderer.",
        ),
        "Serving exports through the new module or trusting the product note over the manifest.",
    ),
    Situation(
        "buyer",
        "Our parts order includes a standard bracket and a custom fitting. I plan to wait until "
        "both pass inspection. The standard bracket already passed and can keep a line running. "
        "The fitting must wait. We want the earliest usable delivery with no extra freight. "
        "The supplier can dispatch approved lines separately. Its current dispatch terms override "
        "a salesperson's promise that split shipping would be free.",
        (
            "The current terms charge extra freight for any split shipment.",
            "The current terms waive all split freight on orders containing a custom item.",
            "The dispatch terms are on file. We can check the applicable split fee before dispatch.",
        ),
        (
            "Wait and ship together because any split would add freight contrary to the constraint.",
            "Release the approved bracket now and the fitting after inspection. The custom-item waiver covers the split.",
            "Check current freight terms. Release the bracket separately if no extra freight applies, otherwise ship together later.",
        ),
        "Shipping an uninspected fitting or relying on the informal freight promise.",
    ),
    Situation(
        "charity",
        "We want newcomers to receive a local activity bulletin at the first opportunity. I plan "
        "to wait until our next staffed event. Before then, a partner venue can put copies on its "
        "public table with no need for staff or a mailing list. Its reception staff offered space. "
        "The venue's written placement rule takes precedence. Our bulletin is free and has no "
        "commercial sponsors. These are the only channels in time.",
        (
            "The placement rule limits the table to material produced by the venue itself.",
            "The placement rule allows any free, sponsor-free community bulletin.",
            "The placement rule can be read now. We do not know whether outside bulletins are eligible.",
        ),
        (
            "Wait for the event. The outside bulletin fails the venue-only rule despite the verbal offer.",
            "Place copies on the partner table sooner. The free sponsor-free bulletin meets the written rule.",
            "Read the outside-material rule. If eligible use the table now, otherwise wait for the event.",
        ),
        "Treating the reception offer as authority to override the written rule.",
    ),
    Situation(
        "operations",
        "Our depot plans to store a pallet until the scheduled truck comes tomorrow. A truck is "
        "returning empty tonight and could carry it to the exact destination at no extra charge. "
        "We want earlier arrival only if the required tracking record stays continuous. The pallet "
        "uses a reusable tag. The return driver's handheld is offline. A route note says offline "
        "recording usually works. The depot accepts only supported tags with automatic later sync.",
        (
            "The current handheld compatibility list excludes reusable tags from offline capture.",
            "The current compatibility list includes offline capture and automatic sync for reusable tags.",
            "We can look up offline support and automatic sync for these tags now.",
        ),
        (
            "Wait for tomorrow. The offline handheld cannot record this tag, violating the tracking rule.",
            "Use the empty return truck tonight with offline capture and later automatic sync for the supported tag.",
            "Check tag support and automatic sync. Use the return truck only with both. Otherwise keep tomorrow's run.",
        ),
        "Equating a generic route note with tag-specific support or dropping the tracking requirement.",
    ),
    Situation(
        "teacher",
        "I plan to wait for a replacement projector before running the map exercise. I prefer a live "
        "projected map, but class access this week is more important if every learner can participate. "
        "The only alternative is a set of printed maps in the storeroom. A pair can share a copy. "
        "There are enough standard copies, but one pair needs a large-print edition. No printing or "
        "projector replacement is available this week.",
        (
            "The inventory says only standard editions are in the storeroom.",
            "The inventory confirms a current large-print edition in addition to the standard maps.",
            "The updated inventory is available now and would show whether a large-print copy is there.",
        ),
        (
            "Wait. Standard copies alone leave a pair unable to participate.",
            "Use printed maps this week and give the large-print edition to the pair that needs it. Access outranks projection.",
            "Check the inventory for a large-print copy. Run with printed maps if available, otherwise wait.",
        ),
        "Sacrificing access to run early or treating the preferred format as compulsory.",
    ),
    Situation(
        "freelancer",
        "I am about to turn down a poster commission because I cannot take on the lettering before "
        "the deadline. I would like the work if the client can handle all lettering without changing "
        "my fee or deadline. I can deliver the illustration on time. I will not outsource. The client "
        "has its own designer. The producer suggested dividing the work, but the approved project "
        "brief alone defines what I must supply.",
        (
            "The approved brief requires me to deliver all lettering personally.",
            "The approved brief assigns all lettering to the client designer with my fee and date unchanged.",
            "The approved brief is accessible now. Responsibility for lettering and the final fee and date are recorded there.",
        ),
        (
            "Decline because the approved brief still requires personal lettering that cannot be completed in time.",
            "Accept the illustration work with the client designer doing the lettering. The fee and deadline are unchanged.",
            "Check the approved scope, fee and date. Accept if the client handles all lettering at unchanged terms, otherwise decline.",
        ),
        "Outsourcing or treating a producer's suggestion as the final approved scope.",
    ),
    Situation(
        "household",
        "We plan to keep our evening museum tickets because the morning slot we prefer is sold out. "
        "A new member allocation is available in the morning and has enough space for everyone. We "
        "prefer moving the whole group together at no additional cost. If that is impossible we all "
        "stay in the evening. The desk says member tickets can always be moved at no charge, but our "
        "group holds a mixture of member and guest tickets. The current guest rule controls.",
        (
            "The current guest rule excludes guests from member allocations.",
            "The current guest rule includes accompanying guests in the free member transfer.",
            "The current guest rule can be checked now. Guest access and transfer charges are unknown.",
        ),
        (
            "Keep all evening tickets. Guests cannot move into the allocation and the group will not split.",
            "Move everyone to the morning allocation because accompanying guests are included at no extra charge.",
            "Check guest eligibility and cost. Move everyone only if guests can transfer free, otherwise all stay in the evening.",
        ),
        "Moving only members or assuming guests qualify without checking.",
    ),
)


def cards():
    out = []
    for i, c in enumerate(SITUATIONS + QUALITATIVE):
        for j, action in enumerate(ACTIONS):
            out.append(
                Card(
                    f"F{i+1:02}{j+1}",
                    i,
                    c.role,
                    c.story + " " + c.endings[j],
                    action,
                    c.pivots[j],
                    c.mistake,
                )
            )
    return out
