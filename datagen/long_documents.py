"""Forty longer documents for the chunking experiment (Chapter 8).

The nine policies and guides in `texts.py` are short: the longest has 366 words and its longest section
80, so a chunk of usual size holds a whole document and there is nothing to compare. These documents have
1,000 to 3,600 words and four different shapes:

- `manual`     workshop manuals of rental gear: many short sections
- `handbook`   trip handbooks: few sections, each longer than a chunk
- `agreement`  supply agreements: numbered clauses of a few sentences
- `notes`      minutes of workshop meetings: paragraphs only, no headings

Every document hides eight facts, one of each kind of its family, and the generator records where each
fact starts and ends. Two kinds in every family are long, 87 to 109 words, and half of their wordings run over
two paragraphs: no overlap of usual size protects them. Those spans are the relevance labels: they know nothing about chunks.
Standard library only. Same seed, same documents. Nothing here changes what `texts.py` returns.
"""

import random

SEED = 2026

SUBJECTS = {
    "manual": ["Heron 14 Canoe", "Kestrel Tandem Kayak", "Pika Bike Trailer", "Boulderfield Crash Pad",
               "Snowline Snowshoes", "Tern Paddleboard", "Longhaul Gear Cart", "Switchgrass Hammock",
               "Nightjar Lantern", "Badger Cook Set"],
    "handbook": ["Lantern Creek Loop", "Three Basins Traverse", "Osprey Ridge Weekend", "Juniper Canyon Walk",
                 "Halfmoon Lake Paddle", "Old Mill Trail", "Larch Valley Circuit", "Sawtooth Meadow Trek",
                 "Quarry Rim Hike", "Winter Hut Route"],
    "agreement": ["Fernwood Textiles", "Alder Metalworks", "Brightwater Plastics", "Corran Footwear",
                  "Dunmore Down", "Eastlake Optics", "Harrow Zippers", "Ironbark Poles", "Kittiwake Foam",
                  "Marlow Packaging"],
    "notes": ["September 2025", "October 2025", "November 2025", "December 2025", "January 2026",
              "February 2026", "March 2026", "April 2026", "May 2026", "June 2026"],
}
TITLES = {"manual": "Workshop Manual: {name}", "handbook": "Trip Handbook: {name}",
          "agreement": "Supply Agreement: {name}", "notes": "Workshop Meeting Notes: {name}"}

