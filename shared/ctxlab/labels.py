"""Experiments in which the answer is one label out of a list.

`text_experiment.py` reads numbered answers, because its calls carry many questions. Here a call carries one
text. `LabelModel` puts the label it finds into that form, so the same runner saves, resumes and compares.
"""

import re


def read_label(text, labels):
    """The label in a reply, or None. A reply that names two labels has not decided: it counts as none."""
    words = set(re.findall(r"[a-z_]+", text.lower()))
    found = [label for label in labels if label in words]
    return found[0] if len(found) == 1 else None


class LabelModel:
    """A model whose replies end in a line `1 = label`. The original reply stays above that line.

    Without a clear label every line gets a mark in front. Otherwise the runner would read the numbered list
    `1. sizing`, `2. wrong_item` as the answer `sizing`."""

    def __init__(self, model, labels):
        self.model, self.labels = model, labels

    def ask(self, messages, **options):
        reply = self.model.ask(messages, **options)
        label = read_label(reply["text"], self.labels)
        if label:
            return {**reply, "text": f"{reply['text']}\n1 = {label}"}
        return {**reply, "text": "\n".join(f"no label | {line}" for line in reply["text"].splitlines())}


def as_task(row, prompts):
    """One labelled text as a task for `text_experiment.run`. `topics` goes in the column `position`."""
    return {"task_id": row["ticket_id"], "prompts": prompts,
            "questions": [{"question_id": row["ticket_id"], "kind": row["kind"], "position": row["topics"],
                           "truth": row["label"]}]}


def lost_and_gained(rows, a, b):
    """(texts that only `a` labelled right, texts that only `b` labelled right, texts both have answered)."""
    right = {(r["arm"], r["question_id"]): bool(r["is_correct"]) for r in rows}
    shared = [q for arm, q in right if arm == a and (b, q) in right]
    return (sum(right[a, q] and not right[b, q] for q in shared),
            sum(right[b, q] and not right[a, q] for q in shared), len(shared))
