# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment of Chapter 5, part 1: let GEPA write a prompt
# MAGIC
# MAGIC The optimizer starts from the hand-written prompt and sees labelled development tickets. It never sees a
# MAGIC ticket of the full run. The other notebook compares its prompt with ours.
# MAGIC
# MAGIC - Run it on environment version 5, on a day with an untouched quota: 180 to 206 calls to label tickets, and
# MAGIC   at most 27 that rewrite the prompt. It counts the tokens of both and stops before 390,000.
# MAGIC - It cannot continue a stopped run. If the daily limit comes first, the result is thrown away.
# MAGIC - The prompt goes to the MLflow Prompt Registry and to the table `lab.ch05_prompts`.

# COMMAND ----------

# MAGIC %pip install --quiet mlflow==3.19.0 gepa==0.1.4 litellm==1.91.5
# MAGIC %restart_python

# COMMAND ----------

import json
import os
import pathlib
import sys
from datetime import datetime, timezone

os.environ["MLFLOW_GENAI_EVAL_MAX_WORKERS"] = "1"          # one call at a time: Free Edition refuses bursts

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
CHAPTER = ROOT / "chapters" / "05-instructions-and-examples"
sys.path[:0] = [str(CHAPTER)] + [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

import ch05_design
import mlflow
import triage_optimizer
import triage_prompts
import triage_tickets
from ctxlab import config
from ctxlab.models import Model
from gepa.proposer.reflective_mutation.reflection_lm import StatelessReflectionLM
from mlflow.entities import Feedback
from mlflow.genai.optimize import GepaPromptOptimizer
from mlflow.genai.scorers import scorer

dbutils.widgets.dropdown("order", "standard", list(triage_tickets.ORDERS))
dbutils.widgets.text("max_metric_calls", "180")
ORDER_NAME, MAX_CALLS = dbutils.widgets.get("order"), int(dbutils.widgets.get("max_metric_calls"))
ORDER = triage_tickets.ORDERS[ORDER_NAME]

lab = config.Places(spark).name("lab")
PROMPT = f"{lab}.ch05_triage_{ORDER_NAME}"
# MLflow asks for this name. The calls go through `meter.rewrite`, to the same model, so that they are counted.
REFLECTION_MODEL = "databricks:/databricks-" + config.MODEL.split(".")[-1]
mlflow.set_registry_uri("databricks-uc")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Two versions by hand
# MAGIC
# MAGIC Version 1 is the first draft. Version 2 adds one sentence. The commit message says which failure it answers.

# COMMAND ----------

prompts = triage_prompts.system_prompts(ORDER)
first = mlflow.genai.register_prompt(name=PROMPT, template=prompts["hand"],
                                     commit_message="First draft: six labels, one line each")
second = mlflow.genai.register_prompt(name=PROMPT, template=prompts["one_rule"],
                                      commit_message="Fix: tickets with two topics went to either desk")
mlflow.genai.set_prompt_alias(name=PROMPT, alias="candidate", version=second.version)
print("versions", first.version, "and", second.version, "| candidate:",
      mlflow.genai.load_prompt(f"prompts:/{PROMPT}@candidate").version)

# COMMAND ----------

# MAGIC %md
# MAGIC ## What the optimizer gets
# MAGIC
# MAGIC `train` holds the tickets whose mistakes it reads, `check` those that decide which rewrite is best. Without
# MAGIC `valset` GEPA uses the training tickets for both.

# COMMAND ----------

train, check = (triage_optimizer.records(part, ORDER) for part in ("train", "check"))
meter = triage_optimizer.Meter(Model(config.MODEL), ch05_design.OPTIMIZER_BUDGET, ch05_design.OPTIMIZER_LIMIT)


def predict_fn(ticket):
    """Label one ticket with the version that the optimizer puts in place of version 1."""
    return meter.label(mlflow.genai.load_prompt(first.uri).format(), ticket)


@scorer
def right_label(outputs, expectations):
    """1 or 0, and a sentence that says what was wrong."""
    value, reason = triage_optimizer.verdict(outputs, expectations["expected_response"])
    return Feedback(value=value, rationale=reason)


# COMMAND ----------

# MAGIC %md
# MAGIC ## Run

# COMMAND ----------

optimizer = GepaPromptOptimizer(reflection_model=REFLECTION_MODEL, max_metric_calls=MAX_CALLS,
                                gepa_kwargs={"valset": check, "stop_callbacks": [meter.stop],
                                             "reflection_strategy": StatelessReflectionLM(meter.rewrite)})
result = mlflow.genai.optimize_prompts(predict_fn=predict_fn, train_data=train, prompt_uris=[first.uri],
                                       optimizer=optimizer, scorers=[right_label])
if meter.problem:
    dbutils.notebook.exit(json.dumps({"saved": False, "problem": meter.problem, "tokens": meter.tokens}))

best = result.optimized_prompts[0]
print(f"{meter.calls} tickets labelled, {meter.rewrites} rewrites, {meter.tokens:,} tokens in all")
print("score on `check`:", result.initial_eval_score, "->", result.final_eval_score)
print(best.template)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Save
# MAGIC
# MAGIC The score above is no result. The optimizer chose this prompt because it did well on these tickets.

# COMMAND ----------

TABLE, COLUMNS = f"{lab}.ch05_prompts", ("order_name STRING, template STRING, version STRING, score_before DOUBLE, "
                                         "score_after DOUBLE, calls INT, tokens INT, saved_at TIMESTAMP")
spark.sql(f"CREATE TABLE IF NOT EXISTS {TABLE} ({COLUMNS})")
row = (ORDER_NAME, best.template, str(best.version), result.initial_eval_score, result.final_eval_score,
       meter.calls, meter.tokens, datetime.now(timezone.utc).replace(tzinfo=None))
spark.createDataFrame([row], COLUMNS).write.mode("append").saveAsTable(TABLE)

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"saved": True, "version": best.version, "before": result.initial_eval_score,
                                  "after": result.final_eval_score, "calls": meter.calls, "rewrites": meter.rewrites,
                                  "tokens": meter.tokens}))
