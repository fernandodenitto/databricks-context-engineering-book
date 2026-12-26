"""Search questions over `long_documents.py`, with the text spans that answer them.

A label is (doc_id, start, end): characters of the source document, not a chunk. Any way of cutting the
documents can be judged with the same labels.

- one question per fact: 320 questions, one span each
- one comparison per kind of fact: 32 questions, one span in each of two documents
"""

import random

import long_documents

PILOT_QUESTIONS, SPLIT_SEED = 60, 8


def _label(document, fact):
    return (document["doc_id"], fact["start"], fact["end"])


def build_queries(documents=None):
    """Every query: query_id, kind, family, split, question, and `labels`."""
    documents = documents or long_documents.long_document_rows()
    by_kind, rows = {}, []
    for document in documents:
        for fact in document["facts"]:
            by_kind.setdefault((document["family"], fact["kind"]), []).append((document, fact))
    for (family, kind), found in by_kind.items():
        _, _, wordings, about = long_documents.FACTS[family][kind]
        for i, (document, fact) in enumerate(found):
            rows.append({"query_id": f"{kind}-{document['doc_id']}", "kind": kind, "family": family,
                         "question": wordings[i % len(wordings)].format(name=document["name"]),
                         "labels": [_label(document, fact)]})
        rng = random.Random(f"{SPLIT_SEED}-{kind}")
        (one, fact_one), (two, fact_two) = rng.sample(found, 2)
        rows.append({"query_id": f"{kind}-compare", "kind": kind, "family": family,
                     "question": f"Compare {one['name']} and {two['name']}: {about}.",
                     "labels": [_label(one, fact_one), _label(two, fact_two)]})
    return _split(rows)


def _split(rows):
    """Mark 60 queries as `pilot`, spread over the kinds. The full run uses only the others."""
    rng, by_kind = random.Random(SPLIT_SEED), {}
    for row in rows:
        by_kind.setdefault(row["kind"], []).append(row)
    order = [q for turn in zip(*(rng.sample(group, len(group)) for group in by_kind.values())) for q in turn]
    pilot = {q["query_id"] for q in order[:PILOT_QUESTIONS]}
    return [{**row, "split": "pilot" if row["query_id"] in pilot else "full"} for row in rows]
