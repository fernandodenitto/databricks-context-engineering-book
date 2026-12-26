# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment of Chapter 6: where should the business facts live?
# MAGIC
# MAGIC A model writes SQL over tables with short names and codes. We give it the same business facts in
# MAGIC three places, and compare with no facts and with useless text of the same length.
# MAGIC
# MAGIC Run `setup/00-setup` first, again if you ran it before the comments and metric views changed. The
# MAGIC hypotheses are in `HYPOTHESIS.md`: written before the first run, with a dated list of later changes.
# MAGIC
# MAGIC - Every answer is saved. If the run stops, run the notebook again: it continues.
# MAGIC - The defaults make 728 model calls: 91 questions, 5 arms for the first model, 3 for the second,
# MAGIC   one repetition. `budget.py` estimates the tokens. `max_tokens` stops the run at the limit.
# MAGIC - To look at the analysis without calling a model, set `max_calls` to 0.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

from ctxlab import report

CONTRASTS = [("schema_only", "comments"), ("schema_only", "metric_views"), ("schema_only", "pasted_facts"),
             ("schema_only", "placebo"), ("pasted_facts", "comments"), ("pasted_facts", "metric_views"),
             ("comments", "metric_views")]

# COMMAND ----------

# MAGIC %md
# MAGIC ## The saved pilot
# MAGIC
# MAGIC This cell reads a file of the repository. It needs no table, no model and no workspace: the two cells
# MAGIC up to here also run in plain Python. It keeps the complete first repetition.
# MAGIC
# MAGIC The pilot used earlier questions, facts and metric views. Do not mix its numbers with a new run.

# COMMAND ----------

PILOT = ROOT / "chapters" / "06-data-as-context" / "results" / "pilot-answers.csv"
first = [r for r in report.read_csv(PILOT) if r["repetition"] == 1]
print(report.as_text(report.per_arm(first), ["model", "arm", "answers", "accuracy", "honest_refusals",
                                             "needless_refusals", "decoy_used", "sql_failed", "prompt_tokens"]))
print()
print(report.as_text(report.per_pair(first, CONTRASTS), ["model", "A", "B", "questions", "only_A", "only_B",
                                                         "changed", "design_effect", "need_10", "need_15"]))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The new run
# MAGIC
# MAGIC From here on the notebook needs the workspace. The new run has its own experiment name, so the
# MAGIC answers of the pilot stay as they are.

# COMMAND ----------

import bank
import business_facts
import raw_tables
import texts
from ctxlab import config, experiment, measuring, notebook
from ctxlab.models import Model

dbutils.widgets.text("experiment", "ch06-full")
dbutils.widgets.dropdown("split", "heldout", ["dev", "heldout"])
dbutils.widgets.text("questions", "91")
dbutils.widgets.text("repetitions", "1")
dbutils.widgets.text("max_calls", "728")
dbutils.widgets.text("max_tokens", "980000")
EXPERIMENT, SPLIT = dbutils.widgets.get("experiment"), dbutils.widgets.get("split")
N, REPETITIONS, MAX_CALLS, MAX_TOKENS = (
    int(dbutils.widgets.get(w)) for w in ("questions", "repetitions", "max_calls", "max_tokens"))

spark.conf.set("spark.sql.session.timeZone", "UTC")
places = config.Places(spark)
bare, documented, lab = places.name("bare"), places.name("documented"), places.name("lab")
models = {name: Model(name) for name in (config.MODEL, config.SECOND_MODEL)}

# COMMAND ----------

# MAGIC %md
# MAGIC ## The questions and their truth
# MAGIC
# MAGIC `usable` leaves out questions that a plausible wrong query answers correctly. `pick` takes one question
# MAGIC of every template, then a second one of each, and so on.

# COMMAND ----------

questions = bank.pick([q for q in bank.usable(bank.build_bank()) if q["split"] == SPLIT], N)
questions = experiment.add_truths(spark, questions, places.name("shop"))
print(len(questions), "questions from", len({q["template_id"] for q in questions}), "templates")
if SPLIT == "dev":                                          # nobody looks at the held-out questions
    for q in questions[:5]:
        print(q["difficulty"], "|", q["question"], "|", q["truth"])

# COMMAND ----------

# MAGIC %md
# MAGIC ## The five contexts
# MAGIC
# MAGIC Names, types and comments come from Unity Catalog, not from a file: this is what a tool could read.

# COMMAND ----------

