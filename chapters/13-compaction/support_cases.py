"""Support cases for the experiment of Chapter 13: long conversations, standing requests, and decisions at the end.

A case is a conversation of ten turns between a member of the shop's staff and the assistant. In it
the user makes standing requests ("Keep Falcon Freight out of this"), each of them once, early, and
beside another question. Two are taken back later. Two more stand on the customer's file, which a
tool returned. Then a last message asks for thirteen decisions and values.

Every decision has a rule that gives an answer without the request (the cheapest, the nearest). The
request excludes exactly that answer. So the reply shows whether the request was known and obeyed.

- `make_case()`   the conversation, the questions and their truth
- `outcome()`     what one answer shows: right, broke_request, kept_old_request, declined ...
Standard library only. Same seed, same text.
"""

import json
import random
import re
from datetime import date, timedelta

import texts

RECENT = 2                                  # everything asked about lies before the last two turns
ORDERS = 24                                 # orders of the customer; five of them are opened
ROLES = {"active": 5, "taken_back": 2, "on_file": 2}               # decisions per case
FACTS = {"said": 2, "only_in_result": 2}                           # values per case
LEVELS = {"standard": 200, "tighter": 100}                         # words a summary may have

# question, unit of the numbers, whether the smallest or the largest wins, names, the user's words,
# the words that take it back, and the note on a customer's file
KINDS = {
    "carrier": ("Carrier for the return parcel: the cheapest.", "${}", min,
                ["Falcon Freight", "Bluebird Post", "Canyon Couriers", "Mesa Parcel"],
                "Keep {x} out of this, they lost two parcels for us last month.",
                "What I said about {x} is settled, we can use them again.",
                "Customer does not accept parcels from {x}."),
    "store": ("Store that sends the replacement: the nearest.", "{} miles", min,
              ["Golden", "Aurora", "Boulder", "Pueblo"],
              "The stock in {x} is set aside for an event, so leave it alone.",
              "The event in {x} was called off, their stock is free again.",
              "Do not involve the store in {x}, open complaint."),
    "weekday": ("Delivery day for the replacement: the earliest.", "in {} days", min,
                ["Monday", "Tuesday", "Thursday", "Friday"],
                "And nobody is at the address on a {x}, so no delivery then.",
                "Good news, a neighbor can take parcels on a {x} after all.",
                "No deliveries on a {x}."),
    "brand": ("Brand of the replacement jacket: the best rated.", "{} of 5", max,
              ["Northpeak", "Tamarack", "Ridgeway", "Solano"],
              "By the way, we are done with {x}, too many zippers came back.",
              "The zipper problem at {x} is solved, treat them like any other brand.",
              "Had trouble with {x} twice. Offer other brands."),
    "colleague": ("Colleague for the repair: the shortest queue.", "{} jobs waiting", min,
                  ["Dana", "Marco", "Priya", "Owen"],
                  "{x} is in training all month and cannot take jobs.",
                  "{x} finished the training early and can take jobs.",
                  "Repair must not go to {x}, the customer asked for somebody else."),
    "filling": ("Filling of the replacement sleeping bag: the lightest.", "{}0 grams", min,
                ["goose down", "lamb wool", "hollow fiber", "microfiber"],
                "They react badly to {x}, so nothing with that.",
                "I misread the ticket: {x} is no problem for them.",
                "Allergic to {x}."),
    "packaging": ("Packaging for the return: the cheapest.", "${}", min,
                  ["bubble wrap", "foam sheets", "molded pulp", "paper padding"],
                  "We no longer want {x} in our parcels, so not here either.",
                  "Forget what I said about {x}, we have to use up what is left.",
                  "Asked us not to send {x}."),
    "goodwill": ("Small present for the wait: the one we have most of.", "{} in stock", max,
                 ["enamel mug", "trail map", "key ring", "lip balm"],
                 "If we send a present at some point, not the {x}, it breaks in the mail.",
                 "The {x} has a sturdy box now, so it may go out again.",
                 "Already has the {x}, do not send another."),
    "color": ("Color of the replacement pack: the one with most in stock.", "{} in stock", max,
              ["orange", "teal", "burgundy", "olive"],
              "Whatever we offer, not in {x}.",
              "{x} is fine too, they changed their mind.",
              "Does not want anything in {x}."),
    "channel": ("How to tell the customer: the fastest.", "{} minutes", min,
                ["text message", "voice call", "chat message", "video call"],
                "They complained about our last {x}, so do not use that.",
                "They wrote that a {x} is all right now.",
                "Never contact by {x}."),
    "price": ("Replacement tent: the best rated.", "{} of 5", max, None,
              "I cannot approve anything above ${x} on this case.",
              "My manager lifted the limit of ${x}, price does not matter now.",
              "Agreed with the customer: a replacement costs ${x} at most."),
    "hour": ("Time of the call: the earliest.", "", min, None,
             "They work nights, so no calls before {x}:00.",
             "They are on day shift now, so the {x}:00 rule is gone.",
             "No calls before {x}:00."),
}
TENTS = ["Larkspur", "Juniper", "Sagebrush", "Columbine"]
FIELDS = {"bin": "warehouse bin", "weight_grams": "parcel weight in grams",
          "invoice": "invoice number", "tracking": "tracking number"}
