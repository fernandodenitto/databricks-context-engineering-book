"""Find tools that sound alike, and search tools by words. No model is needed.

Two texts are close when they share many words that are rare in the whole set. That is TF-IDF with the
cosine, the oldest trick of text search. It sees words, not meaning: treat a high score as a reason to
read the two descriptions, and a low score as no proof of anything.
"""

import math
import re
from itertools import combinations

FILLER = set("a an and any are as at by for from has have how in is it its no not of on one or other such "
             "that the them there this to use what when which who with you".split())


def words(text):
    """Lower case, cut at everything that is not a letter or digit, without filler and plural s."""
    found = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in found if w not in FILLER]


def text_of(spec):
    """What the model reads first: the name and the description."""
    return f"{spec['function']['name']} {spec['function']['description']}"


class ToolIndex:
    """The tools as weighted words. A word that few tools use weighs more."""

    def __init__(self, specs):
        self.names = [s["function"]["name"] for s in specs]
        texts = [words(text_of(s)) for s in specs]
        self.weight = {w: math.log((1 + len(texts)) / (1 + sum(w in t for t in texts))) + 1
                       for w in {w for t in texts for w in t}}
        self.vectors = [self._vector(t) for t in texts]

    def _vector(self, found):
        raw = {w: found.count(w) * self.weight[w] for w in set(found) if w in self.weight}
        length = math.sqrt(sum(v * v for v in raw.values())) or 1.0
        return {w: v / length for w, v in raw.items()}

    def pairs(self, limit=0.5):
        """[(score, name, name, shared words)] from `limit` upwards, closest first."""
        found = []
        for i, j in combinations(range(len(self.names)), 2):
            a, b = self.vectors[i], self.vectors[j]
            shared = sorted(set(a) & set(b), key=lambda w: -a[w] * b[w])
            score = sum(a[w] * b[w] for w in shared)
            if score >= limit:
                found.append((round(score, 2), self.names[i], self.names[j], shared))
        return sorted(found, key=lambda pair: -pair[0])

    def search(self, request, k=5):
        """The names of the `k` tools whose words fit the request best."""
        query = self._vector(words(request))
        scores = [sum(query[w] * v.get(w, 0.0) for w in query) for v in self.vectors]
        order = sorted(range(len(self.names)), key=lambda i: (-scores[i], self.names[i]))
        return [self.names[i] for i in order[:k]]
