"""Numbers about a search over the shop's documents, and one question for a model.

    python chapters/09-retrieval-signal/search_measures.py

A search is a function: question -> chunks, best first. The numbers printed by this file need no model.
"""

import re

from faults import TODAY, all_chunks
from probes import holds, probes

from ctxlab import ranking
from ctxlab.models import ModelUnavailable

ENOUGH = """Read the question and the passages. Do the passages contain
everything that is needed to answer the question? Use no other knowledge.
Write one word: ENOUGH or MISSING."""

COLUMNS = ("question_id STRING, model STRING, prompt_hash STRING, verdict STRING, "
           "prompt_tokens INT, completion_tokens INT")


def recall_at(search, sizes=(1, 3, 5, 10)):
    """{kind: {k: how many questions have their sentence in the first k chunks}}."""
    table = {}
    for kind in ("same", "other"):
        asked = [p for p in probes() if p["kind"] == kind]
        table[kind] = {k: sum(any(holds(c, p) for c in search(p["question"])[:k])
                              for p in asked) for k in sizes}
    return table


def words_read(search, sizes=(1, 3, 5, 10)):
    """{k: mean number of words in the first k chunks, over all questions}."""
    asked = probes()
    return {k: round(sum(len(c["text"].split()) for p in asked
                         for c in search(p["question"])[:k]) / len(asked)) for k in sizes}


def top_scores(search):
    """(best scores of the questions with an answer, of those without), each sorted."""
    with_answer, without = [], []
    for p in probes():
        score = (search(p["question"]) or [{"score": 0.0}])[0]["score"]
        (without if p["kind"] == "none" else with_answer).append(score)
    return sorted(with_answer), sorted(without)


def vector_search(chunks, vectors, hash_of):
    """A search over saved vectors of length 1, in the same form as `keyword_search`."""
    def search(question):
        asked = vectors[hash_of(question)]
        found = [{**c, "score": round(sum(x * y for x, y in zip(asked, vectors[hash_of(c["text"])])), 4)}
                 for c in chunks]
        return sorted(found, key=lambda c: -c["score"])
    return search


# --------------------------------------------------------------------- one question for a model
def enough_messages(question, chunks):
    """Ask whether the passages are sufficient, not for the answer."""
    passages = "\n\n".join(c["text"] for c in chunks) or "(no passage)"
    return [{"role": "system", "content": ENOUGH},
            {"role": "user",
             "content": f"## Documents\n{passages}\n\nQuestion: {question}"}]


def read_verdict(text):
    """ENOUGH or MISSING, or None if the reply holds neither or both."""
    said = set(re.findall(r"\b(ENOUGH|MISSING)\b", text.upper()))
    return said.pop() if len(said) == 1 else None


def judge_all(spark, table, model, search, hash_of, k=3, max_calls=None, token_budget=60_000,
              max_tokens=800):
    """Ask for every question that has no verdict yet, and save each one. Returns the new calls.

    Stops cleanly at the daily limit and before the token budget. Run it again to continue."""
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({COLUMNS})")
    rows = spark.sql(f"SELECT question_id, model, prompt_hash, prompt_tokens + completion_tokens "
                     f"FROM {table}").collect()
    done, spent, calls = {tuple(r)[:3] for r in rows}, sum(r[3] for r in rows), 0
    for p in probes():
        messages = enough_messages(p["question"], search(p["question"])[:k])
        key = (p["question_id"], model.name, hash_of(str(messages)))
        if key in done:
            continue
        size = sum(len(m["content"]) for m in messages) // 4 + max_tokens
        if spent + size > token_budget or (max_calls is not None and calls >= max_calls):
            print(f"Stopped at {spent:,} tokens and {calls} calls.")
            break
        try:
            reply = model.ask(messages, max_tokens=max_tokens, temperature=0)
        except ModelUnavailable as error:
            print(f"Stopped: {error}\nRun this cell again later: it continues.")
            break
        used = (reply["prompt_tokens"], reply["completion_tokens"])
        spark.createDataFrame([(*key, read_verdict(reply["text"]), *used)],
                              COLUMNS).write.mode("append").saveAsTable(table)
        calls, spent = calls + 1, spent + sum(used)
    return calls


if __name__ == "__main__":
    chunks = all_chunks()
    by_words = ranking.keyword_search(chunks)

    def in_force(question):
        return [c for c in by_words(question) if ranking.valid_on(c, TODAY)]

    print("questions with their sentence in the first k chunks")
    for name, search in (("all chunks", by_words), ("in force", in_force)):
        for kind, row in recall_at(search).items():
            print(f"  {name:<11}{kind:<6}", row)
        print(f"  {name:<11}words ", words_read(search))
    with_answer, without = top_scores(by_words)
    print("best score, with an answer   ", with_answer[0], "to", with_answer[-1])
    print("best score, without an answer", without[0], "to", without[-1])
    print("best threshold and right decisions", ranking.best_threshold(with_answer, without),
          "of", len(probes()))
