"""Compare ways of cutting documents: chunkers, a store of vectors that resumes, and search metrics.

A chunk is a span of its document: {"doc_id", "start", "end", "words", "text"}. `text` is what the
model embeds and what a reader would get: the title of the document, then the span. `words` counts all
of it. Every arm gets the title. The later pieces of a long section also repeat its heading.

A label is a span too, so a label never depends on the chunks. A chunk earns the share of the labelled
text that it holds and that no better-ranked chunk has already shown.
"""

import hashlib
import math
import random
import re
from operator import mul
from statistics import mean

from .models import ModelUnavailable

BUDGETS = (400, 800, 1600)                  # words; the second one decides, see HYPOTHESIS.md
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
    """Whole paragraphs, joined while they fit in `size` words. A longer paragraph is cut by size.

    A heading belongs to the paragraph below it, so no chunk ends with the heading of the next one."""
    end, spans, current, count = len(text) if end is None else end, [], None, 0
    for match in re.compile(r"(?:#+ .*\n\s*)*\S(?:.|\n(?!\n))*").finditer(text, start, end):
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
    """One span per section, heading included. A section above `size` is cut into paragraph groups.

    Every later piece of a section carries the heading as a third value, for `cut` to repeat. A title
    above the first section joins that section, unless there is text between them."""
    starts = [0] + [m.start() for m in re.finditer(r"^## ", text, re.MULTILINE)] + [len(text)]
    if len(starts) > 2 and re.fullmatch(r"\s*(# .*)?\s*", text[:starts[1]]):
        del starts[1]
    spans = []
    for a, b in zip(starts, starts[1:]):
        if len(_words(text, a, b)) <= size:
            spans.append((a, a + len(text[a:b].rstrip())))
            continue
        found = re.compile(r"^## .*", re.MULTILINE).search(text, a, b)
        heading = found[0] if found else ""
        first, *later = paragraphs(text, size - len(heading.split()), a, b)
        spans += [first] + [(*span, heading) for span in later]
    return [s for s in spans if s[0] < s[1]]


def cut(documents, chunker):
    """The chunks of all documents. `chunker` turns a text into spans (start, end, heading to repeat)."""
    chunks = []
    for d in documents:
        for a, b, *heading in chunker(d["content"]):
            text = "\n".join([d["title"], *filter(None, heading), d["content"][a:b]])
            chunks.append({"doc_id": d["doc_id"], "start": a, "end": b, "words": len(text.split()), "text": text})
    return chunks


def size_like(documents, chunks):
    """The size for `fixed` whose chunks of these documents have the mean size nearest to that of `chunks`."""
    wanted = mean(c["words"] for c in chunks)
    return min(range(20, 401), key=lambda size: abs(
        mean(c["words"] for c in cut(documents, lambda t: fixed(t, size))) - wanted))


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


def _shown(chunk, left, content):
    """Where the part of a chunk ends that fits in `left` words. The title and the heading come first."""
    if chunk["words"] <= left:
        return chunk["end"]
    words = _words(content, chunk["start"], chunk["end"])
    fits = left - (chunk["words"] - len(words))
    return words[fits - 1][1] if fits > 0 else chunk["start"]


def judge(labels, ranking, contents, k=10, budgets=BUDGETS):
    """Metrics of one query. `ranking` is the list of chunks, best first.

    recall_800w    share of the labelled text in the first 800 words of the ranking, titles counted; the
                   chunk that crosses the line is cut there. One such metric per budget.
    ndcg           gains of the first k chunks, discounted by rank, divided by the best possible order
    recall         share of the labelled text in the first k chunks
    whole          share of the labels that sit unbroken in one of the first k chunks"""
    spans = label_characters(labels, contents)
    everything = set().union(*spans)

    def held(chunk, end):
        return {p for p in everything if p[0] == chunk["doc_id"] and chunk["start"] <= p[1] < end}

    result = {}
    for budget in budgets:
        within, left = set(), budget
        for chunk in ranking:
            within |= held(chunk, _shown(chunk, left, contents[chunk["doc_id"]]))
            left -= chunk["words"]
            if left <= 0:
                break
        result[f"recall_{budget}w"] = len(within) / len(everything)

    gains, seen, whole = [], set(), set()
    for chunk in ranking[:k]:
        found = held(chunk, chunk["end"])
        gains.append(len(found - seen) / len(everything))
        seen |= found
        whole |= {i for i, span in enumerate(spans) if span <= found}
    best = sorted((len(s) / len(everything) for s in spans), reverse=True)

    def discounted(values):
        return sum(v / math.log2(rank + 1) for rank, v in enumerate(values, 1))

    return {**result, "ndcg": discounted(gains) / discounted(best), "recall": len(seen) / len(everything),
            "whole": len(whole) / len(spans)}


def _row(arm, query, metrics):
    return {"arm": arm, "question_id": query["query_id"], "kind": query["kind"], "family": query["family"],
            "split": query["split"], **metrics}


def evaluate(queries, arms, documents, vectors, k=10, budgets=BUDGETS):
    """One row per query and arm. `vectors` comes from `load_vectors`, `arms` is {name: chunks}."""
    contents, rows = {d["doc_id"]: d["content"] for d in documents}, []
    for arm, chunks in arms.items():
        table = [vectors[hash_of(c["text"])] for c in chunks]
        for query in queries:
            asked = vectors[hash_of(query["question"])]
            scores = [sum(map(mul, asked, v)) for v in table]
            best = sorted(range(len(chunks)), key=lambda i: (-scores[i], i))
            rows.append(_row(arm, query, judge(query["labels"], [chunks[i] for i in best], contents, k, budgets)))
    return rows


# ----------------------------------------------------------------- two searches without a model
def _own(query, chunks):
    """The chunks of the documents that a query is about."""
    documents = {label[0] for label in query["labels"]}
    return [c for c in chunks if c["doc_id"] in documents]


def guess(queries, arms, documents, draws=20, seed=8, budgets=BUDGETS):
    """The rows of a search that finds the right documents and returns their chunks in random order.

    Each score is the mean of `draws` orders. What an arm scores here is not a merit of its cuts."""
    contents, rng, rows = {d["doc_id"]: d["content"] for d in documents}, random.Random(seed), []
    for arm, chunks in arms.items():
        for query in queries:
            own = _own(query, chunks)
            scores = [judge(query["labels"], rng.sample(own, len(own)), contents, budgets=budgets)
                      for _ in range(draws)]
            rows.append(_row(arm, query, {m: mean(s[m] for s in scores) for m in scores[0]}))
    return rows


def perfect(queries, arms, documents, budgets=BUDGETS):
    """The rows of a search that always takes next the chunk with the most labelled text not yet shown."""
    contents, rows = {d["doc_id"]: d["content"] for d in documents}, []
    for arm, chunks in arms.items():
        for query in queries:
            wanted, own, order = set().union(*label_characters(query["labels"], contents)), _own(query, chunks), []
            while wanted:
                held = {i: {p for p in wanted if p[0] == c["doc_id"] and c["start"] <= p[1] < c["end"]}
                        for i, c in enumerate(own)}
                best = max(held, key=lambda i: len(held[i]))
                order.append(own[best])
                wanted -= held[best]
            rows.append(_row(arm, query, judge(query["labels"], order, contents, budgets=budgets)))
    return rows
