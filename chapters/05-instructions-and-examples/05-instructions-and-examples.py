# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment of Chapter 5, part 2: a sentence, some examples, or an optimizer?
# MAGIC
# MAGIC A model sorts support tickets under six prompts. Some tickets have one topic, others have two, and a house
# MAGIC rule says which one counts. The hypotheses are in `HYPOTHESIS.md`, written before the first run.
# MAGIC
# MAGIC - Every answer is saved. If the run stops, run the notebook again: it continues.
# MAGIC - The defaults run the pilot: 42 tickets, 5 prompts, 210 calls, about 130,000 tokens.
# MAGIC - Then run `05-optimize-prompt`, which writes the sixth prompt.
# MAGIC - The full run: `stage` = `full`, 180 tickets, 1,080 calls, about 770,000 tokens. Expect several days on
# MAGIC   Free Edition.
# MAGIC - `stage` = `parts` is an extra: one prompt, and the same prompt with one part left out at a time.
# MAGIC   252 calls, about 145,000 tokens.
# MAGIC - To look at the analysis without calling a model, set `max_calls` to 0.

# COMMAND ----------

import json
import pathlib
import sys
from collections import Counter

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
CHAPTER = ROOT / "chapters" / "05-instructions-and-examples"
sys.path[:0] = [str(CHAPTER)] + [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

import ch05_design
import pandas as pd
import prompt_parts
import triage_prompts
import triage_report
import triage_tickets
from ctxlab import config, labels, text_experiment
from ctxlab.models import Model

dbutils.widgets.dropdown("stage", "pilot", ["pilot", "full", "parts"])
dbutils.widgets.dropdown("order", "standard", list(triage_tickets.ORDERS))
dbutils.widgets.text("max_calls", "1200")
dbutils.widgets.dropdown("log_runs", "yes", ["yes", "no"])
STAGE, ORDER_NAME = dbutils.widgets.get("stage"), dbutils.widgets.get("order")
MAX_CALLS, ORDER = int(dbutils.widgets.get("max_calls")), triage_tickets.ORDERS[ORDER_NAME]
EXPERIMENT = f"ch05-{STAGE}-{ORDER_NAME}"

lab = config.Places(spark).name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")
TABLE = f"{lab}.text_answers"

# COMMAND ----------

# MAGIC %md
# MAGIC ## The tickets
# MAGIC
# MAGIC The label is computed when a ticket is made. `borderline` tickets have two topics, `clear` ones have one.

# COMMAND ----------

tickets = triage_tickets.tickets("full" if STAGE == "full" else "pilot", ORDER)
print(Counter(t["kind"] for t in tickets))
print(Counter(t["label"] for t in tickets if t["kind"] == "borderline"))
for ticket in tickets[:4]:
    print(f"\n{ticket['label']}  ({ticket['topics']})\n{ticket['body']}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The prompts
# MAGIC
# MAGIC The full run needs the prompt of the optimizer. The pilot does not.

# COMMAND ----------

written = []
if STAGE == "full":
    spark.sql(f"CREATE TABLE IF NOT EXISTS {lab}.ch05_prompts (order_name STRING, template STRING, version STRING, "
              "score_before DOUBLE, score_after DOUBLE, calls INT, tokens INT, saved_at TIMESTAMP)")
    # The first prompt that the optimizer saved. Running it until one looks good would be choosing by luck.
    written = spark.sql(f"SELECT template FROM {lab}.ch05_prompts WHERE order_name = '{ORDER_NAME}' "
                        "ORDER BY saved_at LIMIT 1").collect()
    if not written:
        dbutils.notebook.exit(json.dumps({"advice": "Run 05-optimize-prompt first: the full run compares its prompt."}))

prompts = triage_prompts.system_prompts(ORDER, optimized=written[0][0] if written else None)
if STAGE == "parts":
    prompts = prompt_parts.leave_one_out(prompt_parts.by_hand(ORDER))
for arm, prompt in prompts.items():
    print(f"{arm:<15}{len(prompt):>6,} characters")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Run

# COMMAND ----------

tasks = [labels.as_task(t, {arm: triage_prompts.messages_for(p, t["body"]) for arm, p in prompts.items()})
         for t in tickets]
models = {config.MODEL: labels.LabelModel(Model(config.MODEL), triage_prompts.LABELS)}
new = text_experiment.run(spark, TABLE, EXPERIMENT, tasks, models, list(prompts), max_calls=MAX_CALLS, max_tokens=2000,
                          token_budget=ch05_design.TOKEN_BUDGET, budget_prefix="ch05-", save_every=20)
print(new, "new calls,", f"{text_experiment.tokens_spent(spark, TABLE, 'ch05-'):,} tokens spent so far")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Right labels per prompt
# MAGIC
# MAGIC `missing` counts replies without one clear label. They are wrong.

# COMMAND ----------

# Only answers to the prompts above. If a prompt was repaired after a pilot, the old answers are still in the table.
current = {(t["task_id"], arm, text_experiment.hash_of(m)) for t in tasks for arm, m in t["prompts"].items()}
rows = [r for r in text_experiment.read(spark, TABLE, EXPERIMENT, max_tokens=2000)
        if (r["task_id"], r["arm"], r["prompt_hash"]) in current]
arms_table = text_experiment.per_arm(rows, "kind", "arm")
if rows:
    display(pd.DataFrame(arms_table))
    display(pd.DataFrame(text_experiment.per_arm([r for r in rows if r["kind"] == "borderline"], "arm", "position")))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Pairs of prompts, on borderline tickets
# MAGIC
# MAGIC Four comparisons test hypotheses, and `p_holm` corrects for them. The others describe. Differences are B
# MAGIC minus A as a share. The test and the interval take a pair of topics as the unit, not a ticket.

# COMMAND ----------

borderline, clear = ([r for r in rows if r["kind"] == kind] for kind in ("borderline", "clear"))
pairs = text_experiment.compare(borderline, ch05_design.PRIMARY + ch05_design.OTHERS, cluster="position")
pairs = text_experiment.rounded(text_experiment.holm(pairs, ch05_design.PRIMARY))
if pairs:
    display(pd.DataFrame(pairs))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Did a change break something?
# MAGIC
# MAGIC The clear tickets are the alarm. `highest` is the largest share of lost tickets that still fits the count.

# COMMAND ----------

alarm = triage_report.broken(clear)
if alarm:
    display(pd.DataFrame(alarm))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Is the longer prompt worth its tokens?

# COMMAND ----------

price = triage_report.price(rows)
if price:
    display(pd.DataFrame(price))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Did examples teach more than what they show?

# COMMAND ----------

shown = triage_report.by_exposure(borderline, ORDER)
if shown:
    display(pd.DataFrame(shown))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The rule of the pilot
# MAGIC
# MAGIC The pilot tests nothing. It says whether there is room for a better prompt, and what a call costs.

# COMMAND ----------

advice = triage_report.advice(arms_table) if STAGE == "pilot" else None
print(advice)

# COMMAND ----------

# MAGIC %md
# MAGIC ## One MLflow run per prompt

# COMMAND ----------

if dbutils.widgets.get("log_runs") == "yes" and price:
    import mlflow
    for line in price:
        with mlflow.start_run(run_name=line["arm"]):
            mlflow.log_params({"model": config.MODEL, "arm": line["arm"]})
            mlflow.set_tags({"experiment": EXPERIMENT})
            mlflow.log_metrics({k: v for k, v in line.items() if k != "arm"})
            mlflow.log_text(prompts.get(line["arm"], ""), "system_prompt.txt")

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"new_calls": new, "answers": len(rows), "arms": arms_table, "pairs": pairs,
                                  "broken": alarm, "price": price, "exposure": shown, "advice": advice}, default=str))
