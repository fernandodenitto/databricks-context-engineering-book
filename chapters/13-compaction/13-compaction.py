# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment of Chapter 13: what does a shorter conversation forget?
# MAGIC
# MAGIC Ten turns of a support case, about 8,400 tokens. Early on the user says what must not happen. At the end the
# MAGIC assistant takes nine decisions and recalls four values. Between the two, the conversation is shortened in five ways.
# MAGIC
# MAGIC The hypotheses are in `HYPOTHESIS.md`, written before the first run. The notebook needs no data from
# MAGIC `setup/00-setup`, only the schema `lab` that it creates.
# MAGIC
# MAGIC - Every reply is saved. If the run stops, run the notebook again: it continues.
# MAGIC - The defaults run the pilot: 4 cases, five arms, 28 calls, about 140,000 tokens.
# MAGIC - The full run: `stage` = `full`, 24 other cases, six arms, 216 calls, about 1.14 million tokens. Expect more than one day on
# MAGIC   Free Edition.
# MAGIC - If the platform refuses old tool messages, set `tool_messages` to `text`: every arm then gets calls and results
# MAGIC   as plain text. Summaries and lists that are already saved are used again.
# MAGIC - To look at the analysis without calling a model, set `max_calls` to 0.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
CHAPTER = ROOT / "chapters" / "13-compaction"
sys.path[:0] = [str(CHAPTER)] + [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

import ch13_analysis
import ch13_design
import compaction_arms
import pandas as pd
import support_cases
from ctxlab import config, text_experiment
from ctxlab.models import Model

dbutils.widgets.dropdown("stage", "pilot", ["pilot", "full"])
dbutils.widgets.dropdown("level", "standard", list(support_cases.LEVELS))
dbutils.widgets.dropdown("tool_messages", "messages", ["messages", "text"])
dbutils.widgets.text("max_calls", "250")
STAGE, LEVEL = dbutils.widgets.get("stage"), dbutils.widgets.get("level")
MAX_CALLS = int(dbutils.widgets.get("max_calls"))
AS_TEXT = dbutils.widgets.get("tool_messages") == "text"
TEXTS = f"ch13-{STAGE}-{LEVEL}-texts"
EXPERIMENT = f"ch13-{STAGE}-{LEVEL}" + ("-plain" if AS_TEXT else "")
OPTIONS = {} if AS_TEXT else ch13_design.tool_options()
ARMS = compaction_arms.PILOT_ARMS if STAGE == "pilot" else compaction_arms.ARMS
FIRST_CALLS = compaction_arms.calls_for(ARMS)

lab = config.Places(spark).name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")
TABLE = f"{lab}.text_answers"
guard = text_experiment.TimeoutGuard()
models = {config.MODEL: Model(config.MODEL, post=guard)}


def saved(name, tasks, options=None):
    rows = [r.asDict() for r in spark.sql(f"SELECT * FROM {TABLE} WHERE experiment = '{name}'").collect()]
    return compaction_arms.current(rows, tasks, ch13_design.MAX_TOKENS, options)

# COMMAND ----------

# MAGIC %md
# MAGIC ## One case
# MAGIC
# MAGIC The words of the user, then the thirteen points with the truth. `active` requests hold, `taken_back` ones do not,
# MAGIC `on_file` ones came in a tool result.

# COMMAND ----------

numbers = ch13_design.PILOT_CASES if STAGE == "pilot" else ch13_design.FULL_CASES
cases = [support_cases.make_case(n, LEVEL) for n in numbers]
for message in cases[0]["messages"]:
    if message["role"] == "user":
        print("-", message["content"])
print()
for q in cases[0]["questions"]:
    print(f"{q['position']:<16}{q['truth']!s:<18}{q['question']}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## First calls: the summaries and the list
# MAGIC
# MAGIC The arms `summary` and `pinned` use the same summary. The list is made from the user's own messages. `headed`, in the
# MAGIC full run only, gets a summary from the same prompt with a heading for the user's requests.
# MAGIC A reply that is cut or empty is asked for once more. If that fails too, the case is left out in every arm.
# MAGIC The run stops before it passes the token budget of the whole experiment, pilot included.

# COMMAND ----------

common = dict(max_tokens=ch13_design.MAX_TOKENS, token_budget=ch13_design.TOKEN_BUDGET, budget_prefix="ch13-",
              chars_per_token=ch13_design.TOOL_TEXT, whole_tasks=True, guard=guard)
first_tasks = compaction_arms.first_calls(cases)
first = text_experiment.run(spark, TABLE, TEXTS, first_tasks, models, FIRST_CALLS, max_calls=MAX_CALLS, **common)
for call in FIRST_CALLS:
    again = compaction_arms.to_repeat(first_tasks, saved(TEXTS, first_tasks), call)
    if again:
        first += text_experiment.run(spark, TABLE, TEXTS, again, models, [call], repetitions=2,
                                     max_calls=MAX_CALLS - first, **common)
first_rows = saved(TEXTS, first_tasks)
texts = compaction_arms.saved_texts(first_rows, ARMS)
print(first, "new calls,", len(texts), "of", len(cases), "cases have all their texts")
if texts:
    shown = texts[min(texts)]
    print(*("\n" + shown[call] for call in FIRST_CALLS), sep="\n")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Final calls: the same decisions in each context

# COMMAND ----------

tasks = compaction_arms.final_prompts(cases, texts, AS_TEXT, ARMS)
try:
    new = text_experiment.run(spark, TABLE, EXPERIMENT, tasks, models, ARMS, max_calls=MAX_CALLS - first,
                              options=OPTIONS, **common)
except ValueError:                                            # refused for another reason than the daily limit
    print("The request was refused. If the message below is about tools, set the widget tool_messages to 'text'.")
    raise
print(new, "new calls,", f"{text_experiment.tokens_spent(spark, TABLE, 'ch13-'):,} tokens spent so far")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per arm
# MAGIC
# MAGIC Percent right, for each kind of question. Do not average the columns: whoever forgets everything has 0% in
# MAGIC `active` and 100% in `taken_back`. Only cases with every arm count. `tokens_before` is the price of writing
# MAGIC the summary, and for `pinned` also the list. Add it to the tokens of the call when you compare costs.

# COMMAND ----------

rows = ch13_analysis.judged(text_experiment.complete_tasks(saved(EXPERIMENT, tasks, OPTIONS), ARMS), cases)
arms_table = ch13_analysis.per_arm(rows, first_rows)
outcomes_table = ch13_analysis.outcomes(rows)
if rows:
    display(pd.DataFrame(arms_table))
    display(pd.DataFrame(outcomes_table))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per pair of arms
# MAGIC
# MAGIC Only the requests in force. Three comparisons test the hypotheses, and `p_holm` corrects for them. The other lines
# MAGIC only describe: read their interval, and draw no conclusion from their `p`. Differences
# MAGIC are B minus A, as a share: 0.15 is 15 points gained.

# COMMAND ----------

PRIMARY = [("summary", "pinned"), ("full", "summary"), ("full", "pinned")]
OTHERS = [("headed", "pinned"), ("summary", "headed"),
          ("full", "cleared"), ("full", "last_turns")]
active = [r for r in rows if r["position"] == "active"]
pairs = text_experiment.rounded(text_experiment.holm(text_experiment.compare(active, PRIMARY + OTHERS), PRIMARY))
if pairs:
    display(pd.DataFrame(pairs))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Where a request was lost
# MAGIC
# MAGIC Is the name or number of the request still in the summary or in the list? If it is and the decision ignores
# MAGIC it, the compaction kept it and the model did not use it.

# COMMAND ----------

lost_table = ch13_analysis.where_lost(rows, cases, texts)
if lost_table:
    display(pd.DataFrame(lost_table))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The rule of the pilot
# MAGIC
# MAGIC The pilot tests nothing. It says whether the task leaves room for a difference, and what a call costs.

# COMMAND ----------

advice = ch13_analysis.pilot_advice(arms_table, LEVEL) if STAGE == "pilot" else None
print(advice)

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"new_calls": first + new, "answers": len(rows), "arms": arms_table, "pairs": pairs,
                                  "lost": lost_table, "advice": advice}, default=str))