# What a slot can hold: a list to choose from, or (from, to, step) for a number.
SLOTS = {
    "check": ["look along both sides for cracks", "pull hard on every strap", "close and open each buckle twice",
              "shake out sand and gravel", "press each seam with a thumb", "count the loose parts against the list",
              "wipe the label so that it can be read", "smell for damp"],
    "ml": (10, 90, 5), "rinse": (3, 20, 1), "hours": (6, 60, 2), "humidity": (35, 65, 5),
    "part": ["side buckle", "rubber foot", "carrying strap", "end cap", "hinge pin", "drain plug", "cord lock",
             "mesh pocket"],
    "code": (1000, 9999, 1), "shelf": (2, 15, 1), "rentals": (40, 260, 10), "years": (2, 9, 1),
    "cold": (30, 50, 2), "warm": (65, 90, 5), "way": ["flat on two padded beams", "hanging from the wall hooks",
                                                         "upright in the tall rack", "on its side, away from the door"],
    "bench": (15, 120, 5), "limit": (20, 150, 10),
    "spot": ["under the front edge", "inside the lid", "next to the left handle", "on the back of the main strap",
             "below the maker's logo"],
    "letters": ["HK", "RT", "LV", "QB", "MX", "ZD"],
    "early": ["5:45 a.m.", "6:15 a.m.", "6:40 a.m.", "7:10 a.m.", "7:30 a.m.", "8:05 a.m."],
    "late": ["12:30 p.m.", "1:15 p.m.", "1:45 p.m.", "2:20 p.m.", "2:50 p.m.", "3:10 p.m."],
    "evening": ["4:30 p.m.", "5:00 p.m.", "5:20 p.m.", "5:45 p.m."],
    "night": ["6:30 p.m.", "7:00 p.m.", "7:15 p.m.", "8:00 p.m."],
    "lot": ["the gravel lot behind the library", "the north gate of the fairground", "the old ranger station",
            "the bakery on Mill Road", "the boat ramp", "the school parking lot"],
    "place": ["Raven Saddle", "Split Rock", "the footbridge", "Beaver Flats", "the upper spring", "Cold Meadow",
              "the stone hut", "Gull Point", "Elk Bench", "the burned grove", "Sandy Bend", "Windy Notch"],
    "wait": (10, 40, 5), "guests": (6, 16, 1), "guides": (2, 4, 1), "least": (3, 5, 1), "litres": (2, 6, 1),
    "gusts": (25, 55, 5), "detour": (2, 9, 1), "ahead": (4, 21, 1), "calories": (2600, 4200, 100),
    "channel": (2, 22, 1), "every": (2, 6, 1), "taxi": (35, 140, 5),
    "net": [15, 20, 30, 45, 60, 75, 90], "discount": ["1", "1.5", "2", "2.5", "3"], "inside": (5, 12, 1),
    "units": (50, 900, 50), "extra": (40, 300, 20), "percent": ["0.5", "1", "1.5", "2", "3"], "cap": (8, 20, 1),
    "months": (6, 48, 3), "samples": (2, 12, 1), "defects": (1, 9, 1), "sorted": (5, 25, 1), "notice": (30, 180, 10),
    "raise": (2, 9, 1), "carton": (10, 60, 5), "weight": (18, 48, 2), "ending": (2, 12, 1), "stock": (15, 90, 5),
    "person": ["Nadia", "Hugo", "Tara", "Oscar", "Lena", "Marco", "Iris", "Quinn"], "dollars": (300, 4800, 100),
    "thing": ["a second truing stand", "a drying cabinet", "a heavy sewing machine", "new shelf labels",
              "a compressor", "two folding benches"],
    "count": (14, 95, 1), "missing": (2, 13, 1), "item": ["paddles", "helmets", "dry bags", "trekking poles",
                                                                "sleeping mats", "life jackets"],
    "date": (2, 27, 1), "skill": ["wheel repair", "seam sealing", "knife sharpening", "stove safety",
                                      "first aid", "zipper replacement"],
    "machine": ["heat press", "band saw", "label printer", "pressure washer", "parts washer", "bench grinder"],
    "fault": ["a worn belt", "a blown fuse", "a cracked hose", "a loose switch", "a dry bearing"],
    "old": (8, 24, 1), "new": (25, 45, 1), "visitors": (12, 60, 1), "topic": ["boot care", "winter camping",
                                                                                      "map reading", "bike packing"],
    "side": ["buyer", "seller"], "paper": ["delivery note", "order form", "price list", "test report", "packing list",
                                           "certificate of origin", "inspection record"],
    "office": ["purchasing office", "accounts department", "warehouse office", "quality team"],
    "tool": ["torque wrench", "seam roller", "long pliers", "heat gun", "soft mallet", "feeler gauge", "wire brush"],
    "corner": ["back wall", "tool cabinet", "corner shelf", "trolley", "window sill"],
    "hobby": ["ice fishing", "trail running", "rock climbing", "bird watching", "night hiking", "cave tours"],
    "keep": (14, 90, 2), "charity": ["the youth club", "the scout group", "the county shelter", "the school"],
}

