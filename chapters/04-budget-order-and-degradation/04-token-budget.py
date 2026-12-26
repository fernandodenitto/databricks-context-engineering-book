# Databricks notebook source
# MAGIC %md
# MAGIC # A token budget, element by element
# MAGIC
# MAGIC Which element uses the window, how much room an answer needs, and what a reasoning effort costs.
# MAGIC
# MAGIC Run `setup/00-setup` first. The first half calls no model. `call_models` = `yes` makes 3 calls, about
# MAGIC 20,000 tokens. `read_usage` = `yes` reads a system table that your workspace may not have.

# COMMAND ----------

import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
CHAPTER = ROOT / "chapters" / "04-budget-order-and-degradation"
sys.path[:0] = [str(CHAPTER)] + [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

import partner_terms
import token_budget
from ctxlab import config, search, text_experiment
from ctxlab.models import Model

dbutils.widgets.dropdown("call_models", "no", ["no", "yes"])
dbutils.widgets.dropdown("read_usage", "no", ["no", "yes"])
spark.conf.set("spark.sql.session.timeZone", "UTC")
places = config.Places(spark)

# COMMAND ----------

# MAGIC %md
# MAGIC ## One question, with and without a detour
# MAGIC
# MAGIC We wrote the requests of the "model". The tools and the rows are the real ones. Sizes are estimates.

# COMMAND ----------

by_words = search.word_search(spark, places.name("knowledge"))
for requests in (token_budget.DETOUR, token_budget.DIRECT):
    messages, specs = token_budget.staged_run(spark, places, by_words, requests)
    token_budget.budget_report(messages, specs, token_budget.BUDGET)
    print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## A limit for the answer, from saved answers

# COMMAND ----------

token_budget.answers_cut()

# COMMAND ----------

# MAGIC %md
# MAGIC ## The largest requests of the week, per model service

# COMMAND ----------

LARGEST = """
SELECT endpoint_name,
       COUNT(*)                                   AS calls,
       percentile(input_tokens, 0.95)             AS p95_input,
       percentile(output_tokens, 0.95)            AS p95_output,
       SUM(token_details.output_reasoning_tokens) AS reasoning_tokens
FROM system.ai_gateway.usage
WHERE event_time >= current_timestamp() - INTERVAL 7 DAYS
GROUP BY endpoint_name
ORDER BY p95_input DESC
"""
if dbutils.widgets.get("read_usage") == "yes":
    display(spark.sql(LARGEST))

# COMMAND ----------

if dbutils.widgets.get("call_models") == "no":
    dbutils.notebook.exit("The free half is done. Set call_models to yes for the efforts.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The same questions at three efforts
# MAGIC
# MAGIC Twelve questions show what an effort costs. They are too few to show what it is worth.

# COMMAND ----------

model = Model(config.MODEL)
task = partner_terms.make_tasks([201])[0]            # a sheet no run uses
for effort in ("low", "medium", "high"):
    reply = model.ask(task["prompts"]["short"], max_tokens=8000,
                      reasoning_effort=effort)
    rows = text_experiment.score(task, reply, 8000)
    print(f"{effort:<8}{reply['completion_tokens']:>6} tokens"
          f"{reply['seconds']:>7} s{sum(r['is_correct'] for r in rows):>4} of 12"
          f"  {reply['finish_reason']}")

# COMMAND ----------

dbutils.notebook.exit("Done.")
