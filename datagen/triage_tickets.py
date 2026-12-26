"""Support tickets for the prompt experiment (Chapter 5).

The 120 tickets of `texts.py` have one topic each, and their wording gives the label away: any prompt
that names the labels does well, so there is nothing to compare. These tickets come in two kinds:

- `clear`       one topic, told in two sentences
- `borderline`  two topics about two products. The shop wants one label, and a house rule says which

The house rule is `ORDER`: the topic that stands first in it wins. Nobody can derive it from a ticket.
Development tickets and held-out tickets share the rule and share no sentence about a topic.
Standard library only. Same seed, same tickets. Nothing here changes what `texts.py` returns.
"""

import random
from itertools import combinations

import shop

SEED = 2026

# The rule Lakeshore invented for its desks: what runs out of time first goes first. A lost parcel can only be
# traced for a few days, and damage must be reported to the carrier soon. A question can wait.
ORDER = ("shipping_delay", "damaged_item", "refund_status", "wrong_item", "sizing", "product_question")
# Used only if the pilot shows that the model guesses ORDER by itself: the first five in reverse.
OTHER_ORDER = ORDER[4::-1] + ORDER[5:]
ORDERS = {"standard": ORDER, "reversed": OTHER_ORDER}

SIZED = {"Footwear", "Apparel"}        # only these can fail to fit, and only the others arrive cracked or bent

# topic: (sentences that open the topic, sentences that add to it)
DEV = {
    "shipping_delay": (
        ["The parcel with the {p} was due on Monday and never came.",
         "Tracking for the {p} stopped moving a week ago.",
         "I am still waiting for the {p} I ordered at the start of the month.",
         "The carrier says it delivered the {p}, and nothing reached my door.",
         "The delivery date for the {p} passed four days ago."],
        ["I was at home all day.", "The status page shows no new date.", "I leave on a trip soon."]),
    "damaged_item": (
        ["The {p} came out of the box with a long crack.",
         "Part of the {p} was torn when I unpacked it.",
         "The {p} arrived bent on one side.",
         "I opened the package and found a hole in the {p}.",
         "Something on the {p} was broken on arrival."],
        ["I have photos of it.", "The box itself looked fine.", "I have not used it at all."]),
    "refund_status": (
        ["I sent the {p} back two weeks ago and have not seen my money.",
         "You promised a refund for the {p} and my bank shows nothing.",
         "My return of the {p} was received, but the refund is still open.",
         "Only half of the money for the returned {p} reached my account.",
         "I returned the {p} last month and nobody has paid me back."],
        ["I paid by card.", "The return receipt is in my inbox.", "This is my second message about it."]),
    "wrong_item": (
        ["I ordered the {p} and got something else.",
         "The box said {p} and held another product.",
         "You sent me somebody else's order in place of the {p}.",
         "The {p} on my invoice is not what I found in the parcel.",
         "I asked for the {p} in blue and received green."],
        ["What I got is still sealed.", "My confirmation email shows the right one.", "I can send it back."]),
    "sizing": (
        ["The {p} turned out too tight in my usual size.",
         "I need the {p} one size up.",
         "The {p} I bought felt far too loose.",
         "The size of the {p} does not match your chart at all.",
         "My usual size in the {p} came out too narrow."],
        ["The tags are still on.", "Other brands fit me fine in this size.", "I only tried it on indoors."]),
    "product_question": (
        ["What is the weight of the {p}?",
         "Can I use the {p} in heavy rain?",
         "How do I clean the {p}?",
         "Which material did you use for the {p}?",
         "Would the {p} do for a two-week trip?"],
        ["The product page does not say.", "I am new to this.", "I want to be sure before I go."]),
}
HELD_OUT = {
    "shipping_delay": (
        ["My {p} should have been here last Thursday.",
         "There has been no scan of the parcel with the {p} for nine days.",
         "I paid for express delivery of the {p} and it is five days late.",
         "The courier left a note about the {p}, but the depot cannot find the parcel.",
         "The parcel with the {p} has been sitting in the same sorting center since the weekend.",
         "I never received a tracking number for the {p}, and three weeks have gone by.",
         "The estimate for the {p} has moved back three times now.",
         "The app has said since Tuesday that the {p} will come today."],
        ["Nobody in the building has it.", "The carrier told me to ask you.", "The trip it was meant for is on Friday.",
         "The hotline kept me on hold.", "Your email promised five working days."]),
    "damaged_item": (
        ["When I unpacked the {p}, a piece fell off.",
         "The {p} reached me with a deep dent.",
         "The {p} had a broken part before I had even tried it out.",
         "The {p} must have been crushed on the way and came out of shape.",
         "There is a rip in the {p} that was there from the first minute.",
         "The {p} showed up scratched all over.",
         "The wrapping looked fine, and the {p} inside had a burn mark.",
         "I took the {p} out of the wrapping and saw water damage."],
        ["I kept the packaging.", "The courier saw it too.", "It cannot be repaired.",
         "Everything else in the parcel was intact.", "I can send pictures."]),
    "refund_status": (
        ["The money for the {p} I gave back has not arrived.",
         "Your warehouse has had my returned {p} for twelve days, and my account is unchanged.",
         "I got an email about a refund for the {p}, and then nothing happened.",
         "The amount you paid back for the {p} is lower than the price I paid.",
         "I brought the {p} back to the store in May and still wait for the credit.",
         "The refund for the {p} is marked as sent, but the bank cannot find it.",
         "How long does a refund take? I returned the {p} three weeks ago.",
         "I was told I would be paid back for the {p} within a week, which was ten days ago."],
        ["The card is still valid.", "I can forward the confirmation of the return.",
         "I have asked about this before.", "Please tell me the exact amount.", "My bank has checked twice."]),
    "wrong_item": (
        ["The label on the parcel was mine, but there was no {p} inside, just a different article.",
         "I did not order what you sent, I ordered the {p}.",
         "I received a different model of the {p} than the one on my receipt.",
         "In place of the {p} I found two of something I do not need.",
         "Your packer mixed up my {p} with another article.",
         "I paid for the {p}, and a completely different thing was in the wrapping.",
         "The color of the {p} is not the one I chose.",
         "The packing slip lists the {p}, the contents say otherwise."],
        ["The article number does not match either.", "I have not opened the inner bag.",
         "I can bring it to the store.", "Somebody else is probably missing it.", "It was meant as a present."]),
    "sizing": (
        ["The size I always take is too small in the {p}.",
         "I would like to swap the {p} for a larger one.",
         "The cut of the {p} is much wider than I expected.",
         "Between two sizes of the {p} I picked the wrong one.",
         "My size in the {p} is more like a size for children.",
         "I cannot close the {p}, it is that narrow.",
         "I have room for two in the {p}, so I need a smaller one.",
         "My brother can wear the {p}, on me everything is too long."],
        ["I followed the chart.", "It has not been worn outside.", "My old pair had the same number.",
         "I would rather exchange it than return it.", "It is for a tall person."]),
    "product_question": (
        ["Can I take the {p} out in temperatures below zero?",
         "Do you sell a repair kit for the {p}?",
         "How small can I pack the {p}?",
         "Will there be a new version of the {p} next year?",
         "Did you use recycled material for the {p}?",
         "What is the best way to store the {p} over the winter?",
         "Could a beginner use the {p}?",
         "Where do I find a list of spare parts for the {p}?"],
        ["I could not find it in the manual.", "A friend is asking too.", "I want to use it in the mountains.",
         "I am comparing a few brands.", "Your store staff was not sure."]),
}
OPENINGS = ["Hello.", "Hi there.", "Good morning.", "Hi."]
TURNS = ["There is a second thing.", "Something else while I am writing.", "One more point.", "And on another matter."]
CLOSINGS = ["Thank you.", "Thanks for your help.", "Best regards.", "Please get back to me."]