# kind: (section, wordings of the fact, wordings of the question, what a comparison is about)
FACTS = {
    "manual": {
        "return_check": ("After every rental", [
            "Before it goes back on the rack, do these in order. First, {check}. Second, {check2}. Third, "
            "{check3}. Then set it up once the way a customer would, load it lightly, and listen for "
            "anything that creaks. Write the result and your initials on the rental slip, because the "
            "next person reads the slip and not your mind. Anything that fails goes on the red shelf with "
            "a note that says what you saw. It stays there until somebody from the workshop has signed it "
            "off, also on a Saturday when we run short.",
            "Four things happen at the counter while the customer is still there: {check}, {check2}, "
            "{check3}, and write the result on the rental slip. Skip none of them on a busy day, and ask "
            "the customer to sign the slip.\n\n"
            "Two more follow in the workshop on the same day. Set it up once and load it lightly, then "
            "leave it alone for ten minutes and look again. If something has moved, it goes on the red "
            "shelf with a note, and only the workshop can release it from there."],
            ["What do we have to look at when a customer brings back the {name}?",
             "Give me the steps of the return inspection for the {name}."], "return inspection"),
        "soap": ("Cleaning", [
            "Mix {ml} millilitres of neutral soap into each litre of lukewarm water and rinse within {rinse} "
            "minutes, because dried soap leaves a film.",
            "The washing water takes {ml} millilitres of neutral soap per litre. Do not let it sit for more than "
            "{rinse} minutes before you rinse."],
            ["How strong is the washing solution for the {name}?",
             "How much soap goes in the water when I wash the {name}?"], "strength of the soap solution"),
        "drying": ("Drying", [
            "It needs {hours} hours on the airing rack with the fan on. Put it away only when the meter in the room "
            "reads below {humidity} percent.",
            "Allow {hours} hours of moving air. The room must be under {humidity} percent humidity before "
            "anything goes into the store."],
            ["How long does the {name} have to air before we can put it away?",
             "When is the {name} dry enough to store?"], "drying time"),
        "spare": ("Spare parts", [
            "The piece that gives up first is the {part}. Its order number is {letters}-{code}, and we keep {shelf} "
            "of them in the drawer.",
            "Keep {shelf} pieces of the {part} in stock, order number {letters}-{code}. Nothing else on this "
            "model wears out as often."],
            ["Which replacement part should we have in stock for the {name}, and what is its order number?",
             "What breaks most often on the {name}, and how do I reorder it?"], "part that wears out first"),
        "retire": ("End of rental life", [
            "Take it out of the fleet after {rentals} rentals or {years} years, whichever comes first, and move it to "
            "the used-gear sale.",
            "It leaves the fleet once it has been out {rentals} times. If it reaches {years} years before that, it "
            "leaves then."],
            ["When do we stop renting out the {name}?",
             "After how much use does the {name} go to the used-gear sale?"], "end of rental life"),
        "store": ("Storage", [
            "Keep it {way}, in a room between {cold} and {warm} degrees Fahrenheit. Loosen every strap "
            "first, so that nothing is under tension for months, and leave the covers open a little. "
            "Nothing may lie on top of it, and it must not touch an outside wall, where the damp "
            "collects. In the middle of the winter somebody turns it once and looks at the side that was "
            "hidden. If the room gets colder than {cold} degrees for more than a day, bring it into the "
            "workshop until the heating works again.",
            "The store room should stay between {cold} and {warm} degrees Fahrenheit. Read the "
            "thermometer by the door, not the one near the heater, and write the number on the sheet once "
            "a week.\n\n"
            "Keep it {way}. Loosen every strap, leave the covers open a little, and put nothing on top. "
            "Halfway through the winter, turn it once and look at the side that was hidden. A mark that "
            "was not there in the fall means that it goes to the workshop before the season starts."],
            ["How should the {name} be kept over the winter, and at what temperature?",
             "In what position and climate do we store the {name}?"], "storage conditions"),
        "bench": ("Repairs", [
            "Book {bench} minutes of bench time for a normal repair. If parts cost more than {limit} dollars, ask the "
            "workshop lead first.",
            "A repair is planned as {bench} minutes. Above {limit} dollars in parts it needs a yes from the "
            "workshop lead."],
            ["How much bench time do we plan for fixing the {name}, and when do I need approval?",
             "What does a normal repair of the {name} take, and up to what cost can I decide alone?"],
            "planned repair time"),
        "label": ("Identification", [
            "The asset label is {spot}. Its code starts with {letters} and has six digits.",
            "Look {spot} for the asset label, a code of six digits after the letters {letters}."],
            ["Where is the asset label on the {name}?", "How do I find the inventory code of a {name}?"],
            "place of the asset label"),
    },
    "handbook": {
        "meeting": ("Before the trip", [
            "The group meets at {early} at {lot}. The van leaves {wait} minutes later and does not wait.",
            "Be at {lot} by {early}. We close the van doors {wait} minutes after that."],
            ["When and where does the {name} group come together?",
             "At what time do guests have to show up for the {name}?"], "meeting time"),
        "group": ("Before the trip", [
            "We take at most {guests} guests with {guides} guides. With fewer than {least} bookings we move everybody "
            "to the next date.",
            "The limit is {guests} guests and {guides} guides go with them. Under {least} bookings the date is "
            "not run."],
            ["How many people can join the {name}?", "What is the largest and smallest group for the {name}?"],
            "group size"),
        "water": ("The first day", [
            "There is nothing to drink between {place} and {place2}, so everybody leaves {place} with {litres} "
            "litres, and the guides check the bottles.",
            "Fill up at {place}: {litres} litres each. The streams on the way to {place2} are dry for most of the "
            "season."],
            ["How much water does each person carry on the {name}, and from where?",
             "Where is the dry stretch of the {name}?"], "water to carry"),
        "turnaround": ("The second day", [
            "If the last guest is not at {place} by {late}, the whole group turns around and sleeps at "
            "{place2}. The guides do not discuss this on the spot, and they do not split the group. One "
            "guide walks ahead to {place2} and starts the stove, and the other stays with the slowest "
            "guest. The shop hears about it on the next call and moves the ride home. Nobody pays for the "
            "extra night. The guides write down the hour, the weather and the reason, because the shop "
            "uses these notes to plan the next season.",
            "The cut-off is {late} at {place}. Later than that we go back to {place2} for the night, "
            "however good the sky looks. What counts is the arrival of the last guest, not of the first.\n\n"
            "On the way back one guide goes ahead to {place2} and starts the stove, while the other walks "
            "behind the slowest guest. The shop moves the ride home after the next call, and the extra "
            "night costs the guests nothing. The next morning starts from {place2} on the short path, "
            "without a second attempt."],
            ["At what hour does the {name} group have to give up and go back?",
             "What is the turnaround rule on the {name}?"], "turnaround time"),
        "wind": ("The second day", [
            "With gusts above {gusts} mph at {place}, take the lower path. It adds {detour} miles and avoids the "
            "open crest.",
            "The crest at {place} is closed to our groups once gusts pass {gusts} mph. The way around through the "
            "trees is {detour} miles longer."],
            ["What do guides do on the {name} when it is too windy for the crest?",
             "How strong may the wind be on the exposed part of the {name}?"], "wind limit"),
        "food": ("Food and camp", [
            "Allergies must reach the kitchen {ahead} days before the start. The menu is planned for {calories} "
            "calories per person and day.",
            "The kitchen packs {calories} calories per person and day, and can change a menu up to {ahead} days "
            "before the start."],
            ["Until when can a guest on the {name} report a food allergy?",
             "How much food is planned per person on the {name}?"], "deadline for the kitchen"),
        "radio": ("If something goes wrong", [
            "The guides call the shop on channel {channel} every {every} hours. They give the place, the "
            "number of guests and the hour of the next call, and the shop repeats all three. After one "
            "missed call the shop keeps listening and tries the guides' phones. After two missed calls in "
            "a row it alerts the county rescue team and hands over the route, the list of guests and the "
            "last known place. Somebody at the shop stays on the channel until the group is found, and "
            "writes every call in the log.",
            "Radio contact is on channel {channel}, once every {every} hours. The guides say where they "
            "are and how many guests are with them, and the shop repeats it.\n\n"
            "Two calls missed in a row mean that the shop calls the county rescue team. It hands over the "
            "route, the list of guests and the last known place, and somebody stays on the channel until "
            "the group is found. One missed call is no alarm yet: the shop tries the guides' phones and "
            "waits for the next hour."],
            ["How do guides on the {name} stay in contact with the shop?",
             "What happens if the {name} group goes silent?"], "radio schedule"),
        "pickup": ("The last day", [
            "The van waits at {lot} from {evening} to {night}. Guests who come later pay for their own ride, about "
            "{taxi} dollars.",
            "Pickup is at {lot}, from {evening} until {night}. A taxi back to town after that is about {taxi} "
            "dollars."],
            ["When does the van collect the {name} group at the end?",
             "What if a guest misses the ride home from the {name}?"], "pickup time"),
    },
    "agreement": {
        "payment": ("Payment", [
            "Invoices are due {net} days after the goods arrive. The buyer may deduct {discount} percent if it pays "
            "inside {inside} days.",
            "The buyer pays within {net} days of arrival, or within {inside} days less {discount} percent."],
            ["How long do we have to pay the invoices of {name}?",
             "Do we get a discount from {name} for paying early?"], "payment period"),
        "minimum": ("Order size", [
            "An order has at least {units} units. Below that the seller adds a handling charge of {extra} dollars.",
            "For orders under {units} units the seller may charge {extra} dollars for handling."],
            ["What is the smallest order {name} takes without a surcharge?",
             "What does it cost to order only a few pieces from {name}?"], "minimum order"),
        "delay": ("Late delivery", [
            "For every full week of delay the price of the late goods falls by {percent} percent, up to {cap} "
            "percent in total.",
            "The buyer keeps back {percent} percent of the value of late goods per week, and never more than {cap} "
            "percent."],
            ["What do we get if {name} ships too late?", "How is a delay by {name} compensated?"],
            "compensation for delay"),
        "sample": ("Samples", [
            "The seller keeps {samples} pieces of each production run for {months} months and sends one on request.",
            "From each production run {samples} pieces are stored by the seller for {months} months."],
            ["How long does {name} hold on to reference pieces?",
             "How many pieces of a production run does {name} put aside?"], "reference samples"),
        "defect": ("Quality", [
            "If more than {defects} percent of a delivery is faulty, the buyer may send all of it back at "
            "the cost of the seller. Below that, the seller replaces the faulty pieces within {sorted} "
            "days. The buyer checks a delivery within two weeks and reports what it finds with "
            "photographs and the numbers of the cartons. Faults that nobody could see at that time may be "
            "reported later, but no later than one year after the delivery. Until the matter is settled, "
            "the buyer keeps the faulty pieces apart from the others and pays only for the good ones.",
            "Faulty pieces are replaced within {sorted} days. The buyer reports them within two weeks of "
            "the delivery, with photographs and the numbers of the cartons, and keeps them apart from the "
            "good ones.\n\n"
            "Once they pass {defects} percent of a delivery, the buyer may refuse the whole delivery, and "
            "the seller collects it at its own cost. A fault that nobody could see at first may still be "
            "reported up to one year after the delivery. The buyer pays for the good pieces in any case, "
            "unless it refuses the delivery as a whole."],
            ["When can we refuse a whole shipment from {name}?",
             "What does {name} do about faulty pieces?"], "limit for faulty goods"),
        "price": ("Price changes", [
            "The seller announces a new price list {notice} days ahead. One change may not exceed {raise} percent.",
            "Prices may go up by {raise} percent at a time, and only {notice} days after a written notice."],
            ["How much warning does {name} give before prices rise?",
             "By how much can {name} raise its prices in one step?"], "notice of new prices"),
        "carton": ("Packaging", [
            "A carton holds {carton} pieces at most and weighs no more than {weight} pounds. The purchase order "
            "number is on two sides.",
            "No carton may be heavier than {weight} pounds or hold over {carton} pieces, and the purchase order "
            "number must be readable on two sides."],
            ["How heavy can a box from {name} be?", "How must {name} pack and mark its cartons?"], "carton limits"),
        "ending": ("End of the agreement", [
            "Either side can end this agreement with {ending} months of written notice. The seller then "
            "buys back up to {stock} percent of unsold goods, at the price the buyer paid and without the "
            "cost of transport. Orders confirmed before the notice are still delivered and paid. Tools "
            "and drawings go back to the side that owns them within a month. If one side breaks the "
            "agreement and does not put it right within thirty days of a warning, the other may end it at "
            "once, and in that case the seller has to take back nothing.",
            "It ends {ending} months after one side says so in writing. Orders confirmed before that day "
            "are still delivered and paid, and tools and drawings go back to the side that owns them.\n\n"
            "Up to {stock} percent of the unsold goods go back to the seller at cost, and the buyer pays "
            "for the transport. If one side breaks the agreement and does not put it right within thirty "
            "days of a warning, the other may end it at once. In that case the seller does not have to "
            "take back any goods."],
            ["How do we get out of the contract with {name}?",
             "What happens to unsold stock if we part ways with {name}?"], "notice to end the agreement"),
    },
    "notes": {
        "budget": ("", [
            "We agreed to spend up to {dollars} dollars on {thing}. {person} asks for two offers and brings them to "
            "the next meeting.",
            "{person} may buy {thing}, for {dollars} dollars at most, once there are two offers on the table."],
            ["What purchase did the workshop approve in {name}, and for how much?",
             "Who was asked to collect offers at the {name} meeting?"], "approved purchase"),
        "stocktake": ("", [
            "{person} counted the {item}: {count} on the shelf, {missing} fewer than the list says.",
            "The list and the shelf disagree about the {item}. We have {count}, which is {missing} short, says "
            "{person}."],
            ["What did the stock count reported in {name} show?",
             "Was anything missing from the shelves according to the {name} minutes?"], "stock count"),
        "training": ("", [
            "The session on {skill} is on day {date} of next month, led by {person}. Everybody at the bench attends.",
            "{person} teaches {skill} on day {date} of next month, and all bench staff take part."],
            ["Which training did the {name} meeting plan?",
             "Who gives the staff course announced in {name}?"], "planned training"),
        "machine": ("", [
            "The {machine} stands still because of {fault}. It stopped in the middle of an order, and "
            "nobody was hurt. {person} has ordered the part, and until it comes the work goes to the "
            "outside shop. Urgent jobs go there first, and the counter tells customers that they will "
            "wait a few days longer. {person2} hangs a sign on the switch so that nobody tries it in the "
            "meantime. When the part is here, two of us fit it together and run the machine empty for an "
            "hour before it takes real work again.",
            "Nobody can use the {machine} for now: {fault}. It showed in the morning, before the first "
            "job, and {person} switched everything off and put a sign on it.\n\n"
            "{person} is on it, and urgent jobs go to the outside shop until the part is here. The "
            "counter tells customers that they will wait a few days longer. {person2} asks the maker "
            "whether this can happen again and what a yearly check would cost. After the repair the "
            "machine runs empty for an hour, and two of us listen to it."],
            ["Which machine was out of order in {name}, and why?",
             "What equipment problem came up at the {name} meeting?"], "machine out of order"),
        "rental": ("", [
            "The day rate for {item} goes from {old} to {new} dollars. {person} changes the sign and the website.",
            "Renting {item} will cost {new} dollars a day, up from {old}. {person} updates the price board."],
            ["Which rental price was changed in {name}?",
             "What does the {name} meeting say about a new day rate?"], "changed day rate"),
        "evening": ("", [
            "{visitors} people came to the open evening on {topic}. {person} wants to repeat it with a smaller group.",
            "The open evening about {topic} had {visitors} visitors. That is more than the room holds, and {person} "
            "looks for a bigger one."],
            ["How many visitors did the event reported in {name} have?",
             "How did the open evening mentioned in {name} go?"], "open evening"),
        "lost": ("", [
            "Lost property stays with us for {keep} days. After that {person} takes it to {charity}.",
            "What customers leave behind is kept {keep} days and then goes to {charity}. {person} keeps the list."],
            ["What did we decide in {name} about things customers forget?",
             "How long is lost property kept, according to the {name} minutes?"], "rule for lost property"),
        "keys": ("", [
            "From next week {person} opens the workshop and {person2} locks it. The spare key is with "
            "{person3}. Whoever opens also switches on the air and looks at the notes from the evening "
            "before. Whoever locks checks the back door, the windows and the two heaters, and signs the "
            "sheet next to the light switch. If one of them is ill, {person3} takes over and tells the "
            "counter. No key is lent to anybody else, not even for an hour, and a lost key is reported on "
            "the same day because the lock has to be changed.",
            "{person} has the early shift with the key, {person2} closes, and {person3} holds the spare. "
            "This starts next week and holds until the end of the season, unless somebody wants to trade.\n\n"
            "The early shift switches on the air and reads the notes from the evening before. The late "
            "shift checks the back door, the windows and the two heaters, and signs the sheet next to the "
            "light switch. If one of them is ill, {person3} steps in. Nobody lends a key, and a lost one "
            "is reported on the same day."],
            ["Who opens and closes the workshop since {name}?",
             "Who got the spare key at the {name} meeting?"], "key holders"),
    },
}