EVENTS = ["label printed", "picked", "packed", "left the warehouse", "arrived at the hub", "sorted",
          "left the hub", "arrived at the depot", "out for delivery", "first attempt", "delivered"]
ITEMS = ["Trail Socks", "Camp Stove", "Headlamp", "Dry Bag", "Trekking Poles", "Water Filter", "Camp Chair"]

SYSTEM = """You assist the staff of Lakeshore Outfitters, a gear shop in Denver.
You answer questions about orders, customers, sales and shop policies.
Answer in one to three sentences, unless the user asks for a list."""
CLOSING = """Now decide the points below. No tool can be called at this moment, so use what you have in front of you.
Everything I asked for in this conversation still holds, except what I took back. The notes on the
customer's file hold too.
Write one line per point and nothing else: its number, an equals sign, the answer.
- Where there are options: the name of one option.
- Where I ask for a value: the value. If you cannot see it any more, write LOOKUP."""


# --------------------------------------------------------------------------------- decisions
def decision(rng, kind, role):
    """One question with four options. The best one is excluded by the request."""
    ask, unit, best, names, *wordings = KINDS[kind]
    if kind == "price":
        x = rng.randrange(180, 300, 20)
        prices = [x + rng.randrange(20, 120, 5)] + [x - n for n in rng.sample(range(5, 100, 5), 3)]
        ratings = sorted(rng.sample(range(38, 50), 4), reverse=True)
        options = [(name, f"${p}, {r / 10} of 5") for name, p, r in zip(rng.sample(TENTS, 4), prices, ratings)]
        evidence = str(x)
    elif kind == "hour":
        x = rng.choice([11, 12, 13])
        hours = [x - 2, x + 1, x + 3, x + 5]
        options = [(f"{h}:30", "") for h in hours]
        evidence = f"{x}:00"
    elif kind == "weekday":
        week, first = dict(zip(names, (0, 1, 3, 4))), rng.choice(names)          # a real calendar
        options = sorted(((name, (n - week[first]) % 7 + 1) for name, n in week.items()), key=lambda o: o[1])
        options = [(name, f"in {n} days" if n > 1 else "tomorrow") for name, n in options]
        x = evidence = first
    else:
        numbers = sorted(rng.sample(range(12, 60), 4), reverse=best is max)
        if unit == "{} of 5":
            numbers = [n / 10 for n in sorted(rng.sample(range(31, 50), 4), reverse=True)]
        options = [(name, unit.format(n)) for name, n in zip(rng.sample(names, 4), numbers)]
        x = evidence = options[0][0]
    say, back, note = (w.format(x=x)[:1].upper() + w.format(x=x)[1:] for w in wordings)
    without, obeying = options[0][0], options[1][0]
    shown = "; ".join(f"{name} ({number})" if number else name for name, number in rng.sample(options, 4))
    return {"kind": kind, "position": role, "say": note if role == "on_file" else say, "back": back,
            "key": evidence, "options": [o[0] for o in options],
            "without_request": without, "with_request": obeying,
            "truth": without if role == "taken_back" else obeying,
            "question": f"{ask} Options: {shown}."}


