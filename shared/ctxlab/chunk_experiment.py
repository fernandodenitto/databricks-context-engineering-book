"""Compare ways of cutting documents: chunkers, a store of vectors that resumes, and search metrics.

A chunk is a span of its document: {"doc_id", "start", "end", "words", "text"}. `text` is what the
model embeds: the title of the document, then the span. All arms get the title, so they differ only in
where they cut.

A label is a span too, so a label never depends on the chunks. A chunk earns the share of the labelled
text that it holds and that no better-ranked chunk has already shown.
"""

import hashlib
import math
import re
from operator import mul

from .models import ModelUnavailable

BATCH = 8                                   # Free Edition refused 16 texts in one call
VECTORS = "text_hash STRING, model STRING, words INT, embedding ARRAY<DOUBLE>"


# -------------------------------------------------------------------------------- chunkers
def _words(text, start=0, end=None):
    """The (start, end) of every word of text[start:end]."""
    return [m.span() for m in re.compile(r"\S+").finditer(text, start, len(text) if end is None else end)]


def fixed(text, size, overlap=0, start=0, end=None):
    """Spans of `size` words. Each one repeats the last `overlap` words of the one before."""
    words, spans = _words(text, start, end), []
    for first in range(0, max(1, len(words) - overlap), size - overlap):
        part = words[first:first + size]
        spans.append((part[0][0], part[-1][1]))
    return spans


def paragraphs(text, size, start=0, end=None):
    """Whole paragraphs, joined while they fit in `size` words. A longer paragraph is cut by size."""
    end, spans, current, count = len(text) if end is None else end, [], None, 0
    for match in re.compile(r"\S(?:.|\n(?!\n))*").finditer(text, start, end):
        a, b = match.start(), match.end()
        n = len(_words(text, a, b))
        if current and count + n <= size:
            current, count = (current[0], b), count + n
            continue
        spans += [current] if current else []
        if n > size:
            spans, current, count = spans + fixed(text, size, 0, a, b), None, 0
        else:
            current, count = (a, b), n
    return [(a, a + len(text[a:b].rstrip())) for a, b in spans + ([current] if current else [])]


def headings(text, size):
    """One span per section, heading included. A section above `size` is cut into paragraph groups."""
    starts = [0] + [m.start() for m in re.finditer(r"^## ", text, re.MULTILINE)] + [len(text)]
    spans = []
    for a, b in zip(starts, starts[1:]):
        if text[a:b].strip():
            spans += paragraphs(text, size, a, b) if len(_words(text, a, b)) > size else \
                [(a, a + len(text[a:b].rstrip()))]
    return spans


def cut(documents, chunker):
    """The chunks of all documents. `chunker` turns a text into spans."""
    return [{"doc_id": d["doc_id"], "start": a, "end": b, "words": len(d["content"][a:b].split()),
             "text": f"{d['title']}\n{d['content'][a:b]}"}
            for d in documents for a, b in chunker(d["content"])]


# --------------------------------------------------------------------------------- vectors
def hash_of(text):
    """The key of a text in the table of vectors."""
    return hashlib.sha256(text.encode()).hexdigest()[:24]


def missing_texts(spark, table, model_name, texts):
    """The texts, each once, that have no vector yet. Creates the table if needed."""
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({VECTORS})")
    known = {r[0] for r in spark.sql(f"SELECT text_hash FROM {table} WHERE model = '{model_name}'").collect()}
    return [t for t in dict.fromkeys(texts) if hash_of(t) not in known]


def embed_missing(spark, table, model, texts, max_calls=None, save_every=20):
    """Embed what has no vector yet, 8 texts per call. Returns how many texts are still missing.

    It stops cleanly at the daily limit. Run it again: it continues where it stopped."""
    todo, waiting, done = missing_texts(spark, table, model.name, texts), [], 0

    def save():
        nonlocal waiting, done
        if waiting:
            spark.createDataFrame(waiting, VECTORS).write.mode("append").saveAsTable(table)
            waiting, done = [], done + len(waiting)

    try:
        for call, first in enumerate(range(0, len(todo), BATCH)):
            if max_calls is not None and call >= max_calls:
                break
            batch = todo[first:first + BATCH]
            waiting += [(hash_of(t), model.name, len(t.split()), [float(x) for x in v])
                        for t, v in zip(batch, model.embed(batch), strict=True)]
            if (call + 1) % save_every == 0:
                save()
    except ModelUnavailable as error:
        print(f"Stopped: {error}\nRun this cell again later: it continues where it stopped.")
    finally:
        save()
    return len(todo) - done


def load_vectors(spark, table, model_name):
    """{text hash: vector of length 1}, so that a dot product is the cosine."""
    rows = spark.sql(f"SELECT text_hash, embedding FROM {table} WHERE model = '{model_name}'").collect()
    return {r[0]: unit(r[1]) for r in rows}


def unit(vector):
    """The same direction with length 1."""
    length = math.hypot(*vector) or 1.0
    return [x / length for x in vector]


# --------------------------------------------------------------------------------- metrics
def label_characters(labels, contents):
    """[{positions of one label}], without the spaces: a chunk border may swallow a space."""
    return [{(doc_id, i) for i in range(a, b) if not contents[doc_id][i].isspace()} for doc_id, a, b in labels]


def judge(labels, ranking, contents, k=10, budget=1200):
    """Metrics of one query. `ranking` is the list of chunks, best first.

    ndcg           gains of the first k chunks, discounted by rank, divided by the best possible order
    recall         share of the labelled text in the first k chunks
    whole          share of the labels that sit unbroken in one of the first k chunks
    recall_budget  share of the labelled text in the best chunks that fit in `budget` words"""
    spans = label_characters(labels, contents)
    everything = set().union(*spans)

    def held(chunk):
        return {p for p in everything if p[0] == chunk["doc_id"] and chunk["start"] <= p[1] < chunk["end"]}

    gains, seen, whole = [], set(), set()
    for chunk in ranking[:k]:
        found = held(chunk)
        gains.append(len(found - seen) / len(everything))
        seen |= found
        whole |= {i for i, span in enumerate(spans) if span <= found}
    best = sorted((len(s) / len(everything) for s in spans), reverse=True)

    def discounted(values):
        return sum(v / math.log2(rank + 1) for rank, v in enumerate(values, 1))

    within, words = set(), 0
    for chunk in ranking:
        words += chunk["words"]
        if words > budget:
            break
        within |= held(chunk)
    return {"ndcg": discounted(gains) / discounted(best), "recall": len(seen) / len(everything),
            "whole": len(whole) / len(spans), "recall_budget": len(within) / len(everything)}


def evaluate(queries, arms, documents, vectors, k=10, budget=1200, depth=60):
    """One row per query and arm. `vectors` comes from `load_vectors`, `arms` is {name: chunks}."""
    contents, rows = {d["doc_id"]: d["content"] for d in documents}, []
    for arm, chunks in arms.items():
        table = [vectors[hash_of(c["text"])] for c in chunks]
        for query in queries:
            asked = vectors[hash_of(query["question"])]
            scores = [sum(map(mul, asked, v)) for v in table]
            best = sorted(range(len(chunks)), key=lambda i: (-scores[i], i))[:depth]
            rows.append({"arm": arm, "question_id": query["query_id"], "kind": query["kind"],
                         "family": query["family"], "split": query["split"],
                         **judge(query["labels"], [chunks[i] for i in best], contents, k, budget)})
    return rows