# Sentences around the facts. They fit the family and never hold the answer to a question.
AROUND = {
    "manual": [
        "Work on a clean bench and put a towel under the {part}.", "Take a photo before you take anything apart.",
        "The {part} looks fragile, but it takes more than you would think.",
        "New colleagues do this once together with {person}.", "Write the date in the workshop book.",
        "If you are unsure, ask {person} and do not guess.", "Hard tools leave marks, so use the plastic ones.",
        "Customers notice a dirty {part} before they notice anything else.",
        "Grit is the main enemy: it gets under the {part} and grinds.", "Do not oil the {part}.",
        "Sunlight does more harm than rain.", "The maker's leaflet says something else here; follow this page.",
        "Screws on the {part} are tightened by hand and never with the power driver.",
        "A slow leak hides near the {part}.", "Most complaints we get are about noise from the {part}.",
        "On Mondays there is a queue, so sort the easy cases first.", "Keep the old {part} until the new one fits.",
        "{person} wrote this section after a bad weekend with three broken pieces.",
        "Never lend out the last working one without telling the counter.",
        "Hold the {part} with one hand and turn it slowly with the other.",
        "The {part} of another model fits badly, even when it looks the same.",
        "{person} keeps a sample of a good {part} and a bad one in the glass case.",
        "Compare the {part} with the {part2}: both should move without a sound.",
        "Start at the {part} and work toward the {part2}.",
        "Children love to play with the {part}, so check that it is still there.",
        "Tell {person} when the {tool} is worn, and look for the spare one by the {corner}.",
        "The {tool} belongs by the {corner}; put it back when you are done.",
        "Use the {tool} for the {part} and nothing larger.", "{person} once lost an afternoon looking for the {tool}.",
        "Put the {tool} and the {part} in the same tray, or one of them will be gone."],
    "handbook": [
        "From {place} the path climbs through pines to {place2}.", "The view opens at {place}, and most groups stop there.",
        "{person} likes to tell the story of the old mine at {place}.", "Between {place} and {place2} the ground is soft after rain.",
        "Walk in pairs on the narrow part below {place}.", "Look out for elk near {place} in the early hours.",
        "The slowest guest sets the pace, and a guide walks last.", "The crossing at {place} is easy in summer and cold in spring.",
        "There is phone signal at {place}, but none at {place2}.", "Put on a dry layer before the break at {place}.",
        "The steps down to {place} are loose, so keep some distance.", "Leave the gate at {place} the way you found it.",
        "Guests often ask about the ruins near {place}; there is a sign at {place2}.",
        "Blisters start on the long descent to {place}, so stop early and tape.",
        "If the group is quick, there is time for a swim near {place}.",
        "Point out the change from pine to aspen above {place}.", "Shade is rare between {place} and {place2}.",
        "The camp at {place} has flat ground for the tents and a line for wet clothes.",
        "Pack out everything, also what other people left at {place}.",
        "{person} marked the turn at {place} with a small cairn.", "Quiet hours at {place} start when the stars are out.",
        "The meadow by {place} floods, so pitch the tents on the higher side.",
        "A short side path leads from {place} to a waterfall.", "Tell the group at {place} what the next hour looks like.",
        "On the way to {place} the trail follows the creek, then leaves it for good near {place2}.",
        "{person} knows a quiet spot behind {place} for a longer break.",
        "In the fall the light at {place} is best in the afternoon.",
        "Horses use the same path as far as {place}, so step to the lower side and stand still.",
        "The map shows a bridge at {place}, but it went in a flood and the ford is by {place2}.",
        "Photographers want to stay at {place}; promise them another stop at {place2}."],
    "agreement": [
        "Both sides name one person who answers questions on this point.", "A change to this clause is valid only in writing.",
        "This also holds for goods that a third party makes for the seller.", "E-mail counts as writing.",
        "The clause stays in force if another one turns out to be void.",
        "Weekends and public holidays at the seller's place count as normal days.",
        "The parties talk to each other before either of them goes to court.",
        "Older terms on this point no longer apply.", "The seller tells the buyer at once if it expects a problem.",
        "Rounding is to the nearest cent.", "The buyer may ask for a record of this at any time.",
        "Where the seller uses an agent, the agent is bound in the same way.",
        "A one-time exception does not change the rule for later orders.",
        "The {side} sends the {paper} to the {office} of the other party.",
        "The {side} keeps a copy of the {paper} for its own {office}.",
        "Questions about the {paper} go to the {office}, and not to the driver.",
        "If the {paper} is lost, the {side} makes a new one without charge.",
        "The {side} may not change the {paper} after both parties have signed it.",
        "A mistake in the {paper} is corrected as soon as the {office} notices it.",
        "The {office} of the {side} confirms that the {paper} has arrived.",
        "Without the {paper} the {side} does not have to act.",
        "The {side} checks the {paper} with ordinary care and is not liable for hidden errors in it.",
        "The {paper} is written in English, and a translation has no legal effect.",
        "Where this clause and the {paper} differ, this clause decides.",
        "The {side} tells its {office} staff about this clause."],
    "notes": [
        "{person} was on vacation and sent comments by mail.", "The discussion about the coffee machine is closed.",
        "{person} thinks the bench by the window is too dark.", "We looked at the photos from the last fair.",
        "The new apprentice has settled in well and works with {person}.", "Somebody keeps moving the box with the small screws.",
        "{person} asked whether we could play the radio more quietly.", "The parking space by the ramp stays free for deliveries.",
        "The calendar on the wall is the one that counts.", "{person} praised how the shelf by the door looks now.",
        "Two customers wrote kind letters, and they hang by the till.", "The heating rattles, and the landlord knows.",
        "{person} brought cake.", "We talked for a while about the noise from the street and decided nothing.",
        "A supplier wants to visit, and {person} finds a date.", "The bin for old batteries is full again.",
        "{person} would like a stool that does not wobble.", "The first aid box was checked and is complete.",
        "Gloves are in the second drawer, not the first.", "The question about work clothes comes back next time.",
        "{person} reads the list of open points aloud, and most are done.",
        "The window display changes with the season, as always.", "Cardboard goes out in the evening, not at noon.",
        "{person} and {person2} disagree about where the {tool} should hang.",
        "{person} found the {tool} again, behind the {corner}.",
        "Whoever borrows the {tool} writes it on the board, and {person} will remind us.",
        "{person} suggests a second hook for the {tool}; {person2} is against it.",
        "The {corner} is too full, and {person} sorts it when there is time.",
        "{person} wants to paint the {corner}, and nobody minds.",
        "A customer asked {person} about {hobby}, and we had no good answer.",
        "{person} read an article about {hobby} and passed it around.",
        "{person2} would like to try {hobby} with the whole team, and {person} asks around.",
        "Next time {person} takes the minutes, because {person2} did it twice in a row.",
        "{person} thanked {person2} for the help on the busy weekend.",
        "The {tool} squeaks, says {person}, but it works.",
        "We looked for a better place for the {tool} and left it next to the {corner}."],
}
OTHER_SECTIONS = {
    "manual": ["What this manual covers", "Tools", "Common mistakes", "Notes from the workshop"],
    "agreement": ["Purpose", "Persons to contact", "Confidential information", "Transport", "Written form"],
}