def _product(rng, topic, taken=()):
    """The name of a product that fits the topic and is not used yet."""
    names = [n for _, n, category, _, _ in shop.PRODUCTS
             if n not in taken and (topic != "sizing" or category in SIZED)
             and (topic != "damaged_item" or category not in SIZED)]
    return rng.choice(names)


def clear(rng, words, topic, n):
    """One topic, two sentences about it. `n` chooses the sentences."""
    opens, adds = words[topic]
    product = _product(rng, topic)
    return [opens[n % len(opens)].format(p=product), adds[(n + n // len(opens)) % len(adds)]], topic, topic


def borderline(rng, words, pair, n, swap, order):
    """Two topics, two products, one label. With `swap` the second topic of the pair is told first."""
    first, second = pair[::-1] if swap else pair
    one = _product(rng, first)
    two = _product(rng, second, (one,))
    body = [words[first][0][n % len(words[first][0])].format(p=one), rng.choice(TURNS),
            words[second][0][n % len(words[second][0])].format(p=two)]
    return body, "+".join(pair), min(pair, key=order.index)


def make_tickets(name, words, per_pair, per_label, start=0, order=ORDER, seed=SEED):
    """`per_pair` borderline tickets for each of the 15 pairs of topics, `per_label` clear ones.

    Returns dictionaries: ticket_id, body, kind, topics, label. `topics` is the pair, or the one topic.
    `start` lets parts with the same words begin at different sentences."""
    rng, rows = random.Random(f"{seed}-triage-{name}"), []
    made = [("borderline", *borderline(rng, words, pair, start + k + n, (k + n) % 2 == 1, order))
            for k, pair in enumerate(combinations(ORDER, 2)) for n in range(per_pair)]
    made += [("clear", *clear(rng, words, topic, start + n)) for topic in ORDER for n in range(per_label)]
    rng.shuffle(made)
    for number, (kind, body, topics, label) in enumerate(made, 1):
        text = " ".join([rng.choice(OPENINGS), *body, rng.choice(CLOSINGS)])
        rows.append({"ticket_id": f"{name}-{number:03d}", "body": text, "kind": kind,
                     "topics": topics, "label": label})
    return rows


def tickets(part, order=ORDER):
    """`train` and `check` feed the optimizer, `pilot` sizes the run, `full` is held out."""
    words, *sizes = {"train": (DEV, 2, 2, 0), "check": (DEV, 1, 1, 2), "pilot": (DEV, 2, 2, 3),
                     "full": (HELD_OUT, 8, 10, 0)}[part]
    return make_tickets(part, words, *sizes, order=order)
