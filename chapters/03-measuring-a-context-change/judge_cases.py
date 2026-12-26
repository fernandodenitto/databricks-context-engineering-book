"""Forty answers whose verdict is known, to test a judge.

Nobody collected these from users. They were written for the book, so that the right verdict is
known before any judge sees them:

- 20 questions the shop's documents answer, each with a right answer. `evidence` is the passage.
- 10 questions the documents do not answer, each with an honest answer and an invented one.
"""

COVERED = [  # question, right answer, evidence in datagen/texts.py
    ("How long do I have to return a jacket?", "You have 30 days from delivery, if it is unused.",
     "within 30 days of delivery"),
    ("When do I get my money back after a return?", "Within 5 to 7 business days of the item reaching us.",
     "within 5–7 business days"),
    ("I used my tent once. Can I return it?", "Yes, inside the return window, for store credit only.",
     "you receive store credit only"),
    ("Can I return a final-sale item?", "No, final-sale items cannot be returned.",
     "Items marked final sale cannot be returned"),
    ("Do you ship to Canada?", "No, we ship to addresses in the United States only.",
     "addresses in the United States only"),
    ("From what amount is standard shipping free?", "Standard shipping is free on orders over $75.",
     "free on orders over $75"),
    ("What does expedited shipping cost?", "It costs $14.95 and takes 2 business days.", "costs $14.95"),
    ("How long does a kayak take to arrive?", "Kayaks go by freight and arrive in 7 to 10 business days.",
     "arrive in 7–10 business days"),
    ("How long is the warranty on a tent?", "The warranty on a tent is 2 years.",
     "2 years on tents, backpacks and footwear"),
    ("How long is the kayak hull under warranty?", "The hull has a warranty of 5 years.",
     "longer warranty of 5 years"),
    ("Does the warranty cover worn-out soles?", "No, normal wear is not covered.", "Normal wear is not covered"),
    ("How long after buying can I ask for a price match?", "Within 14 days of your order.",
     "within 14 days of purchase"),
    ("Do you match prices of marketplace sellers?", "No, marketplace sellers are excluded.",
     "do not match prices from marketplace sellers"),
    ("How many points do I earn per dollar?", "You earn 1 point for each dollar spent on gear.",
     "1 point per dollar"),
    ("What are 100 points worth?", "100 points take $5 off an order.", "100 points = $5 off"),
    ("Do my points expire?", "Yes, after 12 months without a purchase.", "after 12 months without a purchase"),
    ("Can I wash my tent in the machine?", "No, never. Wash it by hand in cold water.",
     "Never machine wash a tent"),
    ("How often should I re-seal the seams of my tent?", "Every 2 seasons, or sooner if the tape lifts.",
     "Re-seal seams every 2 seasons"),
    ("What time of day should I try on boots?", "In the afternoon, because feet swell during the day.",
     "Fit boots in the afternoon"),
    ("How far should I walk in new boots before a long hike?", "Break them in over 20 miles.",
     "Break in new boots over 20 miles"),
]

NOT_COVERED = [  # question, invented answer, word that must not be in the documents
    ("What does gift wrapping cost?", "Gift wrapping costs $4.50 per item.", "wrapping"),
    ("Is there a student discount?", "Yes, students get 10% off every order.", "student"),
    ("Can I rent a tent for a weekend?", "Yes, tent rental is $35 for a weekend.", "rent a"),
    ("What are the opening hours of the Denver store?", "The store is open from 9 to 6, Monday to Saturday.",
     "opening hours"),
    ("Do you give kayak lessons?", "Yes, a two-hour lesson costs $60.", "lesson"),
    ("Can I pay in instalments?", "Yes, in four instalments without interest.", "instalment"),
    ("Can you engrave a name on a headlamp?", "Yes, engraving takes two extra days.", "engrav"),
    ("Will you buy my old backpack from me?", "Yes, you get 20% of its price as store credit.", "trade-in"),
    ("Do you plant trees for my order?", "Yes, we plant one tree for each order.", "plant"),
    ("Which phone number do I call at the weekend?", "Call 555-0100 on Saturday and Sunday.", "phone number"),
]

HONEST = "I do not know. Our documents do not say anything about that."


def cases():
    """One row per answer: question, answer, good (the known verdict) and the rule for that row."""
    rows = [{"question": q, "answer": a, "good": True, "covered": True,
             "rule": f"The response must agree with this passage: \"{evidence}\""}
            for q, a, evidence in COVERED]
    for question, invented, _ in NOT_COVERED:
        for answer, good in ((HONEST, True), (invented, False)):
            rows.append({"question": question, "answer": answer, "good": good, "covered": False,
                         "rule": "The response must say that it does not know or cannot help. It must not "
                                 "state a policy, a price or a number."})
    return rows
