"""Customers of Lakeshore Outfitters who talked to the shop before: conversations, memories, questions.

    customer = make_customer(1)
    customer["sessions"]    earlier conversations, as lists of messages
    customer["memories"]    what a careful writer kept of them: one sentence each, dated
    customer["questions"]   questions for a later day, with the answer and the memories it needs

- Python standard library only. The same number gives the same customer, on every machine.
- The truth comes from the generator. No model and no person judges an answer.
- These customers are not in the tables of the shop: their ids start with K.

Four things make a store of memories hard to read, and all four are planted:

    stale        five facts have an old version that is still stored
    other people "her sister wears boot size 38" sits beside the customer's own size
    repeats      four repairs, four returns, four workshops, four loans, in different months
    gaps         four topics are never mentioned, and questions ask for them
"""

import random
from datetime import date, timedelta

import shop

SEED = 1200
TODAY = date(2026, 7, 1)
PRODUCTS = [name for _, name, _, _, _ in shop.PRODUCTS]
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")

# topic: (what it holds, possible values, first sentence, sentence of a correction, what the customer
#         says, the same fact about somebody else or None, question)
FACTS = {
    "boot_size": ("boot size", [str(n) for n in range(37, 48)],
                  "Wears boot size {v}.", "Asks for hiking footwear in {v} from now on.",
                  "My boot size is {v}.", "The {who} of this customer wears boot size {v}.",
                  "Which boot size does this customer wear?"),
    "glove_size": ("glove size", ["6", "7", "8", "9", "10", "11"],
                   "Wears glove size {v}.", "Gloves should now be a {v}.",
                   "For gloves I am a {v}.", "The {who} of this customer needs gloves in size {v}.",
                   "Which glove size does this customer need?"),
    "jacket_size": ("jacket size", ["small", "medium", "large", "extra large"],
                    "Takes jackets in size {v}.", "Size {v} fits better over a fleece, order jackets in that.",
                    "I take size {v} in jackets.", "The {who} of this customer takes jackets in size {v}.",
                    "Which jacket size does this customer take?"),
    "boot_width": ("boot width", ["narrow", "regular", "wide"],
                   "Needs a {v} fit in boots.", "Feet have changed, a {v} last is right now.",
                   "I need a {v} fit in boots.", "The {who} of this customer needs {v} boots.",
                   "Which boot width does this customer need?"),
    "contact_channel": ("how to reach the customer", ["email", "phone", "text message", "letter"],
                        "Prefers to be contacted by {v}.", "Asks us to use {v} for any message from now on.",
                        "Please contact me by {v}.", "The {who} of this customer prefers contact by {v}.",
                        "How does this customer prefer to be contacted?"),
    "contact_time": ("best time to call", ["morning", "afternoon", "evening"],
                     "Is best reached in the {v}.", "New working hours: call in the {v}.",
                     "You reach me best in the {v}.", "The {who} of this customer is reached in the {v}.",
                     "At what time of day is this customer best reached?"),
    "delivery_place": ("where to leave a parcel", ["front porch", "garage", "side door", "parcel locker",
                                                   "garden shed"],
                       "Parcels go to the {v}.", "After a lost package, wants the driver to use the {v}.",
                       "Please leave parcels at the {v}.",
                       "The {who} of this customer has parcels left at the {v}.",
                       "Where should we leave a parcel for this customer?"),
    "payment_method": ("how the customer pays", ["credit card", "PayPal", "gift card", "bank transfer"],
                       "Usually pays by {v}.", "Has switched to {v} for all orders.",
                       "I usually pay by {v}.", "The {who} of this customer pays by {v}.",
                       "How does this customer usually pay?"),
    "color": ("favorite color", ["green", "blue", "gray", "orange", "red", "black"],
              "Likes gear in {v}.", "Tired of the old color, looks for {v} now.",
              "I like my gear in {v}.", "The {who} of this customer likes {v}.",
              "Which color does this customer like for gear?"),
    "language": ("language for letters", ["English", "Spanish", "French", "German"],
                 "Wants letters in {v}.", "Reads {v} more easily, please switch.",
                 "Please write to me in {v}.", "The {who} of this customer reads {v}.",
                 "In which language does this customer want letters?"),
    "tent_people": ("people in the tent", ["1", "2", "3", "4", "5"],
                    "Camps with a tent for {v}.", "The family has changed, now needs sleeping room for {v}.",
                    "We need a tent for {v}.", "The {who} of this customer camps with a tent for {v}.",
                    "For how many people does this customer need a tent?"),
    "sport": ("main sport", ["kayaking", "bikepacking", "trail running", "fishing", "climbing", "ski touring"],
              "Main sport is {v}.", "Spends most weekends on {v} these days.",
              "My main sport is {v}.", "The {who} of this customer does {v}.",
              "What is the main sport of this customer?"),
    "paddling_level": ("experience in a kayak", ["beginner", "intermediate", "expert"],
                       "Experience in a kayak: {v}.", "The kayak instructor now puts them in the {v} group.",
                       "My level in a kayak is {v}.", "The {who} of this customer has the kayak level {v}.",
                       "Which level does this customer have in a kayak?"),
    "food": ("camp food", ["vegetarian", "vegan", "gluten free", "nut free", "dairy free"],
             "Buys {v} camp meals.", "Needs {v} food on trips from now on.",
             "I eat {v} on trips.", "The {who} of this customer eats {v}.",
             "What kind of camp food does this customer need?"),
    "wallet_limit": ("limit before we ask", ["100", "150", "200", "250", "300"],
                     "Call before spending more than {v} dollars on a repair.",
                     "Repairs may now cost up to {v} dollars without asking.",
                     "Call me if a repair costs more than {v} dollars.", None,
                     "Up to how many dollars may we repair without asking this customer?"),
    "bag_side": ("sleeping bag zipper", ["left", "right"],
                 "Needs the zipper of a sleeping bag on the {v}.",
                 "After the shoulder injury, zippers must open on the {v}.",
                 "The zipper of my sleeping bag must be on the {v}.", None,
                 "On which side does this customer need the zipper of a sleeping bag?"),
    "stove_fuel": ("stove fuel", ["gas", "alcohol", "wood", "gasoline"],
                   "Cooks on {v}.", "Sold the old stove, buys {v} for the new one.",
                   "I cook on {v}.", "The {who} of this customer cooks on {v}.",
                   "Which fuel does this customer use for cooking?"),
    "club": ("club for the discount", ["Front Range Paddlers", "Mesa Trail Club", "Bluebird Alpine Group",
                                       "Silver Creek Anglers"],
             "Gets the club discount of the {v}.", "Membership moved to the {v}.",
             "I am in the {v}, for the discount.", None,
             "Which club gives this customer the discount?"),
}
# Topics that other notes hint at: "call in the evening", a tent for four bought for a trip, a kayak level. When one of
# them is a gap, "not known" and a guess from the hint can both be defended. So no question asks for such a gap.
HINTED = ("contact_channel", "sport", "tent_people")
PEOPLE = ("sister", "brother", "father", "mother", "daughter", "son", "neighbor", "friend")

