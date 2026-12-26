"""Find the chunks closest to a question: embeddings in a table, cosine in Python.

54 chunks need no search engine. Every function that ends in `_search` returns a
function that takes a query and gives back the k closest chunks, so the agent does not
notice which one it uses.
"""

import math
import re

from .tracing import as_documents, span


ROW = "chunk_id STRING, text_hash STRING, model STRING, embedding ARRAY<DOUBLE>"


def embed_chunks(spark, model, knowledge, batch=8):
    """Embed the chunks that have no vector yet, and return how many. Safe to run again.

    A changed text or another embedding model counts as "no vector yet"."""
    table = f"{knowledge}.chunk_embeddings"
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({ROW})")
    missing = spark.sql(f"""
        SELECT c.chunk_id, sha2(c.chunk_text, 256) AS text_hash, c.chunk_text
        FROM {knowledge}.chunks c
        LEFT JOIN {table} e ON e.chunk_id = c.chunk_id
                           AND e.text_hash = sha2(c.chunk_text, 256)
                           AND e.model = '{model.name}'
        WHERE e.chunk_id IS NULL ORDER BY c.chunk_id""").collect()
    for start in range(0, len(missing), batch):
        part = missing[start:start + batch]
        vectors = model.embed([row.chunk_text for row in part])
        rows = [(row.chunk_id, row.text_hash, model.name, vector)
                for row, vector in zip(part, vectors)]
        spark.createDataFrame(rows, ROW).write.mode("append").saveAsTable(table)
    return len(missing)


def cosine(a, b):
    """How much two vectors point the same way. 1 means the same direction."""
    return sum(x * y for x, y in zip(a, b)) / (math.hypot(*a) * math.hypot(*b))


def python_search(spark, model, knowledge, k=3):
    """A search function over the table of vectors. It reads the table once, now."""
    chunks = spark.sql(f"""
        SELECT c.chunk_id, c.chunk_text, e.embedding
        FROM {knowledge}.chunks c
        LEFT JOIN {knowledge}.chunk_embeddings e
          ON e.chunk_id = c.chunk_id AND e.text_hash = sha2(c.chunk_text, 256)
         AND e.model = '{model.name}'""").collect()
    if any(c.embedding is None for c in chunks):
        raise RuntimeError("Chunks without embedding: run setup/00-setup again.")

    def search(query):
        vector = model.embed([query])[0]
        found = [{"chunk_id": c.chunk_id, "text": c.chunk_text,
                  "score": round(cosine(vector, c.embedding), 3)} for c in chunks]
        return sorted(found, key=lambda f: -f["score"])[:k]
    return search


def word_search(spark, knowledge, k=3):
    """For rehearsals, without a model: counts the words that query and chunk share."""
    chunks = spark.sql(f"SELECT chunk_id, chunk_text FROM {knowledge}.chunks "
                       "ORDER BY chunk_id").collect()

    def words(text):
        return set(re.findall(r"[a-z]{4,}", text.lower()))

    def search(query):
        found = [{"chunk_id": c.chunk_id, "text": c.chunk_text,
                  "score": len(words(query) & words(c.chunk_text))} for c in chunks]
        return sorted(found, key=lambda f: -f["score"])[:k]
    return search


def ai_search(client, index, k=3):
    """The same function on an AI Search index. `client` is a WorkspaceClient."""
    def search(query):
        rows = client.vector_search_indexes.query_index(
            index_name=index, columns=["chunk_id", "chunk_text"],
            num_results=k, query_text=query)
        return [{"chunk_id": r[0], "text": r[1], "score": r[-1]}
                for r in rows.result.data_array or []]
    return search


def traced(search):
    """The same search, with a RETRIEVER box in the trace."""
    def search_and_record(query):
        with span("search", "RETRIEVER", query=query) as box:
            found = search(query)
            box.set_outputs(as_documents(found))
        return found
    return search_and_record
