# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment 1: does a longer context make the answer worse?
# MAGIC
# MAGIC A model answers questions about the terms of partner shops. Every notice it needs is in the context.
# MAGIC We add text around those notices, unrelated or very similar, and we move the notices.
# MAGIC
# MAGIC The hypotheses are in `HYPOTHESIS.md`, written before the first run. The notebook needs no data from
# MAGIC `setup/00-setup`, only the schema `lab` that it creates.
# MAGIC
# MAGIC - Every answer is saved. If the run stops, run the notebook again: it continues.
# MAGIC - The defaults run the pilot: 2 sheets, 5 arms, 10 calls, about 200,000 tokens.
# MAGIC - The full run: `stage` = `full`, 12 sheets, 60 calls, about 1.2 million tokens. Expect several days on
# MAGIC   Free Edition.
# MAGIC - To look at the analysis without calling a model, set `max_calls` to 0.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
CHAPTER = ROOT / "chapters" / "04-budget-order-and-degradation"
sys.path[:0] = [str(CHAPTER)] + [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

import ch04_design
import pandas as pd
import partner_terms
from ctxlab import config, text_experiment
from ctxlab.models import Model

dbutils.widgets.dropdown("stage", "pilot", ["pilot", "full"])
dbutils.widgets.dropdown("level", "standard", list(partner_terms.LEVELS))
dbutils.widgets.text("arms", "all")
dbutils.widgets.text("max_calls", "60")
dbutils.widgets.text("max_tokens", "8000")
STAGE, LEVEL = dbutils.widgets.get("stage"), dbutils.widgets.get("level")
MAX_CALLS, MAX_TOKENS = int(dbutils.widgets.get("max_calls")), int(dbutils.widgets.get("max_tokens"))
EXPERIMENT = f"ch04-{STAGE}-{LEVEL}"

lab = config.Places(spark).name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")
TABLE = f"{lab}.text_answers"
models = {config.MODEL: Model(config.MODEL)}

# COMMAND ----------

# MAGIC %md
# MAGIC ## The sheets
# MAGIC
# MAGIC One sheet is one call: twelve questions over one set of notes. The truth is computed when the notices
# MAGIC are made, so no model and no person judges an answer.

# COMMAND ----------

numbers = ch04_design.PILOT_SHEETS if STAGE == "pilot" else ch04_design.FULL_SHEETS
tasks = partner_terms.make_tasks(numbers, LEVEL)
ARMS = list(tasks[0]["prompts"])
if dbutils.widgets.get("arms") != "all":
    ARMS = [a.strip() for a in dbutils.widgets.get("arms").split(",")]

for question in tasks[0]["sheet"]["questions"][:6]:
    print(question["kind"], "|", question["question"], "|", question["truth"])
    print("   ", "\n    ".join(question["evidence"]))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The five contexts
# MAGIC
# MAGIC The notices that answer the questions are the same in every arm. Only the text around them changes, and
# MAGIC in `similar_long_moved` their place.

# COMMAND ----------

for arm, messages in tasks[0]["prompts"].items():
    notes = messages[1]["content"].splitlines()
    print(f"{arm:<20}{len(notes):>6} lines{sum(len(m['content']) for m in messages):>9,} characters")
print("\n".join(tasks[0]["prompts"]["unrelated_long"][1]["content"].splitlines()[200:212]))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Run
# MAGIC
# MAGIC The run also stops before it passes the token budget of the whole experiment, pilot included.

# COMMAND ----------

new = text_experiment.run(spark, TABLE, EXPERIMENT, tasks, models, ARMS, max_calls=MAX_CALLS, max_tokens=MAX_TOKENS,
                          token_budget=ch04_design.TOKEN_BUDGET, budget_prefix="ch04-")
print(new, "new calls,", f"{text_experiment.tokens_spent(spark, TABLE, 'ch04-'):,} tokens spent so far")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per arm
# MAGIC
# MAGIC `missing` counts questions without an answer line, `cut` those lost because the reply reached its limit.
# MAGIC Both count as wrong. Many of them mean a problem of format or length, not of understanding.

# COMMAND ----------

rows = [r.asDict() for r in spark.sql(f"SELECT * FROM {TABLE} WHERE experiment = '{EXPERIMENT}'").collect()]
arms_table = text_experiment.per_arm(rows)
kinds_table = text_experiment.per_arm(rows, "kind", "arm")
places_table = text_experiment.per_arm([r for r in rows if r["arm"] == "similar_long"], "arm", "position")
if rows:
    display(pd.DataFrame(arms_table))
    display(pd.DataFrame(kinds_table))
    display(pd.DataFrame(places_table))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per pair of arms
# MAGIC
# MAGIC Three comparisons test the hypotheses, and `p_holm` corrects for them. The others describe. Differences are
# MAGIC B minus A, as a share: -0.15 is 15 points lost.

# COMMAND ----------

PRIMARY = [("short", "unrelated_long"), ("unrelated_long", "similar_long"), ("edge", "middle")]
OTHERS = [("short", "similar_mid"), ("similar_mid", "similar_long"), ("short", "similar_long")]
pairs = text_experiment.compare(rows + partner_terms.by_position(rows), PRIMARY + OTHERS)
pairs = text_experiment.rounded(text_experiment.holm(pairs, PRIMARY))
if pairs:
    display(pd.DataFrame(pairs))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The rule of the pilot
# MAGIC
# MAGIC The pilot tests nothing. It says whether the task leaves room for a difference, and what a call costs.

# COMMAND ----------

accuracy, advice = {line["arm"]: line["accuracy"] for line in arms_table}, None
if STAGE == "pilot" and {"short", "similar_long"} <= set(accuracy):
    if accuracy["short"] < 70:
        advice = "short is below 70%: the task is hard without any filler. Pilot at 'easier' with arms short,similar_long."
    elif accuracy["similar_long"] > 95:
        advice = "similar_long is above 95%: no room. Run the pilot at 'harder' with arms short,similar_long."
    else:
        advice = "Room on both sides: run stage 'full' at this level."
    print(advice)

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"new_calls": new, "answers": len(rows), "arms": arms_table, "pairs": pairs,
                                  "advice": advice}, default=str))
