# Databricks notebook source
# MAGIC %md
# MAGIC # Optional: the same questions on AI Search
# MAGIC
# MAGIC > **Run on 26 December 2026.** Free Edition gives you one endpoint. The first index took about 20 minutes
# MAGIC > (`setup/01-search-index`). Results: `results/ai-search.json`.
# MAGIC
# MAGIC 1. Run `setup/00-setup` and `setup/01-search-index`. The second makes the endpoint.
# MAGIC 2. Run this notebook with `action` = `create`. It makes a table with two date columns and an index on it.
# MAGIC 3. Run it with `action` = `delete` when you are done. The endpoint is deleted by `setup/01-search-index`.
# MAGIC
# MAGIC No chat model is called unless you set `ask_agent`. The index embeds 54 chunks and at most 222 queries, about 8,000 tokens.

# COMMAND ----------

import functools
import json
import pathlib
import sys
import time

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / "chapters" / "09-retrieval-signal"),
                *(str(ROOT / folder) for folder in ("shared", "datagen"))]

import search_measures as measures
from ctxlab import config
from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import DatabricksError, NotFound

dbutils.widgets.dropdown("action", "create", ["create", "delete"])
ACTION = dbutils.widgets.get("action")
dbutils.widgets.dropdown("ask_agent", "no", ["no", "yes"])
w, knowledge = WorkspaceClient(), config.Places(spark).name("knowledge")
ENDPOINT, TABLE = "context_engineering", f"{knowledge}.chunks_dated"
INDEX, TODAY = f"{TABLE}_index", 20260630

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bring the dates to the chunks
# MAGIC
# MAGIC The table of chunks does not know that a document was replaced. Only `documents` does.

# COMMAND ----------

spark.sql(f"""
    CREATE OR REPLACE TABLE {TABLE}
    TBLPROPERTIES (delta.enableChangeDataFeed = true) AS
    SELECT c.chunk_id, c.doc_id, c.chunk_text, d.doc_type,
           CAST(replace(d.updated_date, '-', '') AS INT) AS valid_from,
           CAST(replace(COALESCE(d.superseded_on, '9999-12-31'),
                        '-', '') AS INT) AS valid_to
    FROM {knowledge}.chunks c
    JOIN {knowledge}.documents d ON d.doc_id = c.doc_id""")

# COMMAND ----------

if ACTION == "create":
    try:
        w.vector_search_indexes.get_index(INDEX)
        w.vector_search_indexes.sync_index(INDEX)
    except NotFound:
        w.api_client.do("POST", "/api/2.0/vector-search/indexes", body={
            "name": INDEX, "endpoint_name": ENDPOINT, "primary_key": "chunk_id", "index_type": "DELTA_SYNC",
            "delta_sync_index_spec": {
                "source_table": TABLE, "pipeline_type": "TRIGGERED",
                "embedding_source_columns": [{"name": "chunk_text",
                                              "embedding_model_endpoint_name": config.EMBEDDING_MODEL}]}})
    start = time.time()
    while not (status := w.vector_search_indexes.get_index(INDEX).status).ready:
        assert time.time() - start < 2700, f"Not ready after 45 minutes: {status.message}"
        time.sleep(30)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Three kinds of query, with and without the filter

# COMMAND ----------

IN_FORCE = {"valid_from <=": TODAY, "valid_to >": TODAY}


def search_index(query_type, filters=None, k=10):
    """A search function on the index, in the form that the measures expect."""
    def search(question):
        reply = w.vector_search_indexes.query_index(
            index_name=INDEX, columns=["chunk_id", "doc_id", "chunk_text"],
            query_text=question, query_type=query_type, num_results=k,
            filters_json=json.dumps(filters) if filters else None)
        return [{"chunk_id": r[0], "doc_id": r[1], "text": r[2], "score": r[-1]}
                for r in reply.result.data_array or []]
    return search


results = {}
if ACTION == "create":
    for query_type in ("ANN", "HYBRID", "FULL_TEXT"):
        for name, filters in (("all", None), ("in force", IN_FORCE)):
            search = functools.cache(search_index(query_type, filters))          # each question is sent once
            with_answer, without = measures.top_scores(search)
            results[f"{query_type}, {name}"] = {
                "recall": measures.recall_at(search), "with": [with_answer[0], with_answer[-1]],
                "without": [without[0], without[-1]]}
            print(query_type, name, results[f"{query_type}, {name}"])

# COMMAND ----------

# MAGIC %md
# MAGIC ## A reranker, if your workspace has it
# MAGIC
# MAGIC Free Edition refused it in December 2026. The cell prints the refusal and goes on.

# COMMAND ----------

def rerank(question, k=5):
    """Hybrid search, then the Databricks reranker."""
    path = f"/api/2.0/vector-search/indexes/{INDEX}/query"
    return w.api_client.do("POST", path, body={
        "query_text": question, "query_type": "HYBRID", "num_results": k,
        "columns": ["chunk_id", "chunk_text"], "debug_level": 1,
        "reranker": {"model": "databricks_reranker",
                     "parameters": {"columns_to_rerank": ["chunk_text"]}}})


if ACTION == "create":
    try:
        reply = rerank("Can a used tent be returned?")
        print(reply.get("debug_info"), [row[0] for row in reply["result"]["data_array"]])
    except DatabricksError as error:
        print("No reranker here:", error)

# COMMAND ----------

# MAGIC %md
# MAGIC ## What the filter means for an answer
# MAGIC
# MAGIC The agent of Chapter 2 answers the same question ten times with each search. Set `ask_agent` to `yes`: 20 runs,
# MAGIC about 35,000 tokens.

# COMMAND ----------

def for_agent(filters):
    """The search of this notebook with three results, in the form the agent expects."""
    return search_index("ANN", filters, k=3)


answers = {}
if ACTION == "create" and dbutils.widgets.get("ask_agent") == "yes":
    from ctxlab import tools
    for name, filters in (("all", None), ("in force", IN_FORCE)):
        agent = tools.baseline_agent(spark, config.Places(spark), search=for_agent(filters))
        answers[name] = [agent.run("How many days do I have to return an unused item?").answer for _ in range(10)]
        print(name, sum("30" in a for a in answers[name]), "of 10 say 30 days,",
              sum("14" in a for a in answers[name]), "say 14")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Clean up

# COMMAND ----------

if ACTION == "delete":
    w.vector_search_indexes.delete_index(INDEX)
    spark.sql(f"DROP TABLE IF EXISTS {TABLE}")

dbutils.notebook.exit(json.dumps(results))
