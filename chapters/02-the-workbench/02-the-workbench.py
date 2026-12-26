# Databricks notebook source
# MAGIC %md
# MAGIC # The workbench: the baseline agent
# MAGIC
# MAGIC A model, instructions, four tools and a loop. Every later chapter changes one part of it.
# MAGIC
# MAGIC Run `setup/00-setup` first. The first half calls no model. The second half makes about 25 calls and runs
# MAGIC only if you set `call_models` to `yes`.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / "shared")]

from ctxlab import anatomy, config, search, tools
from ctxlab.agent import Agent, ScriptedModel
from ctxlab.models import Model

dbutils.widgets.dropdown("call_models", "no", ["no", "yes"])
CALL_MODELS = dbutils.widgets.get("call_models") == "yes"

spark.conf.set("spark.sql.session.timeZone", "UTC")
places = config.Places(spark)
bare, knowledge = places.name("bare"), places.name("knowledge")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Where the traces go
# MAGIC
# MAGIC Every run from here on, rehearsals included, leaves a trace in an MLflow experiment in your home folder.
# MAGIC Its path contains your user name.

# COMMAND ----------

import mlflow

user = spark.sql("SELECT current_user()").collect()[0][0]
mlflow.set_experiment(f"/Users/{user}/context-engineering")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The tools, by hand
# MAGIC
# MAGIC No agent yet: you call the four functions yourself. `word_search` stands in for the real search.

# COMMAND ----------

by_words = search.word_search(spark, knowledge)
kit = {tool.name: tool for tool in tools.make_tools(spark, bare, by_words)}

print(kit["order_status"].function(order_id="O002096"))
print(kit["run_sql"].function(
    query="SELECT sts, COUNT(*) FROM ord_hdr GROUP BY sts ORDER BY sts"))
print(kit["search_documents"].function(query="return window for an unused item"))

# COMMAND ----------

# MAGIC %md
# MAGIC What the model gets of a tool: this, and nothing else.

# COMMAND ----------

print(json.dumps(kit["order_status"].spec(), indent=2))

# COMMAND ----------

# MAGIC %md
# MAGIC ## A rehearsal
# MAGIC
# MAGIC We wrote the three replies of the "model". The tools and the loop are the real ones.

# COMMAND ----------

QUESTION = "What is in order O002232, and how long is its warranty?"
script = ScriptedModel(
    ("order_status", '{"order_id": "O002232"}'),
    ("search_documents", '{"query": "warranty on tents"}'),
    "Three Ridgeline 2P and three Ridgeline 4P tents. The warranty is 2 years.")

rehearsal = tools.baseline_agent(spark, places, script, by_words)
result = rehearsal.run(QUESTION)
print(result.report(), "\n")
print(json.dumps(result.history, indent=2, ensure_ascii=False))

# COMMAND ----------

# MAGIC %md
# MAGIC Every step sends all the messages before it. An estimate, characters divided by four:

# COMMAND ----------

specs = [tool.spec() for tool in rehearsal.tools.values()]
for step, request in enumerate(anatomy.requests_of_run(result.messages), 1):
    parts = anatomy.estimate(request, specs)
    print(step, sum(parts.values()), parts)

# COMMAND ----------

# MAGIC %md
# MAGIC ## When the model gets it wrong
# MAGIC
# MAGIC A broken argument, a tool that does not exist, a wrong id. The run goes on, and the model reads why.

# COMMAND ----------

clumsy = ScriptedModel(
    ("order_status", '{"order_id": "O002232"'),
    ("get_order", '{"id": "O002232"}'),
    ("order_status", '{"order_id": "2232"}'),
    "I could not find the order.")
print(tools.baseline_agent(spark, places, clumsy, by_words).run(QUESTION).report())

# COMMAND ----------

if not CALL_MODELS:
    dbutils.notebook.exit("The free half is done. Set call_models to yes for the rest.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## One call, no loop
# MAGIC
# MAGIC The model does not know the shop, so it can only ask for a tool.

# COMMAND ----------

model = Model(config.MODEL)
question = {"role": "user", "content": "What is the status of order O002096?"}
reply = model.ask([question], tools=[kit["order_status"].spec()])
print(json.dumps(reply, indent=2))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The real search
# MAGIC
# MAGIC Embeddings from the table that the setup wrote, cosine in Python. One short call per query.

# COMMAND ----------

by_meaning = search.python_search(spark, Model(config.EMBEDDING_SERVICE), knowledge)
for query in ("return window for an unused item", "I changed my mind about the boots. What now?"):
    print(query)
    for name, find in (("words", by_words), ("meaning", by_meaning)):
        print("  ", name, [(f["chunk_id"], f["score"]) for f in find(query)])

# COMMAND ----------

# MAGIC %md
# MAGIC ## The agent, with a trace
# MAGIC
# MAGIC The same question as in the rehearsal. Now the model decides.

# COMMAND ----------

agent = tools.baseline_agent(spark, places, model, by_meaning)
result = agent.run(QUESTION)
print(result.report(), "\n\n" + result.answer)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Six first questions
# MAGIC
# MAGIC Read them one by one: did it take the expected tool, and is the answer the expected one?

# COMMAND ----------

FIRST_QUESTIONS = [
    ("How many days do I have to return an unused item?", "search_documents", "30 days"),
    ("What is the status of order O002096, and was any money refunded?", "order_status",
     "settled, 155.50 dollars refunded"),
    ("How many orders has customer C00012 placed?", "customer_history or run_sql", "12"),
    ("What was our net revenue in June 2026?", "run_sql", "557,832.75 dollars"),
    ("The customer of order O002232 has used one tent on a trip. Can they still return it?",
     "search_documents", "inside the 30 days, for store credit only"),
    ("Do we offer gift wrapping?", "search_documents", "the documents do not say"),
]
runs = []
for question, expected_tool, expected in FIRST_QUESTIONS:
    runs.append(agent.run(question))
    print("=" * 100, question, f"expected: {expected} ({expected_tool})", runs[-1].report(),
          runs[-1].answer, sep="\n")
print("\nall six:", sum(r.prompt_tokens for r in runs), "in,",
      sum(r.completion_tokens for r in runs), "out")

# COMMAND ----------

# MAGIC %md
# MAGIC ## A second turn
# MAGIC
# MAGIC The agent keeps nothing between two runs. The history goes in again, with everything the tools returned.

# COMMAND ----------

first = runs[1]
print(agent.run("And who is the customer?").report())
print(agent.run("And who is the customer?", history=first.history).report())

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"stopped": [r.stopped for r in runs]}))
