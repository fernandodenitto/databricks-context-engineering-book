"""Input tokens of a conversation, with the table in the prompt or behind a tool. Arithmetic, no model.

    python chapters/10-up-front-or-just-in-time/delivery_cost.py
"""

BASE = 140                # instructions and the description of the table
ROW = 10                  # one row of our table: 39 characters
TOOL = 70                 # the definition of the tool
TURN = 60                 # a question and its short answer, once they are history
REQUEST = 60              # the query that the model writes
RESULT = 20               # what comes back: a number or a few rows


def pasted(rows, questions):
    """Every question sends the table again, and the questions before it."""
    return sum(BASE + rows * ROW + n * TURN for n in range(questions))


def fetched(questions, calls=1, result=RESULT):
    """One request more than queries. Everything stays in the history."""
    total, history = 0, 0
    for _ in range(questions):
        for call in range(calls + 1):
            total += BASE + TOOL + history + call * (REQUEST + result)
        history += TURN + calls * (REQUEST + result)
    return total


def break_even(questions, **options):
    """The smallest number of rows for which pasting costs more input than fetching."""
    rows = 0
    while pasted(rows, questions) <= fetched(questions, **options):
        rows += 1
    return rows


if __name__ == "__main__":
    asked = (1, 5, 20)
    print(f"{'questions':<22}" + "".join(f"{q:>9}" for q in asked))
    for rows in (20, 120, 1000):
        print(f"{f'pasted, {rows} rows':<22}" + "".join(f"{pasted(rows, q):>9,}" for q in asked))
    for name, options in (("tool, 1 query", {}), ("tool, 3 queries", {"calls": 3}),
                          ("tool, 100 rows back", {"result": 100 * ROW})):
        print(f"{name:<22}" + "".join(f"{fetched(q, **options):>9,}" for q in asked))
        print(f"{'  break-even, rows':<22}" + "".join(f"{break_even(q, **options):>9,}" for q in asked))
