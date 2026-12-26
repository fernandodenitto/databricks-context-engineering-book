# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment of Chapter 4: does a longer context make the answer worse?
# MAGIC
# MAGIC A model answers questions about the terms of partner shops. Every notice it needs is in the context.
# MAGIC We add text around those notices, unrelated or very similar, and we move the notices.
# MAGIC
# MAGIC The hypotheses are in `HYPOTHESIS.md`, written before the first run. The notebook needs no data from
# MAGIC `setup/00-setup`, only the schema `lab` that it creates.
# MAGIC
# MAGIC - Every answer is saved. If the run stops, run the notebook again: it continues.
# MAGIC - The defaults run the pilot: 2 sheets, 5 arms, 10 calls, about 200,000 tokens. It ends with advice.
# MAGIC - `stage` = `full`: as many sheets as the token budget pays for, about 12, computed from the pilot. About
# MAGIC   60 calls and 1.2 million tokens. Expect several days on Free Edition.
# MAGIC - `stage` = `ceiling`: only if the harder pilot leaves no room. Four sheets more, two arms.
# MAGIC - `max_tokens` belongs to an answer: change it and the calls are made again. Rows never mix.
# MAGIC - To look at the analysis without calling a model, set `max_calls` to 0.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
CHAPTER = ROOT / "chapters" / "04-budget-order-and-degradation"
sys.path[:0] = [str(CHAPTER)] + [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

import ch04_design as design
import pandas as pd
import partner_terms
from ctxlab import config, text_experiment
from ctxlab.models import Model

dbutils.widgets.dropdown("stage", "pilot", ["pilot", "ceiling", "full"])
dbutils.widgets.dropdown("level", "standard", list(partner_terms.LEVELS))
dbutils.widgets.text("max_calls", "70")
dbutils.widgets.dropdown("finish", "no", ["no", "yes"])
dbutils.widgets.text("max_tokens", str(design.MAX_TOKENS))
STAGE, LEVEL = dbutils.widgets.get("stage"), dbutils.widgets.get("level")
MAX_CALLS, MAX_TOKENS = int(dbutils.widgets.get("max_calls")), int(dbutils.widgets.get("max_tokens"))
PILOT = f"ch04-pilot-{LEVEL}"                          # the ceiling stage continues the pilot
EXPERIMENT = f"ch04-full-{LEVEL}" if STAGE == "full" else PILOT

lab = config.Places(spark).name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")
TABLE = f"{lab}.text_answers"
guard = text_experiment.TimeoutGuard()                # one retry after a timeout, and its tokens are counted
models = {config.MODEL: Model(config.MODEL, post=guard)}
text_experiment.create_table(spark, TABLE)

# COMMAND ----------

# MAGIC %md
# MAGIC ## How many sheets?
# MAGIC
# MAGIC The pilot has 2, the check for a ceiling 6. The full run gets what the budget pays for after everything
# MAGIC that came before it, with answers as long as the pilot measured.

# COMMAND ----------

ARMS = design.ENDS if STAGE == "ceiling" or (STAGE == "pilot" and LEVEL != "standard") else design.ARMS
numbers = design.CEILING_SHEETS if STAGE == "ceiling" else design.PILOT_SHEETS
if STAGE == "full":
    before = (text_experiment.tokens_spent(spark, TABLE, "ch04-")
              - text_experiment.tokens_spent(spark, TABLE, "ch04-full-"))
    pilot = text_experiment.read(spark, TABLE, PILOT, MAX_TOKENS, design.OPTIONS)      # with the same settings
    full = design.plan_full(pilot, before, LEVEL, MAX_TOKENS)
    if full is None or full["sheets"] < design.FEWEST_SHEETS:
        reason = "Run the pilot at this level and with this limit first." if full is None else \
            f"The budget pays for {full['sheets']} sheets. Below {design.FEWEST_SHEETS} there is no full run."
        dbutils.notebook.exit(json.dumps({"advice": reason}))
    numbers = design.FULL_SHEETS[:full["sheets"]]
    print(f"{full['answer_tokens']:,} tokens per answer, {full['remaining']:,} left: {full['sheets']} sheets")
    display(pd.DataFrame(design.reach(full["sheets"])))        # the power at 5% / 2.5%

# COMMAND ----------

# MAGIC %md
# MAGIC ## The sheets
# MAGIC
# MAGIC One sheet is one call: twelve questions over one set of notes. The truth is computed when the notices
# MAGIC are made, so no model and no person judges an answer.

# COMMAND ----------

tasks = partner_terms.make_tasks(numbers, LEVEL)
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
# MAGIC A sheet starts only if all its arms fit in the token budget of the whole experiment, pilot included. Each
# MAGIC answer is saved at once: at the daily limit the compute stops too, and an answer in memory would be lost.

# COMMAND ----------

new = text_experiment.run(spark, TABLE, EXPERIMENT, tasks, models, ARMS, max_calls=MAX_CALLS, max_tokens=MAX_TOKENS,
                          token_budget=design.TOKEN_BUDGET, budget_prefix="ch04-", chars_per_token=3.8,
                          options=design.OPTIONS, whole_tasks=True, guard=guard, save_every=1)
print(new, "new calls,", f"{text_experiment.tokens_spent(spark, TABLE, 'ch04-'):,} tokens spent so far")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per arm
# MAGIC
# MAGIC Only sheets with an answer in every arm count. `missing` counts questions without an answer line, `cut` those
# MAGIC lost because the reply reached its limit. Both count as wrong. Many of them mean a problem of format or
# MAGIC length, not of understanding.
# MAGIC
# MAGIC The full run shows no result before its last sheet, so nobody stops when the numbers look good. If the budget
# MAGIC ends first, set `finish` to `yes` and report the number of sheets.

# COMMAND ----------

every = text_experiment.read(spark, TABLE, EXPERIMENT, MAX_TOKENS, design.OPTIONS)
wanted = {t["task_id"] for t in tasks}
rows = text_experiment.complete_tasks([r for r in every if r["arm"] in ARMS and r["task_id"] in wanted], ARMS)
sheets = len({r["task_id"] for r in rows})
arms_table = text_experiment.per_arm(rows)
print(f"{sheets} complete sheets of {len(tasks)}")
ready = STAGE != "full" or sheets == len(tasks) or dbutils.widgets.get("finish") == "yes"
if rows and ready:
    display(pd.DataFrame(arms_table))
    display(pd.DataFrame(text_experiment.per_arm(rows, "kind", "arm")))
    display(pd.DataFrame(text_experiment.per_arm([r for r in rows if r["arm"] == "similar_long"], "arm", "position")))
    details = ("task_id", "arm", "completion_tokens", "reasoning_tokens", "cached_tokens", "finish_reason",
               "lost_tokens")
    calls = {(r["task_id"], r["arm"]): {k: r[k] for k in details} for r in rows}
    display(pd.DataFrame(list(calls.values())))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per pair of arms
# MAGIC
# MAGIC Two comparisons test hypotheses 1 and 2, and `p_holm` corrects for them. The place of the notices is an
# MAGIC estimate: read its interval. The others describe. Differences are B minus A, as a share: -0.15 is 15
# MAGIC points lost.

# COMMAND ----------

pairs = text_experiment.compare(rows + partner_terms.by_position(rows),
                                design.PRIMARY + [design.PLACE] + design.OTHERS) if ready else []
pairs = text_experiment.rounded(text_experiment.holm(pairs, design.PRIMARY))
if pairs:
    display(pd.DataFrame(pairs))
place = next((p for p in pairs if (p["A"], p["B"]) == design.PLACE), None)
if place and STAGE == "full":
    print("Edge against middle:", design.place_verdict(place))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The rule of the pilot
# MAGIC
# MAGIC The pilot tests nothing. It says whether the task leaves room for a difference, and what a call costs.

# COMMAND ----------

accuracy, advice = {line["arm"]: line["accuracy"] for line in arms_table}, None
if STAGE != "full" and sheets == len(tasks):
    advice = design.advice(accuracy, sheets, LEVEL, sum(line["cut"] for line in arms_table))
    print(advice)

# COMMAND ----------

# MAGIC %md
# MAGIC ## What a good score still hides
# MAGIC
# MAGIC The largest error rate that still fits the count. The second number supposes that the questions of a sheet
# MAGIC partly go wrong together.

# COMMAND ----------

bounds = {}
for arm in ARMS if rows and ready else []:
    right = [r["is_correct"] for r in rows if r["arm"] == arm]
    bounds[arm] = [round(b, 3) for b in design.error_bounds(right.count(False), len(right))]
    print(f"{arm:<20}{sum(right)} of {len(right)} right, up to {bounds[arm][0]:.0%} or {bounds[arm][1]:.0%} "
          "wrong is still possible")

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"new_calls": new, "answers": len(rows), "sheets": sheets,
                                  "arms": arms_table if ready else [], "pairs": pairs, "bounds": bounds,
                                  "advice": advice}, default=str))
