# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment of Chapter 14: what should an agent hand over?
# MAGIC
# MAGIC A job has two stages. One agent does the first: it chooses a supplier. Then the job is copied, and the second
# MAGIC stage is done by the same agent, or by a new one that got only the task, a summary, or structured notes.
# MAGIC The second stage either continues the first (dependent) or is about another order (separable).
# MAGIC
# MAGIC The hypotheses are in `HYPOTHESIS.md`, written before the first run. The notebook needs no data from
# MAGIC `setup/00-setup`, only the schema `lab` that it creates.
# MAGIC
# MAGIC - Every run of an agent is saved. If the notebook stops, run it again: it continues.
# MAGIC - The defaults run the pilot: 6 jobs, 54 legs, about 150,000 tokens if the model reads several records at a
# MAGIC   time, about 207,000 if it reads them one by one.
# MAGIC - The full run: `stage` = `full`, up to 30 other jobs, 0.75 to 1.05 million tokens. Expect several days on Free
# MAGIC   Edition. It stops before 1.5 million tokens for the whole experiment.
# MAGIC - To look at the analysis without calling a model, set `max_legs` to 0.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
CHAPTER = ROOT / "chapters" / "14-several-agents-long-tasks"
sys.path[:0] = [str(CHAPTER)] + [str(ROOT / folder) for folder in ("shared", "datagen")]

import ch14_analysis as analysis
import ch14_design as design
import pandas as pd
import restock_jobs
import team_arms
from ctxlab import config, team_experiment
from ctxlab.models import Model

dbutils.widgets.dropdown("stage", "pilot", ["pilot", "full"])
dbutils.widgets.dropdown("level", "standard", list(restock_jobs.LEVELS))
dbutils.widgets.text("max_legs", "300")
STAGE, LEVEL = dbutils.widgets.get("stage"), dbutils.widgets.get("level")
MAX_LEGS = int(dbutils.widgets.get("max_legs"))
EXPERIMENT = f"ch14-{STAGE}-{LEVEL}"

lab = config.Places(spark).name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")
numbers = design.PILOT_JOBS if STAGE == "pilot" else design.FULL_JOBS
jobs = [restock_jobs.make_job(n, LEVEL) for n in numbers]

# COMMAND ----------

# MAGIC %md
# MAGIC ## One job, as the agents see it

# COMMAND ----------

example = restock_jobs.make_job(1, LEVEL)
print(example["stage_1"], "\n")
print(example["stage_2"]["dependent"], "\n")
print(example["stage_2"]["separable"].split("Finish")[0], "\n")
for name in ("offers A", "suppliers A", "warehouses A"):
    print(example["records"][name], "\n")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Run
# MAGIC
# MAGIC All the arms of one job, in random order, then the next job.

# COMMAND ----------

runner = team_experiment.Runner(
    spark, f"{lab}.team_runs", EXPERIMENT, Model(config.MODEL), restock_jobs.INSTRUCTIONS, team_arms.ARMS,
    team_arms.note_request, team_arms.second_start, max_steps=design.MAX_STEPS, max_tokens=design.MAX_TOKENS,
    token_budget=design.TOKEN_BUDGET, budget_prefix="ch14-")
new = runner.run(jobs, max_legs=MAX_LEGS)
print(new, "new legs,", f"{runner.spent:,} tokens spent so far")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Quality and cost, side by side
# MAGIC
# MAGIC Only jobs that are finished in every arm. `right` is the percentage of the five points of stage 2. `tokens` is the
# MAGIC cost of the whole job, first stage and handoff included. `contradicts` counts jobs in which the second agent
# MAGIC worked with another supplier than the first had chosen. `note_words` is the mean length of the handoffs: nothing
# MAGIC enforces the limit of 100 words, so compare the two arms before you compare their results.

# COMMAND ----------

branches = analysis.complete(runner.finished(jobs))
table, points = analysis.per_arm(branches, jobs), analysis.points(branches, jobs)
first_right, started = analysis.first_stage_right(branches, jobs)
print(f"stage 1 chose the right supplier in {first_right} of {started} jobs")
if table:
    display(pd.DataFrame(table))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The comparisons
# MAGIC
# MAGIC B minus A, as a share. The line `primary` is a test. The lines `closeness` ask whether the whole interval lies
# MAGIC within 0.20 of zero: a large p-value alone never shows that two arms are equal. The rest describes.

# COMMAND ----------

pairs = analysis.tests(points)
if pairs:
    display(pd.DataFrame(pairs))

# COMMAND ----------

# MAGIC %md
# MAGIC ## At the same budget
# MAGIC
# MAGIC The same runs, but a run that used more tokens than the budget counts as wrong. The budgets are the mean costs of the
# MAGIC arms. The agents did not know them, so this is a reading of the saved runs and not a test.

# COMMAND ----------

budgets = sorted({line["tokens"] for line in table})
equal = analysis.same_budget(points, budgets)
if equal:
    display(pd.DataFrame(equal))

# COMMAND ----------

# MAGIC %md
# MAGIC ## What was handed over, and what went wrong
# MAGIC
# MAGIC Read the handoffs of one job, then the wrong answers, before you believe a number.

# COMMAND ----------

if branches:
    job_id = branches[0]["task_id"]
    for b in branches:
        if b["task_id"] == job_id and b["note"]:
            print(f"--- {b['arm']}\n{b['note']['answer']}\n")
wrong = [{k: p[k] for k in ("arm", "task_id", "point", "answer", "truth")} for p in points if not p["is_correct"]]
if wrong:
    display(pd.DataFrame(wrong))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The rule of the pilot

# COMMAND ----------

advice, per_job = None, analysis.tokens_per_job(branches)
if STAGE == "pilot" and per_job:
    affordable = min(len(design.FULL_JOBS), max(0, design.TOKEN_BUDGET - runner.spent) // per_job)
    advice = analysis.advice(table, first_right, len(jobs), LEVEL, affordable)
    print(f"{per_job:,} tokens per job, all arms together. {advice}")

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"new_legs": new, "spent": runner.spent, "jobs": started, "arms": table,
                                  "pairs": pairs, "equal_budget": equal, "advice": advice}, default=str))
