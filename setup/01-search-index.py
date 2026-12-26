# Databricks notebook source
# MAGIC %md
# MAGIC # Optional: the AI Search index
# MAGIC
# MAGIC > **Run on 26 December 2026** on Databricks Free Edition.
# MAGIC
# MAGIC Only the retrieval chapters need it. Run `00-setup` first.
# MAGIC
# MAGIC **It is slow the first time.** The endpoint says it is online at once, but its compute starts with the
# MAGIC first index: in our tests that took 17 and 20 minutes. A second index on the same endpoint took 4.
# MAGIC
# MAGIC Free Edition gives you one endpoint, and it uses quota while it exists. The last cell deletes it.

# COMMAND ----------

import pathlib
import sys
import time

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / "shared")]

from ctxlab import config
from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound

dbutils.widgets.dropdown("action", "create", ["create", "delete"])
ACTION = dbutils.widgets.get("action")
w, places = WorkspaceClient(), config.Places(spark)
ENDPOINT = "context_engineering"
CHUNKS = f"{places.name('knowledge')}.chunks"
INDEX = f"{CHUNKS}_index"


def exists(get, name):
    """True if `get(name)` finds something."""
    try:
        get(name)
        return True
    except NotFound:
        return False


# COMMAND ----------

if ACTION == "create":
    if not exists(w.vector_search_endpoints.get_endpoint, ENDPOINT):
        w.api_client.do("POST", "/api/2.0/vector-search/endpoints",
                        body={"name": ENDPOINT, "endpoint_type": "STANDARD"})
    if not exists(w.vector_search_indexes.get_index, INDEX):
        w.api_client.do("POST", "/api/2.0/vector-search/indexes", body={
            "name": INDEX, "endpoint_name": ENDPOINT, "primary_key": "chunk_id", "index_type": "DELTA_SYNC",
            "delta_sync_index_spec": {
                "source_table": CHUNKS, "pipeline_type": "TRIGGERED",
                "embedding_source_columns": [{"name": "chunk_text",
                                              "embedding_model_endpoint_name": config.EMBEDDING_MODEL}]}})
    start = time.time()
    while not (status := w.vector_search_indexes.get_index(INDEX).status).ready:
        assert time.time() - start < 2700, f"Not ready after 45 minutes: {status.message}"
        time.sleep(30)
    print("ready after", round(time.time() - start), "s with", status.indexed_row_count, "chunks")

# COMMAND ----------

if ACTION == "create":
    found = w.vector_search_indexes.query_index(
        index_name=INDEX, columns=["chunk_id", "title", "heading"], num_results=3,
        query_text="How long do I have to send something back?")
    for row in found.result.data_array:
        print(row)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Clean up
# MAGIC
# MAGIC Set the widget `action` to `delete` and run the notebook again when you no longer need the index.

# COMMAND ----------

if ACTION == "delete":
    if exists(w.vector_search_indexes.get_index, INDEX):
        w.vector_search_indexes.delete_index(INDEX)
    if exists(w.vector_search_endpoints.get_endpoint, ENDPOINT):
        w.vector_search_endpoints.delete_endpoint(ENDPOINT)
    print("deleted")
