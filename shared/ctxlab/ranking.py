"""What happens around a search: rank by words, fuse two rankings, filter, drop copies, abstain.

Everything here is plain Python over a list of chunks, so it runs without a model. A chunk is a
dictionary with `chunk_id`, `text` and any metadata you want to filter on.
"""

import math
import re
from collections import Counter

STOP_WORDS = set("a an and any are as at be by can do does for from has have how i if in is it its "
                 "long many me my of on or our that the there they this to we what when which who "
                 "will with you your".split())


def words(text):
    """The words that carry meaning, in lower case, with a plural `s` cut off."""
    found = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in found if w not in STOP_WORDS]


# ---------------------------------------------------------------------------- ranking
def keyword_search(chunks, k1=1.2, b=0.75):
    """BM25. Returns a function: question -> all matches, best first."""
    counts = [Counter(words(c["text"])) for c in chunks]
    lengths = [sum(c.values()) for c in counts]
    average = sum(lengths) / len(lengths)
    in_chunks = Counter(w for c in counts for w in c)

    def weight(word):              # a rare word says more than a common one
        n = in_chunks[word]
        return math.log(1 + (len(chunks) - n + 0.5) / (n + 0.5))

    def score(query, i):
        shrink = k1 * (1 - b + b * lengths[i] / average)
        return sum(weight(w) * counts[i][w] * (k1 + 1) / (counts[i][w] + shrink)
                   for w in query if counts[i][w])

    def search(question):
        query = set(words(question))
        found = [{**c, "score": round(score(query, i), 3)}
                 for i, c in enumerate(chunks)]
        return sorted((f for f in found if f["score"] > 0),
                      key=lambda f: -f["score"])
    return search


def fuse(*rankings, constant=60):
    """A chunk earns 1 / (constant + rank) in every ranking it is in."""
    points, chunk_of = Counter(), {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking, 1):
            points[chunk["chunk_id"]] += 1 / (constant + rank)
            chunk_of.setdefault(chunk["chunk_id"], chunk)
    return [{**chunk_of[i], "score": round(p, 5)}
            for i, p in points.most_common()]


# --------------------------------------------------------------------- filters and copies
def valid_on(chunk, day):
    """Was this text in force on `day`? Dates look like 2026-06-30."""
    ended = chunk["superseded_on"]
    return chunk["updated_date"] <= day and (ended is None or day < ended)


def likeness(a, b):
    """The share of words two texts have in common, from 0 to 1."""
    a, b = set(words(a)), set(words(b))
    return len(a & b) / len(a | b)


def without_copies(found, limit=0.8):
    """Keep the first of several near copies, in the order of `found`."""
    kept = []
    for chunk in found:
        if all(likeness(chunk["text"], k["text"]) < limit for k in kept):
            kept.append(chunk)
    return kept


# ---------------------------------------------------------------------------- abstaining
def missing_words(question, found):
    """The words of the question that no found chunk contains."""
    seen = {w for chunk in found for w in words(chunk["text"])}
    return [w for w in dict.fromkeys(words(question)) if w not in seen]


def best_threshold(with_answer, without_answer):
    """(threshold, right decisions) if you answer only at or above the threshold.

    It looks at the labels, so the number is the best case and not a forecast."""
    def right(t):
        return sum(s >= t for s in with_answer) + sum(s < t for s in without_answer)
    candidates = sorted({0.0, *with_answer, *without_answer})
    return max(((t, right(t)) for t in candidates), key=lambda pair: pair[1])
