"""Choose examples under a token budget.

    python chapters/05-instructions-and-examples/choose_examples.py

Every candidate covers something: its label, and the border between its two topics. Each step takes the
candidate that adds the most uncovered things per token, and stops when nothing new fits.
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "datagen"), str(pathlib.Path(__file__).parent)]

import triage_tickets  # noqa: E402
from prompt_parts import tokens  # noqa: E402


def covers(ticket):
    """What an example can teach: a label, and a decision between two topics."""
    return {ticket["label"]} | ({ticket["topics"]} if "+" in ticket["topics"] else set())


def cost(ticket):
    return tokens(f"Ticket: {ticket['body']}\nLabel: {ticket['label']}\n\n")


def choose(candidates, budget, weight):
    """Examples worth the most per token. `weight` says how much each label or border matters to you."""
    chosen, covered, left = [], set(), budget
    while True:
        def value(ticket):
            return sum(weight(item) for item in covers(ticket) - covered) / cost(ticket)
        fitting = [t for t in candidates if t not in chosen and cost(t) <= left and value(t) > 0]
        if not fitting:
            return chosen
        best = max(fitting, key=value)
        chosen.append(best)
        covered |= covers(best)
        left -= cost(best)


if __name__ == "__main__":
    train = triage_tickets.tickets("train")
    for budget in (150, 300, 600):
        examples = choose(train, budget, weight=lambda item: 2 if "+" in item else 1)
        borders = {t["topics"] for t in examples if "+" in t["topics"]}
        print(f"budget {budget}: {len(examples)} examples, {sum(map(cost, examples))} tokens, "
              f"{len({t['label'] for t in examples})} of 6 labels, {len(borders)} of 15 borders")
