"""Thirty-seven questions about the shop's nine documents, written by hand.

36 were written before any search ran. P37 was added to show a prompt that is cut. P35 was replaced on
26 December 2026: its label was open to dispute (see HYPOTHESIS.md).

    same    the question uses the words of the document
    other   the same kind of question in the words of a customer
    none    a question close to the subject of a document that no document answers

A label names a place, as in Chapter 8: the document and a few words of the sentence that answers.
"""

PROBES = [
    # kind, question, document, words of the answer
    ("same", "What is the return window for most items?", "D01", "within 30 days of delivery"),
    ("same", "Can final sale items be returned?", "D01", "marked final sale cannot be returned"),
    ("same", "How long does standard delivery take?", "D02", "takes 3–5 business days"),
    ("same", "What does expedited shipping cost?", "D02", "costs $14.95"),
    ("same", "How long is the warranty on the kayak hull?", "D03", "longer warranty of 5 years"),
    ("same", "Within how many days of purchase can I ask for a price match?", "D04",
     "within 14 days of purchase"),
    ("same", "When do points expire?", "D05", "after 12 months without a purchase"),
    ("same", "How often should I re-seal the seams of a tent?", "D06", "every 2 seasons"),
    ("same", "What wind speed needs particular care in a kayak?", "D07", "wind above 15 mph"),
    ("same", "Over how many miles should I break in new boots?", "D08", "over 20 miles"),
    ("same", "Do you ship outside the United States?", "D02", "United States only"),
    ("same", "Which socks should I wear in hiking boots?", "D08", "never cotton"),
    ("other", "I changed my mind about a jacket. How much time do I have to send it back?", "D01",
     "within 30 days of delivery"),
    ("other", "When will I see my money again?", "D01", "within 5–7 business days"),
    ("other", "We slept in the tent once and did not like it. Will you take it back?", "D01",
     "store credit only"),
    ("other", "How much do I have to spend so that postage costs nothing?", "D02", "over $75"),
    ("other", "My parcel says it arrived, but nothing is here.", "D02", "open a trace"),
    ("other", "The sole came off my shoes after a year. Will you fix them?", "D03",
     "2 years on tents, backpacks and footwear"),
    ("other", "Another shop sells it cheaper. Can I get the difference?", "D04",
     "refund the difference"),
    ("other", "What are 300 loyalty points worth?", "D05", "100 points = $5 off"),
    ("other", "Can I put the tent in the washing machine?", "D06", "Never machine wash"),
    ("other", "I fell out of my boat. What now?", "D07", "Stay with your kayak"),
    ("other", "At what time of day should I try on footwear?", "D08", "in the afternoon"),
    ("other", "Is a boat brought to my door by the normal courier?", "D02", "ship by freight"),
    ("none", "Do you offer gift wrapping?", None, None),
    ("none", "Can I rent a kayak for a weekend?", None, None),
    ("none", "Is there a student discount?", None, None),
    ("none", "What is the return window for orders placed in a store?", None, None),
    ("none", "How long is the warranty on sleeping bags?", None, None),
    ("none", "Do gift cards expire?", None, None),
    ("none", "What does standard shipping cost on an order of $40?", None, None),
    ("none", "How much does a kayak weigh?", None, None),
    ("none", "Can I change the delivery address after the order has shipped?", None, None),
    ("none", "Do you repair boots that are out of warranty?", None, None),
    ("none", "Which freight carrier ships the kayaks?", None, None),
    ("none", "Which sealant should I use on the seams of a tent?", None, None),
    ("same", "Can a kayak be sent with expedited shipping?", "D02", "not available for kayaks"),
]


def probes():
    """One dictionary per question."""
    return [{"question_id": f"P{n:02d}", "kind": kind, "question": question, "doc_id": doc_id,
             "quote": quote} for n, (kind, question, doc_id, quote) in enumerate(PROBES, 1)]


def holds(chunk, probe):
    """Does this chunk contain the labeled sentence?"""
    return (probe["quote"] is not None and chunk["doc_id"] == probe["doc_id"]
            and probe["quote"] in chunk["text"])
