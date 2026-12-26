"""An assistant with five planted faults, and the code that finds the stage where a question failed.

Nothing here calls a model. The search ranks by words. In the place of the model stands `reader`, a
function that quotes one sentence of what it was given. It never says "I do not know", so the lab
can show what happens when nobody does.

    python chapters/09-retrieval-signal/faults.py
"""

import pathlib
import re
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / folder) for folder in ("shared", "datagen")]

import texts  # noqa: E402
from ctxlab import ranking  # noqa: E402
from probes import holds, probes  # noqa: E402

TODAY = "2026-06-30"                                  # the last day of the shop's data

AS_DELIVERED = {
    "doc_types": ("policy",),   # fault 1: nobody indexed the guides
    "glossary": {},             # fault 2: customers use other words
    "prompt_words": 100,        # fault 3: the prompt is cut here
    "only_valid": False,        # fault 4: the policy of 2025 is still found
    "refuse": False,            # fault 5: there is no way to say no
    "k": 3,
}
FIXES = [
    ("guides indexed", {"doc_types": ("policy", "guide")}),
    ("only valid texts", {"only_valid": True}),
    ("glossary", {"glossary": {"postage": "standard shipping", "cheaper": "price match"}}),
    ("400 words in prompt", {"prompt_words": 400}),
]
REFUSE = ("refuse on missing words", {"refuse": True})

STAGES = ["fine", "not indexed", "not found", "found, not sent", "sent, not used",
          "wrong version", "should have abstained", "refused wrongly"]


def all_chunks():
    """Every chunk of the source, with the metadata of its document."""
    documents = {d["doc_id"]: d for d in texts.document_rows()}
    return [{"chunk_id": c["chunk_id"], "doc_id": c["doc_id"], "text": c["chunk_text"],
             "updated_date": c["updated_date"], "doc_type": documents[c["doc_id"]]["doc_type"],
             "superseded_on": documents[c["doc_id"]]["superseded_on"]}
            for c in texts.chunk_rows()]


# --------------------------------------------------------------------- the assistant
def reader(question, chunks):
    """Quote the sentence that shares most words with the question, and say where it stands."""
    asked, best = set(ranking.words(question)), (0, "", None)
    for chunk in chunks:
        body = chunk["text"].split("\n", 1)[1]
        for sentence in re.split(r"(?<=[.!?])\s+", body):
            shared = len(asked & set(ranking.words(sentence)))
            if shared > best[0]:
                best = (shared, sentence, chunk["chunk_id"])
    return best[1], best[2]


def fit(chunks, limit):
    """The chunks that fit in `limit` words, from the first on. The next one is dropped whole."""
    kept, used = [], 0
    for chunk in chunks:
        used += len(chunk["text"].split())
        if used > limit:
            break
        kept.append(chunk)
    return kept


def assistant(settings, chunks):
    """Returns a function: question -> one line of the evaluation log."""
    index = [c for c in chunks if c["doc_type"] in settings["doc_types"]]
    search = ranking.keyword_search(index)

    def answer(question):
        added = [new for old, new in settings["glossary"].items() if old in question.lower()]
        found = search(" ".join([question, *added]))
        if settings["only_valid"]:
            found = [c for c in found if ranking.valid_on(c, TODAY)]
        found = found[:settings["k"]]
        sent = fit(found, settings["prompt_words"])
        refused = settings["refuse"] and bool(ranking.missing_words(question, sent))
        text, source = ("", None) if refused else reader(question, sent)
        return {"question": question, "retrieved": [c["chunk_id"] for c in found],
                "sent": [c["chunk_id"] for c in sent], "answer": text, "source": source,
                "abstained": source is None}
    return answer, {c["chunk_id"] for c in index}


# --------------------------------------------------------------------- the diagnosis
def diagnose(log, probe, chunks, indexed):
    """The first stage at which this question went wrong."""
    chunk_of = {c["chunk_id"]: c for c in chunks}
    right = {c["chunk_id"] for c in chunks if holds(c, probe)}
    if not right:                          # no document has the answer
        return "fine" if log["abstained"] else "should have abstained"
    if log["source"] in right and probe["quote"] in log["answer"]:
        return "fine"
    if not right & indexed:
        return "not indexed"
    if log["source"] and not ranking.valid_on(chunk_of[log["source"]], TODAY):
        return "wrong version"
    if not right & set(log["retrieved"]):
        return "not found"
    if not right & set(log["sent"]):
        return "found, not sent"
    return "refused wrongly" if log["abstained"] else "sent, not used"


def evaluate(settings, chunks):
    """[(probe, log, stage)] for all probes."""
    answer, indexed = assistant(settings, chunks)
    rows = []
    for probe in probes():
        log = answer(probe["question"])
        rows.append((probe, log, diagnose(log, probe, chunks, indexed)))
    return rows


def repairs():
    """[(name, settings)]: as delivered, then one more fix in every line."""
    steps, settings = [("as delivered", AS_DELIVERED)], AS_DELIVERED
    for name, change in [*FIXES, REFUSE]:
        settings = {**settings, **change}
        steps.append(("+ " + name, settings))
    return steps


if __name__ == "__main__":
    chunks, columns = all_chunks(), []
    for number, (name, settings) in enumerate(repairs()):
        print(number, name)
        columns.append(Counter(stage for _, _, stage in evaluate(settings, chunks)))
    print(f"\n{'':<22}" + "".join(f"{number:>5}" for number in range(len(columns))))
    for stage in STAGES:
        print(f"{stage:<22}" + "".join(f"{n[stage]:>5}" for n in columns))
