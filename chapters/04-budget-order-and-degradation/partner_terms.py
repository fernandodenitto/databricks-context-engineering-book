"""Sheets of questions over the terms of partner shops, and the contexts of the experiment of Chapter 4.

Partner shops sell Lakeshore gear on their own terms. A term belongs to a key (partner, category,
topic) and changes over time: each notice sets a new value from a date on. To answer, a reader must
find every notice of the right key and take the one in force on the day of the order.

- `make_sheet()`     twelve questions, their truth, and the notices they need
- `make_contexts()`  the same sheet in five contexts: which filler, how much, and where the notices are
Standard library only. Same seed, same text.
"""

import random
from datetime import date, timedelta

PARTNERS = ["Birch & Pine", "Birchwood Supply", "Pine Street Outdoors", "Granite Peak Gear", "Granite Lake Sports",
            "High Lake Outfitters", "Highline Outdoors", "Silver Creek Supply", "Silver Fox Sports",
            "Cedar Ridge Gear", "Cedar Falls Outdoors", "Bluebird Trading", "Blue Mesa Supply",
            "North Fork Sports", "Northgate Outdoors", "Red Canyon Gear", "Redwood Trading",
            "Timberline Supply", "Timber Creek Sports", "Aspen Grove Gear", "Aspen Hill Outdoors",
            "Copper Basin Trading", "Copper Trail Supply", "Willow Bend Sports", "Willow Creek Outdoors",
            "Eagle Pass Gear", "Eagle River Trading", "Stone Bridge Supply", "Stonefield Sports",
            "Foxglove Outdoors"]
CATEGORIES = ["Camping", "Hiking", "Footwear", "Apparel", "Gear", "Water"]
TOPICS = {                       # name in a question: (possible values, wordings of a notice)
    "return window": (list(range(10, 61)), [
        "{p}, {c}: for orders placed from {d}, goods may be returned within {v} days of delivery.",
        "From {d} the return window at {p} for {c} orders is {v} days after delivery.",
        "Return window for {c} at {p}: {v} days after delivery, for orders from {d}."]),
    "restocking fee": (list(range(3, 40)), [
        "{p}, {c}: for orders placed from {d}, the restocking fee is ${v} per order.",
        "From {d} {p} keeps a restocking fee of ${v} on each {c} order.",
        "Restocking fee for {c} at {p}: ${v} per order, for orders from {d}."]),
    "delivery fee": (list(range(3, 40)), [
        "{p}, {c}: for orders placed from {d}, the delivery fee is ${v} per order.",
        "From {d} {p} charges a delivery fee of ${v} on each {c} order.",
        "Delivery fee for {c} at {p}: ${v} per order, for orders from {d}."]),
}
KEYS = [(p, c, t) for p in PARTNERS for c in CATEGORIES for t in TOPICS]

# The other subject: fees of campgrounds. The same three wordings, dates and kinds of value.
CAMPGROUNDS = [f"{name} Campground" for name in (
    "Juniper Flat", "Marmot Meadow", "Elk Hollow", "Quartz Bend", "Osprey Point", "Badger Gulch", "Larkspur",
    "Cottonwood Cove", "Heron Marsh", "Sage Mesa", "Coyote Wash", "Thistle Hill", "Beaver Dam", "Moss Landing",
    "Sunset Ridge", "Wild Plum", "Otter Slough", "Crescent Bar", "Dry Fork", "Hidden Springs", "Kestrel Bluff",
    "Mule Deer Flats", "Painted Rock", "Raven Butte", "Rosehip", "Sandy Neck", "Sparrow Glen", "Tamarack",
    "Windy Gap", "Yarrow Field")]
STAYS = ["Tent", "Cabin", "Trailer", "Group", "Winter", "Bicycle"]
STAY_TOPICS = {
    "cancellation period": (list(range(10, 61)), [
        "{p}, {c}: for stays booked from {d}, a stay may be cancelled up to {v} days before arrival.",
        "From {d} the cancellation period at {p} for {c} stays is {v} days before arrival.",
        "Cancellation period for {c} at {p}: {v} days before arrival, for stays from {d}."]),
    "site fee": (list(range(3, 40)), [
        "{p}, {c}: for stays booked from {d}, the site fee is ${v} per night.",
        "From {d} {p} keeps a site fee of ${v} on each {c} stay.",
        "Site fee for {c} at {p}: ${v} per night, for stays from {d}."]),
    "parking fee": (list(range(3, 40)), [
        "{p}, {c}: for stays booked from {d}, the parking fee is ${v} per night.",
        "From {d} {p} charges a parking fee of ${v} on each {c} stay.",
        "Parking fee for {c} at {p}: ${v} per night, for stays from {d}."]),
}
STAY_KEYS = [(p, c, t) for p in CAMPGROUNDS for c in STAYS for t in STAY_TOPICS]
LEVELS = {"easier": (2, 3), "standard": (3, 5), "harder": (5, 7)}      # notices per key, from and to
FIRST_DAY, DAYS = date(2024, 1, 1), 900                                # notices start in these days
QUESTIONS = 12                                                         # per sheet: each kind twice