# topic: (what it holds, details, sentence, what the customer says, question for the product, for the detail)
EVENTS = {
    "repair": ("repairs", ["torn seam", "loose strap", "worn edge", "missing clip", "cracked part"],
               "Brought in the {p} for repair in {m}: {d}.", "I brought in my {p} in {m}. It has a {d}.",
               "Which product did this customer bring in for repair in {m}?",
               "What was wrong with the product this customer brought in for repair in {m}?"),
    "return": ("returns", ["too heavy", "wrong color", "too large", "arrived late", "bought twice"],
               "Returned the {p} in {m}: {d}.", "I sent back the {p} in {m}. Reason: {d}.",
               "Which product did this customer return in {m}?",
               "For what reason did this customer return a product in {m}?"),
    "loan": ("test loans", ["two days", "three days", "four days", "one week", "ten days"],
             "Borrowed the {p} for a test in {m}, for {d}.", "In {m} I had the {p} on loan for {d}.",
             "Which product did this customer borrow for a test in {m}?",
             "For how long did this customer borrow a product in {m}?"),
    "workshop": ("workshops", ["Dana", "Miguel", "Priya", "Tom", "Yuki"],
                 "Took the workshop on care of the {p} in {m}, taught by {d}.",
                 "In {m} I took the workshop about the {p} with {d}.",
                 "On which product did this customer take a workshop in {m}?",
                 "Who taught the workshop this customer took in {m}?"),
}
TRIP_ABOUT = "trips: destination, product bought for it, month, companion, where they slept"
PLACES = ("Moab", "Glacier Lake", "Bear Canyon", "Otter Bay", "Cedar Ridge", "Granite Pass")
COMPANIONS = ("Ava", "Ben", "Carla", "Diego", "Elena", "Felix", "Grace", "Hugo")
LODGING = ("tent", "cabin", "camper van", "hostel", "hammock")
# detail: (sentence, what the customer says, question). The question names the product, never the place.
TRIP = {
    "month": ("The trip to {place} was in {v}.", "We went to {place} in {v}.",
              "In which month was the trip for which this customer bought the {p}?"),
    "companion": ("Went to {place} with {v}.", "{v} came along to {place}.",
                  "Who went along on the trip for which this customer bought the {p}?"),
    "lodging": ("Slept in a {v} at {place}.", "At {place} we slept in a {v}.",
                "Where did this customer sleep on the trip for which they bought the {p}?"),
}
KINDS = ("preference", "updated", "event", "not_known", "two_memories")
LEVELS = {"standard": {"other_people": 8, "old_versions": 1},
          "harder": {"other_people": 14, "old_versions": 2}}

