"""Decide where the answer is before you fetch anything: once with rules, once with a model.

    python chapters/10-up-front-or-just-in-time/router.py
"""

import pathlib
import re
import sys
from collections import Counter
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "shared")]

from route_questions import messages  # noqa: E402

ROUTES = ("documents", "record", "data", "clarify", "outside")

RECORD = re.compile(r"\b(O\d{6}|C\d{5})\b", re.IGNORECASE)
MEASURE = re.compile(r"\b(how many|revenue|average|share|top|most|highest|total|compare)\b", re.IGNORECASE)
PERIOD = re.compile(r"\b(20\d\d|this year|quarter)\b", re.IGNORECASE)
POLICY = re.compile(r"\b(ship|send|return|refund|warranty|point|wash|fee|deliver|match|claim)", re.IGNORECASE)
POINTS_AT = re.compile(r"\b(my order|the refund|it|best|last month|the spring)\b", re.IGNORECASE)


# ---------------------------------------------------------------------------- with rules
def route_by_rules(message):
    """The first rule that fits. An id beats everything else."""
    if RECORD.search(message):
        return "record"
    if MEASURE.search(message) and PERIOD.search(message):
        return "data"
    if POINTS_AT.search(message):
        return "clarify"
    if POLICY.search(message):
        return "documents"
    return "outside"


# ----------------------------------------------------------------------- the period, resolved
def month_before(today):
    """(first day, last day) of the last full month."""
    last = today.replace(day=1) - timedelta(days=1)
    return last.replace(day=1), last


def resolve(message, today):
    """What code can fix before anything is fetched: ids and dates."""
    found = {"ids": [i.upper() for i in RECORD.findall(message)]}
    if re.search(r"\blast month\b", message, re.IGNORECASE):
        found["period"] = month_before(today)
    elif re.search(r"\bthis year\b", message, re.IGNORECASE):
        found["period"] = (date(today.year, 1, 1), today)
    return found


# ---------------------------------------------------------------------------- with a model
ROUTER = """Sort one message to the assistant of a gear shop. Write one word.
documents: a policy or a care, fitting or safety guide answers it
record: it is about one order or one customer, and the message names the id
data: it asks for a number or a ranking over many orders, products or customers
clarify: a detail is missing, and different details lead to different answers
outside: neither the documents nor the data of the shop can answer it"""


def route_by_model(model, message):
    """(route, readable, tokens). A reply that is no route becomes `clarify`."""
    reply = model.ask([{"role": "system", "content": ROUTER},
                       {"role": "user", "content": message}],
                      max_tokens=500, temperature=0)
    said = [r for r in ROUTES if re.search(rf"\b{r}\b", reply["text"].lower())]
    readable = len(said) == 1
    used = reply["prompt_tokens"] + reply["completion_tokens"]
    return said[0] if readable else "clarify", readable, used


# ------------------------------------------------------------------------------- counting
def check(route, split):
    """(right, asked, {(expected, chosen): how many wrong})."""
    rows = messages(split)
    wrong = Counter((expected, route(m)) for m, expected in rows if route(m) != expected)
    return len(rows) - sum(wrong.values()), len(rows), dict(wrong)


if __name__ == "__main__":
    for split in sys.argv[1:] or ("dev", "test"):
        right, asked, wrong = check(route_by_rules, split)
        print(f"{split}: {right} of {asked} right")
        for (expected, chosen), n in sorted(wrong.items(), key=lambda row: (-row[1], row[0])):
            print(f"  {n} x {expected} sent to {chosen}")
