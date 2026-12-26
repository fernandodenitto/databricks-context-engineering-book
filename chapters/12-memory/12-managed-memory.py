# Databricks notebook source
# MAGIC %md
# MAGIC # Optional: managed sessions and managed memory
# MAGIC
# MAGIC Databricks runs the store, on Lakebase, and you never see a table. Both features are in Beta: a workspace admin
# MAGIC turns on **Agent Memory Sessions** on the Previews page.
# MAGIC
# MAGIC The notebook creates a session store and a memory store, holds one conversation, starts a second one, and
# MAGIC deletes both stores at the end. It calls no chat model. You pay for the Lakebase instance behind the stores.

# COMMAND ----------

# MAGIC %pip install --quiet "databricks-agentbricks>=0.7.0"

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

from databricks.sdk import WorkspaceClient
from databricks_agentkit import AgentKitClient

client = AgentKitClient(WorkspaceClient())
# create() fails if the store exists: then use get()
sessions = client.session_stores.create("lakeshore-sessions")
memory = client.memory_stores.create("lakeshore-memory")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Monday: a conversation, and one fact worth keeping

# COMMAND ----------

ACTOR = "K0900"         # in an application: the identity that you verified

monday = sessions.add(actor_id=ACTOR, session_id="K0900-monday")
monday.append_items([
    {"type": "message", "role": "user", "content": "43 is tight. I take 44 now."},
    {"type": "message", "role": "assistant", "content": "Noted: size 44."}])
memory.put(actor_id=ACTOR, path="/sizes/boots.md",
           content="Takes boot size 44. Size 43 was too tight.",
           description="Boot size of the customer")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Friday: a new conversation

# COMMAND ----------

friday = sessions.add(actor_id=ACTOR, session_id="K0900-friday")
print("messages in this conversation:", len(list(friday.list_items())))
for found in memory.search(actor_id=ACTOR, query="boot size", limit=5):
    print(found.score, found.memory.path, "|", found.memory.content)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Back to Monday
# MAGIC
# MAGIC A session is found by its id alone, whoever asks. The check of the owner is ours.

# COMMAND ----------

def reopen(session_id, actor):
    """The messages of a conversation, oldest first, if it belongs to this actor."""
    session = sessions.get(session_id)
    if session.actor_id != actor:
        raise PermissionError("This conversation belongs to somebody else.")
    return [item.data for item in session.list_items(order_by="create_time asc")]


for message in reopen("K0900-monday", ACTOR):
    print(message["role"], "|", message["content"])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Clean up
# MAGIC
# MAGIC Deleting a session store does not delete memories. Each store needs its own delete.

# COMMAND ----------

sessions.delete()
memory.delete()