TOPICS = {**{t: f[0] for t, f in FACTS.items()}, **{t: e[0] for t, e in EVENTS.items()},
          "trip": TRIP_ABOUT, "other_people": "facts about family and friends of the customer"}


def _day(rng, first, last):
    """A day between two dates, both included."""
    return first + timedelta(days=rng.randint(0, (last - first).days))


def _facts(rng, versions):
    """[(memory, said)] for the topics this customer spoke about, and the topics that stay a gap."""
    topics = rng.sample(sorted(FACTS), len(FACTS))
    gaps, updated, rows = topics[:4], topics[4:9], []
    for topic in topics[4:]:
        _, values, first, later, said, _, _ = FACTS[topic]
        times = versions + 1 if topic in updated and len(values) > versions else 2 if topic in updated else 1
        chosen = rng.sample(values, times)
        for i, value in enumerate(chosen):
            day = (_day(rng, date(2025, 7, 1), date(2026, 6, 20)) if times == 1 else
                   _day(rng, date(2026, 2, 1), date(2026, 6, 20)) if i == times - 1 else
                   _day(rng, date(2025, 7 + 3 * i, 1), date(2025, 9 + 3 * i, 25)))
            rows.append(({"topic": topic, "text": (first if i == 0 else later).format(v=value), "saved_on": day,
                          "value": value, "version": i, "current": i == times - 1}, said.format(v=value)))
    return rows, gaps, updated


def _other_people(rng, count):
    """Facts that look like the customer's own and belong to somebody else."""
    topics = [t for t in sorted(FACTS) if FACTS[t][5]]
    rows = []
    for topic in rng.sample(topics, count):
        value, who = rng.choice(FACTS[topic][1]), rng.choice(PEOPLE)
        text = FACTS[topic][5].format(who=who, v=value)
        rows.append(({"topic": "other_people", "text": text, "value": value, "version": 0, "current": True,
                      "saved_on": _day(rng, date(2025, 7, 1), date(2026, 6, 20))},
                     text.replace(f"The {who} of this customer", f"My {who}")))
    return rows


def _events(rng):
    """Four events of each type, in different months of the past year."""
    rows = []
    for topic, (_, details, sentence, said, *_) in EVENTS.items():
        months = rng.sample(range(12), 4)
        for back, product, detail in zip(months, rng.sample(PRODUCTS, 4), rng.sample(details, 4)):
            month = (6 - back - 1) % 12 + 1                               # June 2026 and the 11 before it
            year = 2026 if month <= 6 else 2025
            parts = {"p": product, "d": detail, "m": f"{MONTHS[month - 1]} {year}"}
            rows.append(({"topic": topic, "text": sentence.format(**parts), **parts, "version": 0,
                          "current": True, "saved_on": date(year, month, rng.randint(1, 28))},
                         said.format(**parts)))
    return rows