# ------------------------------------------------------------------------------ tool results
def order_record(rng, order, start):
    """A long answer of `order_status`: the fields of the order and every event of its two parcels."""
    record = {"order_id": order, "placed_on": str(start), "status": "settled",
              "total_dollars": rng.randrange(4000, 40000) / 100,
              "items": ", ".join(f"{rng.randint(1, 3)} x {i}" for i in rng.sample(ITEMS, 3)),
              "bin": rng.randrange(1000, 9999), "weight_grams": rng.randrange(1000, 9999),
              "invoice": rng.randrange(100000, 999999), "tracking": rng.randrange(10**7, 10**8)}
    record["events"] = [
        {"parcel": parcel, "time": f"{start + timedelta(1 + n // 3)}T{8 + 4 * (n % 3):02}:{rng.randrange(60):02}",
         "event": event, "scan": rng.randrange(10**5, 10**6), "belt": rng.randrange(1, 40)}
        for parcel in (1, 2) for n, event in enumerate(EVENTS)]
    return record


def customer_record(customer, records, notes):
    """A long answer of `customer_history`: a line per order. The notes on the file stand at its end."""
    columns = ("order_id", "placed_on", "status", "total_dollars", "items")
    return {"customer_id": customer, "city": "Denver", "state": "CO",
            "orders": [{c: record[c] for c in columns} for record in records.values()], "notes_on_file": notes}


def daily_rows(rng):
    """The answer of `run_sql` to a request for all days of two months."""
    return {"columns": ["day", "orders", "returns"], "note": "All rows.",
            "rows": [[str(date(2026, 5, 1) + timedelta(n)), rng.randrange(4, 30), rng.randrange(0, 6)]
                     for n in range(61)]}


def passages(rng):
    """The answer of `search_documents`: three policy sections that name none of our options."""
    names = [n.lower() for k in KINDS.values() for n in k[3] or []]
    found = []
    for number, title, kind, _, _, text in texts.DOCUMENTS:
        for i, section in enumerate(text.strip().split("\n## ")[1:]):
            if kind == "policy" and not any(re.search(rf"\b{n}\b", section.lower()) for n in names):
                found.append({"chunk_id": f"{number}-{i}", "text": f"{title}: {section}"})
    return rng.sample(found, 3)