RULES = """You write Databricks SQL for Lakeshore Outfitters, a shop for outdoor gear in Denver.
Write one SELECT statement that answers the question, using only the tables below.
- Return only the SQL, with no explanation.
- Write table names exactly as they are given.
- Return only the columns the question asks for.
- If the tables do not hold the data the question needs, return CANNOT_ANSWER instead of SQL."""

HOW_TO_QUERY = """Query a metric view like a table, but wrap every measure in MEASURE() and group by the \
dimensions you select: SELECT order_month, MEASURE(net_revenue) FROM sales_metrics GROUP BY order_month
You can filter on any dimension with WHERE. Do not put MEASURE() inside another aggregate."""

tables = {schema: [notebook.describe(spark, f"{schema}.{t}") for t in raw_tables.SCHEMAS]
          for schema in (bare, documented)}
views = [notebook.describe(spark, f"{documented}.{v}") for v in business_facts.METRIC_VIEWS]

plain = "\n\n".join(notebook.table_as_text(t) for t in tables[bare])
commented = "\n\n".join(notebook.table_as_text(t, comments=True) for t in tables[documented])
metric_views = "\n\n".join(notebook.metric_view_as_text(v) for v in views) + "\n\n" + HOW_TO_QUERY
facts = business_facts.glossary()

# COMMAND ----------

# MAGIC %md
# MAGIC The placebo is real text about gear, cut to the length of the facts. The number of words is fixed: the
# MAGIC prompt must be the same when you continue a run. The column `prompt_tokens` below shows how close it is.

# COMMAND ----------

words = " ".join(d["content"].replace("#", "") for d in texts.document_rows() if d["doc_type"] == "guide").split()
PLACEBO_WORDS = 465                       # as many tokens as the facts, see budget.py
placebo = "Facts about our gear:\n" + " ".join(words[:PLACEBO_WORDS])

# COMMAND ----------


def prompt(*parts):
    """A function that puts a question after a fixed context."""
    system = "\n\n".join([RULES, *parts])
    return lambda question: [{"role": "system", "content": system}, {"role": "user", "content": question}]


ARMS = {                                    # name: (schema the SQL runs in, prompt)
    "schema_only": (bare, prompt(plain)),
    "comments": (documented, prompt(commented)),
    "metric_views": (documented, prompt(plain, metric_views)),
    "pasted_facts": (bare, prompt(plain, facts)),
    "placebo": (bare, prompt(plain, placebo)),
}
DESIGN = {                                  # which model answers in which arms
    config.MODEL: ["schema_only", "comments", "metric_views", "pasted_facts", "placebo"],
    config.SECOND_MODEL: ["schema_only", "metric_views", "pasted_facts"],
}
print(ARMS["comments"][1]("...")[0]["content"][:1500])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Run
# MAGIC
# MAGIC First one model, then the other. Inside a model, a question meets every arm before the next one starts,
# MAGIC so a run that stops early still has complete pairs.

# COMMAND ----------

new = 0
for name, arms in DESIGN.items():
    new += experiment.run_experiment(
        spark, f"{lab}.answers", EXPERIMENT, questions, {name: models[name]}, {a: ARMS[a] for a in arms},
        REPETITIONS, max_calls=MAX_CALLS - new, max_tokens=MAX_TOKENS)
print(new, "new answers")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per arm
# MAGIC
# MAGIC `accuracy` counts every answer. `always_right` counts a question only if every repetition is right.

# COMMAND ----------

answers = report.prepare(spark.sql(f"SELECT * FROM {lab}.answers WHERE experiment = '{EXPERIMENT}'").collect())
arms_table = report.per_arm(answers)
print(report.as_text(arms_table))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per pair of arms
# MAGIC
# MAGIC `changed` is the share of questions with a different result in the two arms. From it come the last
# MAGIC two columns: the paired questions a full run needs to see a difference of 10 or 15 points, with 80%
# MAGIC power. Multiply them by `design_effect` if it is above 1.
# MAGIC
# MAGIC `p_holm` is the p-value after Holm's correction for the comparisons of the same model. A difference
# MAGIC counts only if `p_holm` is below 0.05 and the interval from `low` to `high`, which draws whole
# MAGIC templates, leaves out zero.

# COMMAND ----------

pairs_table = report.per_pair(answers, CONTRASTS)
for name in DESIGN:
    lines = [line for line in pairs_table if line["model"] == name]
    for line, p in zip(lines, measuring.holm([line["p"] for line in lines])):
        line["p_holm"] = round(p, 4)
print(report.as_text(pairs_table))

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"new": new, "answers": len(answers), "arms": arms_table,
                                  "pairs": pairs_table}))