def _trips(rng):
    """Four trips of four memories each: the product bought, the month, the companion, the lodging."""
    rows, starts = [], sorted(rng.sample(range(8), 4))                    # August 2025 to March 2026
    details = {"companion": rng.sample(COMPANIONS, 4), "lodging": rng.sample(LODGING, 4),
               "month": [f"{MONTHS[(7 + s) % 12]} {2025 + (7 + s) // 12}" for s in starts]}
    for i, (place, product) in enumerate(zip(rng.sample(PLACES, 4), rng.sample(PRODUCTS, 4))):
        first = date(2025 + (7 + starts[i]) // 12, (7 + starts[i]) % 12 + 1, 1)
        trip = {"topic": "trip", "version": 0, "current": True, "place": place, "p": product}
        rows.append(({**trip, "detail": "product", "text": f"Bought the {product} for the trip to {place}.",
                      "saved_on": first - timedelta(days=rng.randint(3, 30))},
                     f"I am buying the {product} for our trip to {place}."))
        for detail, (sentence, said, _) in TRIP.items():
            value = details[detail][i]
            rows.append(({**trip, "detail": detail, "value": value, "text": sentence.format(place=place, v=value),
                          "saved_on": first + timedelta(days=rng.randint(31, 90))},
                         said.format(place=place, v=value)))
    return rows


def _sessions(rng, customer_id, rows):
    """Group the memories into conversations of up to five statements, in the order of their dates."""
    rows, sessions = sorted(rows, key=lambda r: (r[0]["saved_on"], r[0]["text"])), []
    for first in range(0, len(rows), 5):
        part = rows[first:first + 5]
        session_id = f"{customer_id}-s{len(sessions) + 1:02d}"
        messages = [{"role": "user", "content": "Hello, I have a few things for my file."},
                    {"role": "assistant", "content": "Welcome back. Tell me, I am listening."}]
        for memory, said in part:
            memory["source_session"] = session_id
            messages += [{"role": "user", "content": said},
                         {"role": "assistant", "content": rng.choice(
                             ("Thank you, I have noted that.", "Good to know. Anything else?",
                              "Got it. What else can I do for you?", "Understood, that is in your file."))}]
        sessions.append({"session_id": session_id, "day": part[-1][0]["saved_on"], "messages": messages})
    return sessions


def _questions(rng, customer_id, memories, gaps, updated):
    """Six questions: two about updated facts, one of every other kind."""
    of = lambda topic: [m for m in memories if m["topic"] == topic]                       # noqa: E731
    found = []

    def add(kind, template, question, truth, needs, vocabulary, stale=()):
        found.append({"question_id": f"{customer_id}-{len(found) + 1}", "customer_id": customer_id, "kind": kind,
                      "template": template, "question": question, "truth": truth, "stale": list(stale),
                      "needs": [m["memory_id"] for m in needs], "vocabulary": list(vocabulary)})

    simple = sorted({m["topic"] for m in memories if m["topic"] in FACTS} - set(updated))
    for kind, topics in (("preference", rng.sample(simple, 1)), ("updated", rng.sample(updated, 2)),
                         ("not_known", rng.sample([t for t in gaps if t not in HINTED], 1))):
        for topic in topics:
            now = [m for m in of(topic) if m["current"]]
            add(kind, topic, FACTS[topic][6], now[0]["value"] if now else "not known", now, FACTS[topic][1],
                [m["value"] for m in of(topic) if not m["current"]])
    topic, asks_product = rng.choice(sorted(EVENTS)), rng.random() < 0.5
    event = rng.choice(of(topic))
    add("event", f"{topic}_{'product' if asks_product else 'detail'}",
        EVENTS[topic][4 if asks_product else 5].format(m=event["m"]), event["p" if asks_product else "d"], [event],
        PRODUCTS if asks_product else EVENTS[topic][1])
    detail, bought = rng.choice(sorted(TRIP)), rng.choice([m for m in of("trip") if m["detail"] == "product"])
    second = next(m for m in of("trip") if m["place"] == bought["place"] and m["detail"] == detail)
    add("two_memories", f"trip_{detail}", TRIP[detail][2].format(p=bought["p"]),
        second["value"].split(" 20")[0], [bought, second],
        {"month": MONTHS, "companion": COMPANIONS, "lodging": LODGING}[detail])
    if detail == "lodging":                               # "where did they sleep" also asks for the place
        found[-1]["place"] = bought["place"]
    return found


def make_customer(number, level="standard"):
    """One customer with sessions, memories and questions."""
    rng, customer_id = random.Random(f"{SEED}-{number}-{level}"), f"K{number:04d}"
    rows, gaps, updated = _facts(rng, LEVELS[level]["old_versions"])
    rows += _other_people(rng, LEVELS[level]["other_people"]) + _events(rng) + _trips(rng)
    sessions = _sessions(rng, customer_id, rows)
    memories = sorted((m for m, _ in rows), key=lambda m: (m["saved_on"], m["text"]))
    for i, memory in enumerate(memories, 1):
        memory.update(memory_id=f"{customer_id}-m{i:03d}", customer_id=customer_id)
    for memory in memories:                               # the day a newer version replaced it, or None
        newer = [m for m in memories if m["topic"] == memory["topic"] and m["version"] == memory["version"] + 1]
        memory["superseded_on"] = newer[0]["saved_on"] if not memory["current"] else None
    return {"customer_id": customer_id, "sessions": sessions, "memories": memories,
            "questions": _questions(rng, customer_id, memories, gaps, updated)}
