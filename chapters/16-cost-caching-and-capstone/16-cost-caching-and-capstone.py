# Databricks notebook source
# MAGIC %md
# MAGIC # Chapter 16: the capstone
# MAGIC
# MAGIC The agent of Chapter 2 against the same agent with the choices of this book, on 64 questions that no earlier chapter
# MAGIC has used. `choices.json` says what the improved agent gets and which experiment each choice rests on. While a deciding
# MAGIC entry is open, this notebook refuses to ask the final questions. `HYPOTHESIS.md` was written before the first run.
# MAGIC
# MAGIC | `stage` | What it does | Tokens |
# MAGIC |---|---|---|
# MAGIC | `offline` | the choices, the arms, the truths | 0 |
# MAGIC | `rehearsal` | 4 other questions, both agents: does everything work? | about 40,000 |
# MAGIC | `final` | 64 questions, both agents | about 585,000 |
# MAGIC | `ablations` | the improved agent without the facts, and without the rules | about 320,000 |
# MAGIC | `one_day` | 32 of the questions, both agents, for a run in one day | about 295,000 |
# MAGIC
# MAGIC `final` and `ablations` together stop at 1,200,000 tokens. Every answer is saved. If the daily limit stops a run, run the
# MAGIC notebook again the next day: it continues. Choose `final` or `one_day` before you start: the notebook refuses the other.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / "chapters" / "16-cost-caching-and-capstone"),
                *(str(ROOT / folder) for folder in ("shared", "datagen", "questions"))]

import bill
import capstone_arms
import ch16_analysis as analysis
import final_set
import pandas as pd
from ctxlab import config, final_run, search
from ctxlab.models import Model
from ctxlab.sql import run_read_only

dbutils.widgets.dropdown("stage", "offline", ["offline", "rehearsal", "final", "ablations", "one_day"])
STAGE = dbutils.widgets.get("stage")
WRITTEN = "0564fcab11e8"                        # of the final questions, as in HYPOTHESIS.md
TOKEN_BUDGET, RESERVE = {"rehearsal": 120_000, "one_day": 450_000}.get(STAGE, 1_200_000), 60_000
TWO, ABLATIONS = ("baseline", "improved"), ("without_facts", "without_rules")

spark.conf.set("spark.sql.session.timeZone", "UTC")
places = config.Places(spark)
lab, knowledge = places.name("lab"), places.name("knowledge")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The choices
# MAGIC
# MAGIC The notebook stops here if you ask for final questions while a deciding entry is open, or if a question has changed.

# COMMAND ----------

choices = capstone_arms.load()
for entry in choices.values():
    print(f"{entry['status']:8} {entry['name']:15} {entry['value']:15} {entry['rests_on']}")
undecided = capstone_arms.still_open(choices)
if STAGE in ("final", "ablations", "one_day"):
    if undecided:
        dbutils.notebook.exit(json.dumps(
            {"refused": "deciding entries are open", "open": undecided}))
    if final_set.fingerprint(final_set.final_questions()) != WRITTEN:
        dbutils.notebook.exit(json.dumps(
            {"refused": "the final questions are not those of HYPOTHESIS.md"}))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The questions
# MAGIC
# MAGIC The truths come from the clean tables, now. Nobody looks at the final questions, so only their number is printed.

# COMMAND ----------

chosen = {"rehearsal": final_set.rehearsal, "one_day": final_set.one_day}.get(STAGE, final_set.final_questions)()
questions = final_set.add_truths(chosen, lambda sql: run_read_only(spark, sql, places.name("shop")))
print(len(questions), "questions from", len({q["template_id"] for q in questions}), "templates")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The agents

# COMMAND ----------

offline = STAGE == "offline"
by_meaning = (search.word_search(spark, knowledge, k=60) if offline else
              search.python_search(spark, Model(config.EMBEDDING_SERVICE), knowledge, k=60))
arms = capstone_arms.arms(spark, places, by_meaning, choices)
for arm, make in arms.items():
    agent = make(None)
    print(f"{arm:15} {len(agent.instructions):6,} characters of instructions, {len(agent.tools)} tools")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Refused before any call
# MAGIC
# MAGIC Three ways to choose after seeing results: change an entry or a prompt in the middle of a run, add the long run to a short
# MAGIC one that disappointed, or look at the ablations before the test.

# COMMAND ----------

TABLE, out = f"{lab}.ch16_answers", {"stage": STAGE, "open": undecided}
NAME = {"rehearsal": "ch16-rehearsal", "one_day": "ch16-one-day"}.get(STAGE, "ch16-final")
if STAGE in ("final", "ablations", "one_day"):
    model, everything = Model(config.MODEL), final_set.final_questions()
    of = lambda name: (spark, TABLE, name, model, everything, arms, capstone_arms.KINDS)
    other = "ch16-final" if STAGE == "one_day" else "ch16-one-day"
    problem = None
    if final_run.other_versions(*of(NAME)):
        problem = "answers to other prompts or choices are saved: see Rules in HYPOTHESIS.md"
    elif final_run.other_versions(*of(other)) or final_run.read(*of(other))[0]:
        problem = f"{other} has begun: one of the two runs decides, not both"
    elif STAGE == "ablations":
        done, needed = final_run.read(*of(NAME)[:5], {arm: arms[arm] for arm in TWO}, capstone_arms.KINDS)
        problem = None if len(done) == needed else f"the main comparison has {len(done)} of {needed} answers"
    if problem:
        dbutils.notebook.exit(json.dumps({"refused": problem}))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The run

# COMMAND ----------

if not offline:
    model = Model(config.MODEL)
    now = {arm: arms[arm] for arm in (ABLATIONS if STAGE == "ablations" else TWO) if arm in arms}
    score = lambda q, answer: (final_set.is_right(q, answer), final_set.gave_up(answer))
    out["new"] = final_run.run(spark, TABLE, NAME, questions, model, now, capstone_arms.KINDS, score, TOKEN_BUDGET, RESERVE)
    shown = arms if STAGE == "ablations" else now
    rows, planned = final_run.read(spark, TABLE, NAME, model, questions, shown, capstone_arms.KINDS)
    out.update(answers=len(rows), planned=planned)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Right answers, tokens, and cents per right answer
# MAGIC
# MAGIC The price list is in `bill.py`, with its date. Until every planned answer is there you see tokens only, and no score:
# MAGIC a half-finished score invites you to change something.

# COMMAND ----------

complete = not offline and len(rows) == planned
if not offline and not complete:
    out["tokens"] = sum(r["prompt_tokens"] + r["completion_tokens"] for r in rows)
    print(f"{len(rows)} of {planned} answers, {out['tokens']:,} tokens. Run the stage again to continue.")
if complete:
    price = bill.PRICES[config.MODEL]
    tables = analysis.per_arm(rows, price)
    for kind in ("data", "policy", "both", "none"):
        tables += analysis.per_arm(rows, price, kind)
    display(pd.DataFrame(tables))
    out["arms"] = tables
    if STAGE in ("final", "one_day"):
        old = {q["question_id"] for q in questions if q["outdated"]}
        out["test"] = analysis.compare(rows, *TWO)
        out["without the outdated policy"] = analysis.describe([r for r in rows if r["question_id"] not in old], *TWO)
        out["cost ratio"] = analysis.cost_ratio(rows, *TWO, price)
    if STAGE == "ablations":
        out["ablations"] = {arm: analysis.describe(rows, arm, "improved") for arm in ABLATIONS if arm in arms}
    print(json.dumps({k: v for k, v in out.items() if k != "arms"}, indent=1))

# COMMAND ----------

dbutils.notebook.exit(json.dumps(out))
