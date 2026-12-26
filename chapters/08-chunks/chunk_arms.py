"""The five arms of the experiment of Chapter 8: the same documents, cut in five ways.

    python chapters/08-chunks/chunk_arms.py        prints sizes and costs, calls no model
"""

import pathlib
import sys
from statistics import mean, median

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT / "shared") not in sys.path:
    sys.path[:0] = [str(ROOT / f) for f in ("shared", "datagen", "questions")]

import long_documents  # noqa: E402
import retrieval  # noqa: E402
import texts  # noqa: E402
from ctxlab import chunk_experiment as chunking  # noqa: E402

SIZE = 400                      # words, about 500 tokens: the largest chunk of every arm but `fixed_matched`
OVERLAP = 60                    # words: 15% of SIZE
TOKENS_PER_WORD = 1.25          # estimate, see README


def matched_chunks(documents, by_heading):
    """Blind cuts, family by family, with the mean chunk size of `by_heading` in that family."""
    chunks = []
    for family in dict.fromkeys(d.get("family") for d in documents):
        own = [d for d in documents if d.get("family") == family]
        ids = {d["doc_id"] for d in own}
        size = chunking.size_like(own, [c for c in by_heading if c["doc_id"] in ids])
        chunks += chunking.cut(own, lambda t: chunking.fixed(t, size))
    return chunks


def make_arms(documents):
    """{arm: chunks}. `fixed_matched` cuts blindly, with the mean size that `headings` has in each family."""
    by_heading = chunking.cut(documents, lambda t: chunking.headings(t, SIZE))
    return {
        "fixed": chunking.cut(documents, lambda t: chunking.fixed(t, SIZE)),
        "fixed_overlap": chunking.cut(documents, lambda t: chunking.fixed(t, SIZE, OVERLAP)),
        "fixed_matched": matched_chunks(documents, by_heading),
        "headings": by_heading,
        "paragraphs": chunking.cut(documents, lambda t: chunking.paragraphs(t, SIZE)),
    }


def cost(arms):
    """One line per arm: chunks, their size, and the estimated tokens to embed them."""
    return [{"arm": arm, "chunks": len(chunks), "mean_words": round(mean(c["words"] for c in chunks)),
             "median_words": round(median(c["words"] for c in chunks)),
             "max_words": max(c["words"] for c in chunks),
             "tokens": round(TOKENS_PER_WORD * sum(len(c["text"].split()) for c in chunks))}
            for arm, chunks in arms.items()]


def cut_labels(arms, queries):
    """{arm: share of the labels that no single chunk holds whole}. It needs no model."""
    labels = {label for q in queries for label in q["labels"]}
    return {arm: 1 - mean(any(c["doc_id"] == doc and c["start"] <= a and b <= c["end"] for c in chunks)
                          for doc, a, b in labels) for arm, chunks in arms.items()}


def show(name, documents):
    print(name, "-", len(documents), "documents")
    for line in cost(make_arms(documents)):
        print("  ", "  ".join(f"{k} {v:,}" if isinstance(v, int) else f"{v:<14}" for k, v in line.items()))


if __name__ == "__main__":
    show("The documents of the setup", texts.document_rows())
    long, queries = long_documents.long_document_rows(), retrieval.build_queries()
    show("The long documents", long)
    arms = make_arms(long)
    every = {c["text"] for chunks in arms.values() for c in chunks} | {q["question"] for q in queries}
    print("different texts to embed:", f"{len(every):,}, in {-(-len(every) // chunking.BATCH):,} calls,",
          f"about {TOKENS_PER_WORD * sum(len(t.split()) for t in every):,.0f} tokens")
    print("labels cut by a border:", {a: f"{share:.0%}" for a, share in cut_labels(arms, queries).items()})