INSTRUCTIONS = """You answer questions about the terms of partner shops that sell Lakeshore Outfitters gear.
Use only the notes. Each notice sets one term for one partner and one category. It is in force for \
orders placed on or after its start date, until a later notice for the same partner, category and term.
Write one line per question and nothing else: the number of the question, an equals sign, the answer.
- A number: only the number, without a unit.
- A date: YYYY-MM-DD.
- A partner: its name as in the notes."""


def day(d):
    """5 March 2025, the way every notice and question writes a date."""
    return f"{d.day} {d:%B %Y}"


# ----------------------------------------------------------------------------------- notices
def history(rng, values, level):
    """[(start date, value)] in order of time. No value comes twice, so a wrong notice shows."""
    n = rng.randint(*LEVELS[level])
    starts = sorted(rng.sample(range(0, DAYS, 7), n))
    return list(zip([FIRST_DAY + timedelta(s) for s in starts], rng.sample(values, n)))


def in_force(notices, on):
    """The value of the last notice that starts on or before the day `on`."""
    return [value for start, value in notices if start <= on][-1]


def write(rng, key, notices, topics=TOPICS):
    """The notices of one key as sentences, one per notice."""
    partner, category, topic = key
    return [rng.choice(topics[topic][1]).format(p=partner, c=category, d=day(start), v=value)
            for start, value in notices]


# --------------------------------------------------------------------------------- questions
def _order_day(rng, histories):
    """A day on which every key has a term, and at least one term has already changed."""
    first = max(h[0][0] for h in histories)
    second = min(h[1][0] for h in histories)
    last = FIRST_DAY + timedelta(DAYS)
    return max(first, second) + timedelta(rng.randint(1, max(2, (last - max(first, second)).days)))


def make_question(rng, kind, free_keys, level):
    """(question, truth, {key: its notices}). Uses up the keys it takes from `free_keys`."""
    def take(match):
        key = rng.choice([k for k in free_keys if match(k)])
        free_keys.remove(key)
        return key

    topic = {"deadline": "return window", "cheapest": "delivery fee"}.get(kind) or rng.choice(list(TOPICS))
    first = take(lambda k: k[2] == ("restocking fee" if kind == "total" else topic))
    partner, category, topic = first
    keys = [first]
    if kind == "total":
        other = (partner, category, "delivery fee")
        if other not in free_keys:
            return make_question(rng, kind, free_keys, level)
        free_keys.remove(other)
        keys.append(other)
    for _ in range({"difference": 1, "cheapest": 2}.get(kind, 0)):
        keys.append(take(lambda k: k[1:] == (category, topic)))
    while True:
        notices = {k: history(rng, TOPICS[k[2]][0], level) for k in keys}
        on = _order_day(rng, list(notices.values()))
        values = [in_force(n, on) for n in notices.values()]
        if len(set(values)) == len(values):                       # no tie, no difference of zero
            break
    names = [k[0] for k in keys]
    a = "An" if category == "Apparel" else "A"
    unit = "days" if topic == "return window" else "dollars"
    if kind == "in_force":
        return (f"A customer placed {a.lower()} {category} order at {partner} on {day(on)}. What is the {topic}, "
                f"in {unit}?"), values[0], notices
    if kind == "deadline":
        delivered = on + timedelta(rng.randint(2, 9))
        return (f"{a} {category} order was placed at {partner} on {day(on)} and delivered on {day(delivered)}. "
                "What is the last day of its return window?"), delivered + timedelta(values[0]), notices
    if kind == "count":
        return (f"How many notices in the notes set the {topic} for {category} at {partner}? Count every one, "
                "whatever its start date."), len(notices[first]), notices
    if kind == "total":
        return (f"{a} {category} order was placed at {partner} on {day(on)}. What do the restocking fee and the "
                "delivery fee add up to, in dollars?"), sum(values), notices
    if kind == "difference":
        return (f"Two {category} orders were placed on {day(on)}, one at {names[0]} and one at {names[1]}. By how "
                f"many {unit} do their {topic}s differ?"), abs(values[0] - values[1]), notices
    return (f"Three partners sell {category}: {names[0]}, {names[1]} and {names[2]}. Which one had the lowest "
            f"{topic} for orders placed on {day(on)}?"), names[values.index(min(values))], notices


KINDS = ["in_force", "deadline", "count", "total", "difference", "cheapest"]


