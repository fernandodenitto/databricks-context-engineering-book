# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment 2: where should the business facts live?
# MAGIC
# MAGIC A model writes SQL over tables with short names and codes. We give it the same business facts in
# MAGIC three places, and compare with no facts and with useless text of the same length.
# MAGIC
# MAGIC Run `setup/00-setup` first. The hypotheses are in `HYPOTHESIS.md`, written before the first run.
# MAGIC
# MAGIC - Every answer is saved. If the run stops, run the notebook again: it continues.
# MAGIC - The defaults make 900 model calls (30 questions, 5 arms, 2 models, 3 repetitions).
# MAGIC - To look at the analysis without calling a model, set `max_calls` to 0.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

import bank
import business_facts
import pandas as pd
import raw_tables
import texts
from ctxlab import config, experiment, notebook, report
from ctxlab.models import Model

dbutils.widgets.text("experiment", "ch06-pilot")
dbutils.widgets.dropdown("split", "dev", ["dev", "heldout"])
dbutils.widgets.text("questions", "30")
dbutils.widgets.text("repetitions", "3")
dbutils.widgets.text("max_calls", "900")
EXPERIMENT, SPLIT = dbutils.widgets.get("experiment"), dbutils.widgets.get("split")
N, REPETITIONS, MAX_CALLS = (int(dbutils.widgets.get(w)) for w in ("questions", "repetitions", "max_calls"))

spark.conf.set("spark.sql.session.timeZone", "UTC")
places = config.Places(spark)
bare, documented, lab = places.name("bare"), places.name("documented"), places.name("lab")
models = {name: Model(name) for name in (config.MODEL, config.SECOND_MODEL)}

# COMMAND ----------

# MAGIC %md
# MAGIC ## The questions and their truth

# COMMAND ----------

questions = bank.pick([q for q in bank.build_bank() if q["split"] == SPLIT], N)
questions = experiment.add_truths(spark, questions, places.name("shop"))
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
# MAGIC The placebo is real text about gear, cut to the length of the facts.

# COMMAND ----------

words = " ".join(d["content"].replace("#", "") for d in texts.document_rows() if d["doc_type"] == "guide").split()


def cut_to_length(model, target):
    """The first words of the guides that make about `target` tokens."""
    sample = model.count_tokens(" ".join(words[:400]))
    return "Facts about our gear:\n" + " ".join(words[:round(400 * target / sample)])


facts_tokens = models[config.MODEL].count_tokens(facts)
placebo = cut_to_length(models[config.MODEL], facts_tokens)
print("facts", facts_tokens, "tokens, placebo", models[config.MODEL].count_tokens(placebo), "tokens")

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
print(ARMS["comments"][1]("...")[0]["content"][:1500])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Run

# COMMAND ----------

new = experiment.run_experiment(spark, f"{lab}.answers", EXPERIMENT, questions, models, ARMS,
                                REPETITIONS, max_calls=MAX_CALLS)
print(new, "new answers")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per arm
# MAGIC
# MAGIC `accuracy` counts every answer. `always_right` counts a question only if every repetition is right.

# COMMAND ----------

answers = report.prepare(spark.sql(f"SELECT * FROM {lab}.answers WHERE experiment = '{EXPERIMENT}'").collect())
arms_table = report.per_arm(answers)
if arms_table:
    display(pd.DataFrame(arms_table))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per pair of arms
# MAGIC
# MAGIC `changed` is the share of questions with a different result in the two arms. From it come the last
# MAGIC two columns: the paired questions a full run needs to see a difference of 10 or 15 points, with 80%
# MAGIC power. Multiply them by `design_effect` if it is above 1.

# COMMAND ----------

CONTRASTS = [("schema_only", "comments"), ("schema_only", "metric_views"), ("schema_only", "pasted_facts"),
             ("schema_only", "placebo"), ("pasted_facts", "comments"), ("pasted_facts", "metric_views"),
             ("comments", "metric_views")]
pairs_table = report.per_pair(answers, CONTRASTS)
if pairs_table:
    display(pd.DataFrame(pairs_table))

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"new": new, "answers": len(answers), "arms": arms_table,
                                  "pairs": pairs_table}))