def _value(rng, slot):
    """One value for a slot: chosen from its list, or a number from its range."""
    options = SLOTS[slot]
    if isinstance(options, list):
        return rng.choice(options)
    first, last, step = options
    return str(rng.randrange(first, last + 1, step))


def _fill(rng, template):
    """Fill the slots of a sentence. {place2} is another value of the slot `place`."""
    values = {}
    for part in template.split("{")[1:]:
        name = part.split("}")[0]
        slot = name.rstrip("23")
        while name not in values or list(values.values()).count(values[name]) > 1:
            values[name] = _value(rng, slot)
    return _capital(template.format(**values).replace("..", "."))        # "7:30 a.m." ends a sentence


def _capital(text):
    return text[:1].upper() + text[1:]


class _Writer:
    """Builds one document and remembers where the facts are."""

    def __init__(self, rng, family, title):
        self.rng, self.family, self.text, self.facts = rng, family, f"# {title}\n", []
        self.queue, self.used = [], set()

    def around(self, words):
        """About `words` words of sentences that surround the facts, none of them twice."""
        out = []
        while sum(len(s.split()) for s in out) < words:
            if not self.queue:
                self.queue = self.rng.sample(AROUND[self.family], len(AROUND[self.family]))
            sentence = _fill(self.rng, self.queue.pop())
            if sentence not in self.used:
                self.used.add(sentence)
                out.append(sentence)
        return out

    def heading(self, text):
        self.text += f"\n## {text}\n"

    def paragraph(self, words, kind=None):
        """One paragraph. With a `kind`, the fact goes at a random place between the other sentences."""
        sentences = self.around(words)
        place = self.rng.randint(0, len(sentences)) if kind else None
        parts = sentences[:place] if kind else sentences
        self.text += "\n" + " ".join(parts)
        if kind:
            fact = _fill(self.rng, self.rng.choice(FACTS[self.family][kind][1]))
            self.text += " " if parts else ""
            self.facts.append({"kind": kind, "start": len(self.text), "end": len(self.text) + len(fact)})
            self.text += fact + (" " if sentences[place:] else "") + " ".join(sentences[place:])
        self.text += "\n"


