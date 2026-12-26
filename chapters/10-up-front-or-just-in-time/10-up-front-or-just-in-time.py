# Databricks notebook source
# MAGIC %md
# MAGIC # Chapter 10: up front or just in time?
# MAGIC
# MAGIC The same 16 questions about the same 120 rows. In one arm the rows are in the prompt. In the other the model
# MAGIC gets a tool that queries them. `HYPOTHESIS.md` was written before the first run and says what so small a run
# MAGIC cannot show.
# MAGIC
# MAGIC | `stage` | What it does | Tokens |
# MAGIC |---|---|---|
# MAGIC | `offline` | the table, the questions, the rules of the router, the cost model | 0 |
# MAGIC | `delivery` | the paired run, 16 questions, both arms | about 75,000, stops at 125,000 |
# MAGIC | `router` | 48 messages sorted by a model | about 16,000, stops at 25,000 |
# MAGIC
# MAGIC Every answer is saved. If the daily limit stops a run, run the notebook again: it continues.

# COMMAND ----------

import hashlib
import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / "chapters" / "10-up-front-or-just-in-time"),
                *(str(ROOT / folder) for folder in ("shared", "datagen"))]

import delivery_arms as arms_of
import pandas as pd
import router
from ctxlab import config, delivery, stats
from ctxlab.models import Model, ModelUnavailable

dbutils.widgets.dropdown("stage", "offline", ["offline", "delivery", "router"])
dbutils.widgets.text("max_questions", "16")
STAGE, MAX_QUESTIONS = dbutils.widgets.get("stage"), int(dbutils.widgets.get("max_questions"))
DELIVERY_BUDGET, ROUTER_BUDGET = 125_000, 25_000
lab = config.Places(spark).name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## One table, two ways to deliver it

# COMMAND ----------

rows = arms_of.table_rows()
spark.createDataFrame(rows, arms_of.COLUMNS).write.mode("overwrite").saveAsTable(f"{lab}.{arms_of.TABLE}")
questions = arms_of.questions(rows)
run_query = arms_of.make_query(spark, lab)
ARMS = {"pasted_table": lambda model: arms_of.pasted_table(model, rows),
        "query_tool": lambda model: arms_of.query_tool(model, run_query)}
print(len(rows), "rows,", len(questions), "questions")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The paired run

# COMMAND ----------

TABLE, NAME, out = f"{lab}.ch10_delivery", "ch10-delivery", {}
if STAGE == "delivery":
    model = Model(config.MODEL)
    new = delivery.run(spark, TABLE, NAME, questions, model, ARMS, arms_of.MAX_TOKENS, DELIVERY_BUDGET,
                       max_questions=MAX_QUESTIONS)
    pairs = delivery.read_pairs(spark, TABLE, NAME, model, questions, ARMS)
    fewer = sum(delivery.tokens(p["query_tool"]) < delivery.tokens(p["pasted_table"]) for p in pairs.values())
    more = sum(delivery.tokens(p["query_tool"]) > delivery.tokens(p["pasted_table"]) for p in pairs.values())
    only_pasted = sum(p["pasted_table"]["is_correct"] > p["query_tool"]["is_correct"] for p in pairs.values())
    only_tool = sum(p["query_tool"]["is_correct"] > p["pasted_table"]["is_correct"] for p in pairs.values())
    lines = delivery.summary(pairs, "lookup", "several")
    display(pd.DataFrame(lines))
    out = {"new": new, "pairs": len(pairs), "tool used fewer tokens": fewer, "more": more,
           "p": round(stats.mcnemar_exact(fewer, more), 4) if len(pairs) == len(questions) else None,
           "right only when pasted": only_pasted, "right only with the tool": only_tool, "arms": lines}
    print(json.dumps(out, indent=1))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The router: rules, then a model

# COMMAND ----------

for split in ("dev", "test"):
    print("rules", split, router.check(router.route_by_rules, split))

# COMMAND ----------

ROUTES = f"{lab}.ch10_routes"
if STAGE == "router":
    columns = "model STRING, prompt STRING, message STRING, expected STRING, route STRING, readable BOOLEAN, tokens INT"
    spark.sql(f"CREATE TABLE IF NOT EXISTS {ROUTES} ({columns})")
    model, prompt = Model(config.MODEL), hashlib.sha256(router.ROUTER.encode()).hexdigest()[:12]
    saved = [tuple(r) for r in spark.sql(f"SELECT message, tokens FROM {ROUTES} WHERE model = '{model.name}' "
                                         f"AND prompt = '{prompt}'").collect()]
    done, spent = {m for m, _ in saved}, sum(t for _, t in saved)
    for split in ("dev", "test"):
        for message, expected in router.messages(split):
            if message in done or spent + 800 > ROUTER_BUDGET:
                continue
            try:
                route, readable, used = router.route_by_model(model, message)
            except ModelUnavailable as error:
                print("Stopped, run this notebook again later:", error)
                break
            spent += used
            spark.createDataFrame([(model.name, prompt, message, expected, route, readable, used)],
                                  columns).write.mode("append").saveAsTable(ROUTES)
        else:
            continue
        break
    replies = spark.sql(f"SELECT message, route, readable FROM {ROUTES} WHERE model = '{model.name}' "
                        f"AND prompt = '{prompt}'").collect()
    chosen = {r[0]: r[1] if r[2] else "unreadable" for r in replies}         # never right, also for `clarify`
    out = {"routed": len(chosen), "tokens": spent, "unreadable": sum(not r[2] for r in replies)}
    for split in ("dev", "test"):
        known = [(m, e) for m, e in router.messages(split) if m in chosen]
        out[split] = [sum(chosen[m] == e for m, e in known), len(known)]
        print(split, [(m, e, chosen[m]) for m, e in known if chosen[m] != e])
    print(out)

# COMMAND ----------

dbutils.notebook.exit(json.dumps(out))