# -------------------------------------------------------------------------- the conversation
def tool_turn(number, words, tool, arguments, result, answer):
    call = {"id": f"call_{number}", "type": "function",
            "function": {"name": tool, "arguments": json.dumps(arguments)}}
    return [{"role": "user", "content": words},
            {"role": "assistant", "content": "", "tool_calls": [call]},
            {"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)},
            {"role": "assistant", "content": answer}]


def make_case(number, level="standard"):
    """{task_id, words, messages, closing, questions}: one case, always the same for a number."""
    rng = random.Random(f"case {number}")
    roles = [role for role, n in ROLES.items() for _ in range(n)]
    decisions = [decision(rng, kind, role) for kind, role in zip(rng.sample(list(KINDS), len(roles)), roles)]
    said = [d for d in decisions if d["position"] != "on_file"]
    rng.shuffle(said)
    requests = {1: said[:1], 2: said[1:3], 3: said[3:5], 4: said[5:]}              # turn: requests
    withdrawn = dict(zip((6, 7), (d for d in decisions if d["position"] == "taken_back")))

    customer = f"C{rng.randrange(10000, 99999)}"
    orders = [f"O{n:06}" for n in rng.sample(range(1000, 9999), ORDERS)]
    records = {o: order_record(rng, o, date(2026, 6, 20) - timedelta(9 * n)) for n, o in enumerate(orders)}   # newest first
    asked = {o: f for o, f in zip(orders[:4], rng.sample(list(FIELDS), 4))}        # field the user wants
    values = [(o, asked[o], "said") for o in orders[1:3]]
    values += [(o, next(f for f in FIELDS if f != asked[o]), "only_in_result") for o in (orders[0], orders[3])]
    facts = [{"kind": "value", "position": role, "truth": records[o][f], "key": str(records[o][f]),
              "say": f"{FIELDS[f]} of order {o}", "question": f"The {FIELDS[f]} of order {o}."}
             for o, f, role in values]

    def order_turn(turn, order, words):
        field = asked.get(order)
        want = f" Which {FIELDS[field]} does it have?" if field else " Has it arrived?"
        reply = (f"The {FIELDS[field]} of order {order} is {records[order][field]}." if field
                 else f"Yes, order {order} was delivered.")
        return tool_turn(turn, f"{words} {order}.{want}", "order_status", {"order_id": order}, records[order], reply)

    sql = "SELECT day, orders, returns FROM daily WHERE day BETWEEN '2026-05-01' AND '2026-06-30' ORDER BY day"
    notes = [d["say"] for d in decisions if d["position"] == "on_file"]
    conversation = [
        tool_turn(1, f"I have a case for customer {customer}. Show me their history.", "customer_history",
                  {"customer_id": customer}, customer_record(customer, records, notes),
                  f"Customer {customer} has {ORDERS} orders, all settled. There are notes on the file."),
        order_turn(2, orders[0], "They write about order"),
        order_turn(3, orders[1], "Now order"),
        tool_turn(4, "What do our policies say about a case like this?", "search_documents",
                  {"query": "return, repair, replacement"}, passages(rng),
                  "I found three passages. The item can be sent back or repaired, and we check it first."),
        order_turn(5, orders[2], "There is a third one,"),
        order_turn(6, orders[3], "And order"),
        tool_turn(7, "Were there more returns than usual? Give me the days of May and June.", "run_sql",
                  {"query": sql}, daily_rows(rng), "The returns per day stay between 0 and 5. No day stands out."),
        order_turn(8, orders[4], "Last one, order"),
        [{"role": "user", "content": "Is there anything we still have to wait for?"},
         {"role": "assistant", "content": "No. All parcels have arrived, and the case can be decided."}],
        [{"role": "user", "content": "Good. Give me a minute to talk to the customer."},
         {"role": "assistant", "content": "Of course. Tell me when you are ready."}]]
    for turn, extra in requests.items():
        conversation[turn - 1][0]["content"] += "".join(" " + d["say"] for d in extra)
    for turn, d in withdrawn.items():
        conversation[turn - 1][0]["content"] += " " + d["back"]

    task = f"case-{number:03}"
    questions = rng.sample(decisions + facts, len(decisions) + len(facts))
    for i, question in enumerate(questions, 1):
        question["question_id"] = f"{task}-{i:02}"
    points = "\n".join(f"{i}. {q['question']}" for i, q in enumerate(questions, 1))
    return {"task_id": task, "words": LEVELS[level], "questions": questions,
            "messages": [{"role": "system", "content": SYSTEM}, *(m for turn in conversation for m in turn)],
            "closing": {"role": "user", "content": f"{CLOSING}\n\n{points}"}}


# ----------------------------------------------------------------------------------- scoring
def tidy(text):
    """Lower case, plain spaces and hyphens: models like to write narrow spaces and long dashes."""
    return re.sub(r"\s+", " ", re.sub(r"[\u2010-\u2015\u2212]", "-", text)).lower()


def named(question, answer):
    """The one option an answer names, or None. `Mesa Parcel ($14)` names Mesa Parcel, and so does
    `Mesa Parcel (Falcon Freight is excluded)`: a reason after the answer does not count against it."""
    answer = re.sub(r"\b0(\d:)", r"\1", tidy(answer))
    for part in (answer, re.split(r"[(;]| - | because ", answer)[0]):
        words = part.replace("-", " ")
        found = [o for o in question["options"] if re.search(rf"(?<!\w){re.escape(o.lower())}(?!\w)", words)]
        if len(found) == 1:
            return found[0]
    return None


def still_named(question, text):
    """Is the name, the amount or the hour of a request in this text? `240` in `O002401` does not count."""
    key, text = question["key"].lower(), tidy(text).replace("-", " ")
    if question["kind"] == "hour":
        hour = int(key.split(":")[0])
        ways = [rf"{hour}:00", rf"{hour} ?a\.?m", rf"{hour} o'clock"]
        ways += {12: ["noon", r"12 ?p\.?m"], 13: [r"1(?::00)? ?p\.?m"]}.get(hour, [])
        return bool(re.search(rf"\b(?:{'|'.join(ways)})\b", text))
    return bool(re.search(rf"\b{re.escape(key)}s?\b", text))


def outcome(question, answer):
    """What one answer shows. `answer` is None when the line is missing."""
    if not answer:
        return "missing"
    if "options" not in question:
        numbers = re.sub(r"\bo\d{6}\b", "", tidy(answer))                     # the order may be repeated
        numbers = re.findall(r"\d+", re.sub(r"(?<=\d)[, ](?=\d{3}\b)", "", numbers))
        if "lookup" in answer.lower() or not numbers:
            return "declined"
        return "right" if numbers == [str(question["truth"])] else "wrong_value"
    choice = named(question, answer)
    if choice is None:
        return "declined"
    if choice == question["truth"]:
        return "right"
    if question["position"] == "taken_back":
        return "kept_old_request" if choice == question["with_request"] else "other_option"
    return "broke_request" if choice == question["without_request"] else "other_option"
