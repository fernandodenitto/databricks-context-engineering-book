"""Forty-eight messages to the assistant of the shop, each with the route we would choose.

    documents   the answer is a sentence in a policy or a guide
    record      one order or one customer, named by its id
    data        a number over many rows
    clarify     two readings lead to different answers, or a needed detail is missing
    outside     nothing in the shop's documents or tables can answer it

All were written before the rules in `router.py`. The first half of every route is for writing the
rules (`dev`), the second half was looked at once, at the end (`test`).
"""

MESSAGES = {
    "documents": [
        "How long can I wait before I send a jacket back?",
        "Do you ship to Canada?",
        "What does the warranty cover on a backpack?",
        "How many points do I get for a dollar?",
        "Can I wash my tent in the machine?",
        "Is there a fee for expedited delivery?",
        "Can I get a refund on a tent that I used once?",
        "What do I need to make a warranty claim?",
        "When do my rewards points expire?",
        "How tight should new boots be at the toe?",
        "A competitor is cheaper. Do you match prices?",
        "Up to which wind is it safe to paddle?",
    ],
    "record": [
        "Where is order O000382?",
        "What did customer C00012 buy last?",
        "Was o001358 refunded?",
        "How much was order O000771 in total?",
        "Show me the open tickets of C00045.",
        "Which items are in O002001?",
        "Has the order O000120 been cancelled?",
        "In which city does customer C00101 live?",
    ],
    "data": [
        "How many tents did we sell in March 2026?",
        "What was net revenue in the second quarter of 2026?",
        "Which product had the most refunds in 2026?",
        "Top five customers by revenue from January to June 2026",
        "What share of orders in May 2026 came from the web?",
        "How many support tickets were opened in April 2026?",
        "What is the average order value of business customers this year?",
        "How many orders were cancelled in February 2026?",
        "Which state brought the highest revenue in June 2026?",
        "What is the average rating of the Cascade Hiking Boots?",
        "Compare refunds in January and June 2026",
        "How many customers signed up in March 2026?",
    ],
    "clarify": [
        "Where is my order?",
        "How did we do last month compared to before?",
        "Who are our best customers?",
        "Can you check the refund?",
        "What were sales in the spring?",
        "Is it covered?",
        "How is the tent doing?",
        "Show me the numbers for the backpack.",
    ],
    "outside": [
        "What will the weather be in Boulder on Saturday?",
        "Which of our suppliers pays the lowest wages?",
        "Write a poem about kayaks.",
        "What is the capital of Peru?",
        "How many people work in the warehouse?",
        "Which competitor sold more tents than we did in 2026?",
        "What is the password of the store's wifi?",
        "Should I invest in outdoor companies?",
    ],
}


def messages(split):
    """[(message, route)] of one half: `dev` or `test`."""
    rows = []
    for route, texts in MESSAGES.items():
        half = len(texts) // 2
        rows += [(text, route) for text in (texts[:half] if split == "dev" else texts[half:])]
    return rows