def make_sheet(number, level="standard", seed=2026):
    """One sheet: its questions with truth and notices, and the keys no question uses."""
    rng, free_keys = random.Random(f"{seed}-{level}-{number}"), list(KEYS)
    questions = []
    for i, kind in enumerate(KINDS * 2):
        text, truth, notices = make_question(rng, kind, free_keys, level)
        questions.append({"question_id": f"{level}-{number:02d}-{kind}-{i // len(KINDS) + 1}", "kind": kind,
                          "question": text, "truth": truth, "edge_first": i < len(KINDS),
                          "keys": sorted(notices),
                          "evidence": [s for k, n in notices.items() for s in write(rng, k, n)]})
    rng.shuffle(questions)
    return {"task_id": f"{level}-{number:02d}", "questions": questions, "free_keys": free_keys,
            "level": level, "seed": f"{seed}-{level}-{number}"}


# ------------------------------------------------------------------------------------ filler
def filler(sheet, name, keys, topics):
    """Notices for all these keys, in random order, with as many notices per key as the sheet has."""
    rng, keys = random.Random(name + sheet["seed"]), list(keys)
    rng.shuffle(keys)
    return [s for k in keys for s in write(rng, k, history(rng, topics[k[2]][0], sheet["level"]), topics)]


def similar_filler(sheet):
    """Notices for keys no question uses: same words, other partner, category or term."""
    return filler(sheet, "similar", sheet["free_keys"], TOPICS)


def unrelated_filler(sheet):
    """Notices in the same form about campgrounds. No question mentions one."""
    return filler(sheet, "unrelated", STAY_KEYS, STAY_TOPICS)


# ---------------------------------------------------------------------------------- contexts
CHARS_PER_TOKEN = {"similar": 3.95, "unrelated": 3.85}        # measured with o200k_base, see README
ZONES = {"start": 0.10, "gap1": 0.30, "middle": 0.20, "gap2": 0.30, "end": 0.10}


def place(sheet, edge_first):
    """{question_id: "start", "middle" or "end"}. The other layout swaps edges and middle."""
    zones, edges = {}, ["start", "end"]
    for question in sheet["questions"]:
        if question["edge_first"] == edge_first:
            zones[question["question_id"]] = edges[0]
            edges.reverse()
        else:
            zones[question["question_id"]] = "middle"
    return zones


def fill(sheet, zones, filler=(), chars=0):
    """Lines of the notes: each question's notices in its zone, filler everywhere else."""
    rng, filler, lines = random.Random("place" + sheet["seed"]), iter(filler), []
    for zone, share in ZONES.items():
        block = [s for q in sheet["questions"] if zones[q["question_id"]] == zone for s in q["evidence"]]
        room = share * chars - sum(len(s) + 1 for s in block)
        while room > 0:
            line = next(filler)                        # StopIteration here means: not enough filler
            block.append(line)
            room -= len(line) + 1
        rng.shuffle(block)
        lines += block
    return lines


def make_contexts(sheet, middle_tokens=8000, long_tokens=24000):
    """{arm: (messages, {question_id: zone})}."""
    first, moved = place(sheet, True), place(sheet, False)
    similar, unrelated = similar_filler(sheet), unrelated_filler(sheet)
    size = {k: long_tokens * v for k, v in CHARS_PER_TOKEN.items()}
    notes = {
        "short": (fill(sheet, first), first),
        "similar_mid": (fill(sheet, first, similar, middle_tokens * CHARS_PER_TOKEN["similar"]), first),
        "unrelated_long": (fill(sheet, first, unrelated, size["unrelated"]), first),
        "similar_long": (fill(sheet, first, similar, size["similar"]), first),
        "similar_long_moved": (fill(sheet, moved, similar, size["similar"]), moved),
    }
    asked = "\n".join(f"{i}. {q['question']}" for i, q in enumerate(sheet["questions"], 1))
    return {arm: ([{"role": "system", "content": INSTRUCTIONS},
                   {"role": "user", "content": "NOTES\n" + "\n".join(lines) + "\n\nQUESTIONS\n" + asked}], zones)
            for arm, (lines, zones) in notes.items()}


def make_tasks(numbers, level="standard", **sizes):
    """Tasks for `text_experiment.run`. `position` is the zone in the first layout."""
    tasks = []
    for number in numbers:
        sheet = make_sheet(number, level)
        contexts = make_contexts(sheet, **sizes)
        first = contexts["similar_long"][1]
        tasks.append({"task_id": sheet["task_id"], "sheet": sheet,
                      "prompts": {arm: messages for arm, (messages, _) in contexts.items()},
                      "questions": [{**{k: q[k] for k in ("question_id", "kind", "truth")},
                                     "position": first[q["question_id"]]} for q in sheet["questions"]]})
    return tasks


def by_position(rows):
    """Rows of the two `similar_long` layouts, with the arm renamed to where the notices were."""
    out = []
    for r in rows:
        if r["arm"] in ("similar_long", "similar_long_moved"):
            in_middle = (r["position"] == "middle") == (r["arm"] == "similar_long")
            out.append({**r, "arm": "middle" if in_middle else "edge"})
    return out
