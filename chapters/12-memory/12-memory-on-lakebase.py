# Databricks notebook source
# MAGIC %md
# MAGIC # Optional: the same memories in Lakebase
# MAGIC
# MAGIC The rest of the chapter does not need this notebook. It puts the memories of one invented customer in a
# MAGIC Postgres table and reads them in two ways: by topic, and by meaning. Then it stores the state of a
# MAGIC conversation there, with the checkpointer of LangGraph.
# MAGIC
# MAGIC **You need** a Lakebase project. Create it in the workspace first (Free Edition includes one per account) and
# MAGIC write its id in the widget `project`. The notebook creates a schema `memory_demo` there and drops it at the
# MAGIC end. It makes nine calls to the embedding model.

# COMMAND ----------

# MAGIC %pip install --quiet "psycopg[binary,pool]" langgraph langgraph-checkpoint-postgres

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

import pathlib
import sys
import time

import psycopg
from databricks.sdk import WorkspaceClient

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / folder) for folder in ("shared", "datagen")]

import customer_memories
from ctxlab import config
from ctxlab.models import Model

dbutils.widgets.text("project", "")
PROJECT = dbutils.widgets.get("project").strip()
if not PROJECT:
    dbutils.notebook.exit("Write the id of your Lakebase project in the widget `project`.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Connect
# MAGIC
# MAGIC The password is an OAuth token that lasts one hour. Postgres checks it only at login.

# COMMAND ----------

def login(project):
    """Where the first branch of a Lakebase project is, and a token to enter it."""
    w = WorkspaceClient()
    get = lambda path: w.api_client.do("GET", f"/api/2.0/postgres/{path}")                    # noqa: E731
    branch = get(f"projects/{project}/branches")["branches"][0]["name"]
    endpoint = get(f"{branch}/endpoints")["endpoints"][0]
    token = w.api_client.do("POST", "/api/2.0/postgres/credentials", body={"endpoint": endpoint["name"]})["token"]
    return {"host": endpoint["status"]["hosts"]["host"], "user": w.current_user.me().user_name,
            "password": token, "dbname": "databricks_postgres", "sslmode": "require"}


LOGIN = login(PROJECT)
db = psycopg.connect(**LOGIN, autocommit=True)
print(db.execute("SELECT version()").fetchone()[0].split(" on ")[0])

# COMMAND ----------

# MAGIC %md
# MAGIC ## One table for both kinds of recall

# COMMAND ----------

db.execute("CREATE EXTENSION IF NOT EXISTS vector")
db.execute("DROP SCHEMA IF EXISTS memory_demo CASCADE")
db.execute("CREATE SCHEMA memory_demo")
db.execute("""
CREATE TABLE memory_demo.memories (
  memory_id     text PRIMARY KEY,
  customer_id   text NOT NULL,
  topic         text NOT NULL,
  text          text NOT NULL,
  saved_on      date NOT NULL,
  superseded_on date,
  embedding     vector(1024)
)""")
db.execute("CREATE INDEX ON memory_demo.memories (customer_id, topic)")

embedder, customer = Model(config.EMBEDDING_SERVICE), customer_memories.make_customer(900)
notes = customer["memories"]
for first in range(0, len(notes), 8):
    part = notes[first:first + 8]
    for note, vector in zip(part, embedder.embed([n["text"] for n in part]), strict=True):
        db.execute("INSERT INTO memory_demo.memories VALUES (%s, %s, %s, %s, %s, %s, %s::vector)",
                   (note["memory_id"], note["customer_id"], note["topic"], note["text"], note["saved_on"],
                    note["superseded_on"], str(vector)))
print(len(notes), "memories saved")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Recall by topic, recall by meaning

# COMMAND ----------

BY_TOPIC = """
SELECT saved_on, text FROM memory_demo.memories
WHERE customer_id = %s AND topic = %s AND superseded_on IS NULL
ORDER BY saved_on"""

BY_MEANING = """
SELECT saved_on, text, 1 - (embedding <=> %s::vector) AS similarity
FROM memory_demo.memories
WHERE customer_id = %s AND superseded_on IS NULL
ORDER BY embedding <=> %s::vector
LIMIT 5"""

who, question = customer["customer_id"], "Has anything gone wrong with gear this customer bought?"
asked = str(embedder.embed([question])[0])
for name, sql, values in (("by topic", BY_TOPIC, (who, "repair")), ("by meaning", BY_MEANING, (asked, who, asked))):
    start = time.time()
    rows = db.execute(sql, values).fetchall()
    print(f"{name}, {1000 * (time.time() - start):.0f} ms")
    for row in rows:
        print("  ", *row)

# COMMAND ----------

# MAGIC %md
# MAGIC ## The state of a conversation
# MAGIC
# MAGIC The graph below calls no model: it counts the messages it can see. Every run opens a new pool and builds a
# MAGIC new graph, as a restarted server would. Only the `thread_id` connects two runs.

# COMMAND ----------

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import START, MessagesState, StateGraph
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool


def reply(state):
    return {"messages": [("ai", f"Messages I can see: {len(state['messages'])}")]}


async def use_demo_schema(connection):
    await connection.execute("SET search_path TO memory_demo")


async def talk(thread_id, text):
    """One turn of a conversation, with nothing kept in Python between two calls."""
    options = {**LOGIN, "autocommit": True, "row_factory": dict_row}
    async with AsyncConnectionPool(kwargs=options, open=False,
                                   configure=use_demo_schema) as pool:
        checkpointer = AsyncPostgresSaver(pool)
        await checkpointer.setup()             # creates its tables the first time
        graph = StateGraph(MessagesState).add_node(reply).add_edge(START, "reply")
        agent = graph.compile(checkpointer=checkpointer)
        config = {"configurable": {"thread_id": thread_id}}
        state = await agent.ainvoke({"messages": [("user", text)]}, config)
    return state["messages"][-1].content

# COMMAND ----------

print("monday:", await talk("K0900-monday", "I wear boot size 43."))
print("monday:", await talk("K0900-monday", "Which size did I say?"))
print("friday:", await talk("K0900-friday", "Which size did I say?"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Clean up

# COMMAND ----------

db.execute("DROP SCHEMA memory_demo CASCADE")
db.close()
