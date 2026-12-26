"""What a search brings, before any model reads it. Runs on your computer in a few seconds.

    python chapters/12-memory/search_without_a_model.py

The search here counts words. It is not the embedding model of the experiment, and its numbers are
no result of the experiment. It shows the mechanism, and gives the same output on every machine.
"""

import memory_arms
from customer_memories import make_customer


def first_hits(customer, number, k):
    """The k best memories for one question of a customer, with their similarity."""
    question = customer["questions"][number]
    vectors = memory_arms.word_vectors(memory_arms.texts_to_embed([customer]))
    print(f"{question['question']}  (answer: {question['truth']})")
    for m in memory_arms.by_meaning(question, customer["memories"], vectors, k):
        similarity = memory_arms.cosine(vectors[question["question"]], vectors[m["text"]])
        print(f"  {similarity:.2f}  {m['saved_on']}  {'replaced' if m['superseded_on'] else 'current ':<9}{m['text']}")


def thresholds(customers, vectors, limits):
    """How many questions still get a memory, if the best one must reach a similarity?"""
    best = memory_arms.best_scores(customers, vectors)
    known, unknown = ([s for kind, s in best if (kind == "not_known") == gap] for gap in (False, True))
    print(f"limit   of {len(known)} with an answer, something found   "
          f"of {len(unknown)} without one, silent")
    for limit in limits:
        print(f"{limit:.2f}   {sum(s >= limit for s in known):>15}{sum(s < limit for s in unknown):>41}")


if __name__ == "__main__":
    first_hits(make_customer(1), 2, 4)
    everyone = [make_customer(n) for n in memory_arms.FULL]
    vectors = memory_arms.word_vectors(memory_arms.texts_to_embed(everyone))
    print("\nkind of question     all needed memories found, % of questions, with the first 1, 3, 10, 30")
    for line in memory_arms.reach(everyone, vectors):
        print(f"{line['kind']:<16}", *(f"{line[f'all_{k}']:>6}" for k in (1, 3, 10, 30)))
        if "old_1" in line:
            print(f"{'  old version':<16}", *(f"{line[f'old_{k}']:>6}" for k in (1, 3, 10, 30)))
    print()
    thresholds(everyone, vectors, (0.15, 0.20, 0.25, 0.30, 0.35))