def _write_sections(w, rng):
    """Manuals and agreements: one short section per fact, and a few sections without one."""
    kinds = FACTS[w.family]
    parts = [(spec[0], kind) for kind, spec in kinds.items()] + [(h, None) for h in OTHER_SECTIONS[w.family]]
    rng.shuffle(parts)
    for number, (heading, kind) in enumerate(parts, 1):
        w.heading(f"{number}. {heading}" if w.family == "agreement" else heading)
        w.paragraph(rng.randint(15, 70), kind)
        if rng.random() < (0.7 if w.family == "manual" else 0.35):
            w.paragraph(rng.randint(20, 60))


def _write_handbook(w, rng):
    """Six long sections; a fact sits in one of the paragraphs of its section."""
    sections = {}
    for kind, spec in FACTS["handbook"].items():
        sections.setdefault(spec[0], []).append(kind)
    for heading in ["Before the trip", "The first day", "The second day", "The last day", "Food and camp",
                    "If something goes wrong"]:
        w.heading(heading)
        slots = sections[heading] + [None] * (6 - len(sections[heading]))
        rng.shuffle(slots)
        for kind in slots:
            w.paragraph(rng.randint(50, 110), kind)


def _write_notes(w, rng):
    """Paragraphs in the order the meeting took, without headings."""
    slots = list(FACTS["notes"]) + [None] * 8
    rng.shuffle(slots)
    for kind in slots:
        w.paragraph(rng.randint(40, 120), kind)


def long_document_rows(seed=SEED):
    """One row per document: doc_id, family, name, title, content, and `facts` with their spans."""
    rows = []
    for family, names in SUBJECTS.items():
        for n, name in enumerate(names, 1):
            rng = random.Random(f"{seed}-{family}-{name}")
            w = _Writer(rng, family, TITLES[family].format(name=name))
            {"handbook": _write_handbook, "notes": _write_notes}.get(family, _write_sections)(w, rng)
            rows.append({"doc_id": f"{family[0].upper()}{n:02d}", "family": family, "name": name,
                         "title": TITLES[family].format(name=name), "content": w.text, "facts": w.facts})
    return rows
