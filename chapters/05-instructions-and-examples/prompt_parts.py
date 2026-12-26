"""Take a prompt apart, to find the part that does the work.

    python chapters/05-instructions-and-examples/prompt_parts.py
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "datagen"), str(pathlib.Path(__file__).parent)]

import triage_prompts  # noqa: E402
import triage_tickets  # noqa: E402
from triage_tickets import ORDER  # noqa: E402

CHARS_PER_TOKEN = 4.4               # as in ch05_design.py


def tokens(text):
    """An estimate, good enough to compare parts of the same prompt."""
    return round(len(text) / CHARS_PER_TOKEN)


def by_hand(order=ORDER):
    """{part: text}. Everything we wrote by hand: the instructions, the rule and three chosen examples."""
    task, labels, answer = triage_prompts.HAND.split("\n\n")
    train = triage_tickets.tickets("train", order)
    examples = triage_prompts.as_examples(triage_prompts.pick(train, triage_prompts.THREE_CHOSEN, order))
    return {"task": task, "labels": labels, "answer": answer,
            "rule": triage_prompts.RULE.format(", ".join(order)), "examples": examples}


def leave_one_out(parts):
    """{name: prompt}: the whole prompt, and one version without each part."""
    versions = {"whole": "\n\n".join(parts.values())}
    for name in parts:
        versions[f"without {name}"] = "\n\n".join(text for other, text in parts.items() if other != name)
    return versions


if __name__ == "__main__":
    for name, text in by_hand().items():
        print(f"{name:<10}{tokens(text):>5} tokens")
    print(f"{'whole':<10}{tokens(leave_one_out(by_hand())['whole']):>5} tokens")
