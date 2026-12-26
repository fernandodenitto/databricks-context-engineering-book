"""The prompts of the experiment of Chapter 5. Every arm starts with the same instructions and adds one thing.

    hand            the instructions as we would have written them on the first day
    one_rule        plus one sentence: which topic wins when a ticket has two
    three_typical   plus three examples with one topic each: the first that come to mind
    three_chosen    plus three examples from the border between two labels
    twelve          plus twelve examples, two per label, the three chosen ones included
    optimized       written by GEPA from labelled tickets, starting from `hand`
"""

import random

import triage_tickets
from triage_tickets import ORDER

LABELS = sorted(ORDER)                       # alphabetical, so that the prompt does not give the rule away

HAND = """You sort the support tickets of Lakeshore Outfitters, a gear shop in Denver.
Read the ticket and choose one label. The label decides which desk answers.

- damaged_item: something arrived broken, torn or stained
- product_question: the customer wants to know something about a product
- refund_status: the customer is waiting for money back
- shipping_delay: a parcel is late, lost or not moving
- sizing: a product does not fit, or the customer needs another size
- wrong_item: the shop sent something else than what was ordered

Answer with the label and nothing else."""

RULE = "If a ticket has two topics, choose the one that comes first in this list: {}."

# Which examples, by the place of their topics in the house rule. (0, 1) is a ticket with the first and the
# second topic, (4,) a ticket with the fifth topic only.
THREE_TYPICAL = [(0,), (2,), (4,)]
THREE_CHOSEN = [(0, 1), (2, 3), (4, 5)]
TWELVE = THREE_CHOSEN + [(1, 2), (3, 4), (0, 3), (1, 5), (2, 4), (3, 5), (4,), (5,), (5,)]


def pick(rows, wanted, order):
    """One labelled ticket for each entry of `wanted`. In every second one the winning topic is told last."""
    chosen = []
    for n, places in enumerate(wanted):
        topics = {order[p] for p in places}
        fitting = [r for r in rows if set(r["topics"].split("+")) == topics and r not in chosen]
        chosen.append(sorted(fitting, key=lambda r: told_first(r) == (n % 2 == 0), reverse=True)[0])
    return chosen


def told_first(row):
    """True if the topic that wins is the first one in the text."""
    opens = [s.split("{p}")[0] for s in triage_tickets.DEV[row["label"]][0]]
    body = row["body"].split(". ", 1)[1]                       # without the greeting
    return any(body.startswith(o) for o in opens if o)


def as_examples(rows, seed=5):
    """The section of the prompt that holds the examples, in a fixed random order."""
    rows = random.Random(seed).sample(rows, k=len(rows))
    return "## Examples\n\n" + "\n\n".join(f"Ticket: {r['body']}\nLabel: {r['label']}" for r in rows)


def system_prompts(order=ORDER, optimized=None):
    """{arm: system prompt}. The arm `optimized` exists once the optimizer has run."""
    train = triage_tickets.tickets("train", order)
    arms = {"hand": HAND, "one_rule": HAND + "\n" + RULE.format(", ".join(order))}
    for name, wanted in (("three_typical", THREE_TYPICAL), ("three_chosen", THREE_CHOSEN), ("twelve", TWELVE)):
        arms[name] = HAND + "\n\n" + as_examples(pick(train, wanted, order))
    if optimized:
        arms["optimized"] = optimized
    return arms


def messages_for(system, body):
    """The request for one ticket."""
    return [{"role": "system", "content": system}, {"role": "user", "content": "Ticket: " + body}]
