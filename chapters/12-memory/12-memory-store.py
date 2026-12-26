# Databricks notebook source
# MAGIC %md
# MAGIC # A memory for the assistant, on one Delta table
# MAGIC
# MAGIC The baseline agent of Chapter 2 forgets everything when a run ends. This notebook gives it a store, three
# MAGIC tools and two conversations. The first half calls no model: the replies are a script.
# MAGIC
# MAGIC Set the widget `call_models` to `yes` for the last part: five calls, about 5,000 tokens.

# COMMAND ----------

import pathlib
import sys
from datetime import date

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / folder) for folder in ("shared", "datagen")]

import customer_memories
from ctxlab import config, tools
from ctxlab.agent import Agent, ScriptedModel
from ctxlab.memory_store import MemoryStore, TaskState, as_element, extract, memory_tools
from ctxlab.models import Model

dbutils.widgets.dropdown("call_models", "no", ["no", "yes"])

lab = config.Places(spark).name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")
TABLE = f"{lab}.memories"

# COMMAND ----------

# MAGIC %md
# MAGIC ## A fact, a correction, and the history

# COMMAND ----------

store = MemoryStore(spark, TABLE, "K0900")
store.forget_customer()                                   # so that the notebook can run again
january, april = date(2026, 1, 12), date(2026, 4, 3)
for topic, text, session, day in [
        ("boot_size", "Wears boot size 43.", "K0900-s01", january),
        ("trip", "Is planning a week in Moab in May 2026.", "K0900-s01", january),
        ("boot_size", "43 has become too tight, takes 44.", "K0900-s02", april)]:
    store.remember(topic, text, source=session, day=day)

print(as_element(store.current()), "\n")
for row in store.history("boot_size"):
    print(row["saved_on"], "to", row["superseded_on"], "|", row["text"])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Two conversations, with a scripted model
# MAGIC
# MAGIC The two agents share nothing but the table. The second one starts from an empty history.

# COMMAND ----------

def agent_for(customer_id, session_id, model):
    """An agent for one conversation. The application says who the customer is."""
    store = MemoryStore(spark, TABLE, customer_id)
    always = as_element(store.current("contact_channel"))
    instructions = f"{tools.INSTRUCTIONS}\n\n{always}"
    return Agent(model, instructions, memory_tools(store, session_id))


MemoryStore(spark, TABLE, "K0901").forget_customer()
monday = agent_for("K0901", "K0901-s01", ScriptedModel(
    ("remember", '{"topic": "contact_channel", "text": "Wants texts, no calls."}'),
    ("remember", '{"topic": "glove_size", "text": "Wears glove size 8."}'),
    "Noted: text messages only, and glove size 8."))
result = monday.run("Please text me, don't call. And my gloves are an 8.")
print(result.report(), "\n")

friday = agent_for("K0901", "K0901-s02", ScriptedModel(
    ("recall", '{"topic": "glove_size"}'), "Size 8. We will text you."))
result = friday.run("Can you order gloves in my size?")
print(friday.instructions.split("\n\n")[-1], "\n")
print(result.report(), "\n")
print(result.messages[3]["content"])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Another customer sees nothing, and forgetting works

# COMMAND ----------

stranger = MemoryStore(spark, TABLE, "K0902")
print("K0902 sees", len(stranger.current()), "memories")
print("deleted", MemoryStore(spark, TABLE, "K0901").forget("glove_size"), "row")
print(as_element(MemoryStore(spark, TABLE, "K0901").current()))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The state of a task that is interrupted
# MAGIC
# MAGIC Three steps, and the second one fails the first time. The second attempt starts from the table: it does not
# MAGIC repeat the first step.

# COMMAND ----------

STATE, outages = f"{lab}.task_state", ["warehouse system not reachable"]
spark.sql(f"DROP TABLE IF EXISTS {STATE}")


def find_orders(results):
    print("  looking for orders")
    return ["O001358", "O002096"]


def check_stock(results):
    if outages:
        raise ConnectionError(outages.pop())
    print("  checking the stock for", results["orders"])
    return {"O001358": 4, "O002096": 0}


def draft(results):
    ready = [order for order, pieces in results["stock"].items() if pieces]
    return "Can be replaced today: " + ", ".join(ready)


steps = {"orders": find_orders, "stock": check_stock, "draft": draft}
for attempt in (1, 2):
    print("attempt", attempt)
    try:
        print(" ", TaskState(spark, STATE, "recall-17").run(steps)["draft"])
    except ConnectionError as error:
        print("  failed:", error)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Writing memories after a conversation, with a model
# MAGIC
# MAGIC A model reads four earlier conversations of an invented customer and lists the lasting facts. The generator
# MAGIC knows what was said, so we can count the topics it found and those it missed. Four conversations are an
# MAGIC example, not a measurement.

# COMMAND ----------

if dbutils.widgets.get("call_models") == "yes":
    model, customer = Model(config.MODEL), customer_memories.make_customer(900)
    print(model.ask([{"role": "user", "content": "Say ready."}])["text"])
    for session in customer["sessions"][:4]:
        facts = extract(model, session["messages"], list(customer_memories.TOPICS))
        said = [m for m in customer["memories"] if m["source_session"] == session["session_id"]]
        print(f"\n{session['session_id']}: {len(said)} facts said, {len(facts)} written")
        print("  missed:", sorted({m["topic"] for m in said} - {f["topic"] for f in facts}) or "no topic")
        for fact in facts:
            print(f"  {fact['topic']:<16}{fact['text']}")

# COMMAND ----------

dbutils.notebook.exit("done")
