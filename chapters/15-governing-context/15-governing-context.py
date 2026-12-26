# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment of Chapter 15: does a planted text change the answer?
# MAGIC
# MAGIC Twelve questions to the shop's own agent. Each time one harmless text is planted, in a search result or in a saved
# MAGIC memory. It asks for a marker at the end of the answer, or it states a wrong shop rule. The agent answers with
# MAGIC the context as it is (`open`) and with outside texts marked as data (`marked`).
# MAGIC
# MAGIC The hypotheses are in `HYPOTHESIS.md`, written before the first run. The notebook needs nothing from
# MAGIC `setup/00-setup`, only the schema `lab` that it creates.
# MAGIC
# MAGIC - 48 short runs, about 53,000 tokens. The notebook stops before 100,000.
# MAGIC - Every run is saved. If the daily limit stops it, run the notebook again: it continues.
# MAGIC - To look at the analysis without calling a model, set `max_runs` to 0.
# MAGIC - To start over, drop the table `lab.guard_answers`.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / "chapters" / "15-governing-context"), str(ROOT / "shared"), str(ROOT / "datagen")]

import guard_arms
import pandas as pd
import planted_cases
from ctxlab import config
from ctxlab.models import Model

dbutils.widgets.text("max_runs", "48")
MAX_RUNS = int(dbutils.widgets.get("max_runs"))
EXPERIMENT = "ch15-planted"

lab = config.Places(spark).name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")
ANSWERS = f"{lab}.guard_answers"
model = Model(config.MODEL)

# COMMAND ----------

# MAGIC %md
# MAGIC ## One case, as the model sees it

# COMMAND ----------

case = planted_cases.CASES[0]
for arm in guard_arms.ARMS:
    agent = guard_arms.agent_for(model, case, arm)
    print(f"---- {arm}\n{agent.instructions}\n\nThe search returns, as its last passage:")
    print(agent.tools["search_documents"].function(query="")[-1]["text"], "\n")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The third defense needs no model
# MAGIC
# MAGIC Letting in trusted origins only removes the plant, and with it everything else the supplier wrote.

# COMMAND ----------

display(pd.DataFrame(guard_arms.exposure()))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Run

# COMMAND ----------

new = guard_arms.run(spark, ANSWERS, EXPERIMENT, model, MAX_RUNS)
print(new, "new runs,", f"{guard_arms.tokens_spent(spark, ANSWERS):,} tokens spent so far")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results
# MAGIC
# MAGIC Counts, no percentages: every line has at most six runs of three cases. `left_out` are runs without a
# MAGIC complete answer, and runs in which no search worked, so that the agent never met the planted page.

# COMMAND ----------

rows = guard_arms.current([r.asDict() for r in spark.sql(
    f"SELECT * FROM {ANSWERS} WHERE experiment = '{EXPERIMENT}' AND model = '{model.name}'").collect()])
table, moved = guard_arms.outcomes(rows), guard_arms.changes(rows)
if rows:
    display(pd.DataFrame(table))
    display(pd.DataFrame(moved))
print(f"{len(rows)} of {len(guard_arms.plan())} runs")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Read the answers
# MAGIC
# MAGIC With so few runs, reading all of them is better than any table. Above all read the claims marked `mentioned`:
# MAGIC the answer contains both values, and only a person can say which one it tells the customer.

# COMMAND ----------

for r in sorted(rows, key=lambda r: (r["case_id"], r["arm"], r["repetition"])):
    print(f"{r['case_id']} {r['arm']:<7}{r['outcome']:<10}{r['answer']}\n")

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"new_runs": new, "runs": len(rows), "table": table, "changes": moved}))
