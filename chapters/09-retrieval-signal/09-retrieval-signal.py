# Databricks notebook source
# MAGIC %md
# MAGIC # Chapter 9: which stage failed?
# MAGIC
# MAGIC An assistant with five planted faults, 37 questions, and a function that names the first stage that went
# MAGIC wrong. The cells up to "With a model" call no model. They print the same numbers as the book.
# MAGIC
# MAGIC | `stage` | What it adds | Model tokens, estimated |
# MAGIC |---|---|---|
# MAGIC | `offline` | nothing | 0 |
# MAGIC | `vectors` | 91 short texts through the embedding model: words against vectors against both | about 5,000 |
# MAGIC | `judge` | the same, and 37 questions to a chat model: are these passages enough? | at most 60,000 |
# MAGIC
# MAGIC Every vector and every verdict is saved. If the daily limit stops the run, run the notebook again.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / "chapters" / "09-retrieval-signal"),
                *(str(ROOT / folder) for folder in ("shared", "datagen"))]

from collections import Counter

import faults
import pandas as pd
import retrieval_log
import search_measures as measures
from ctxlab import chunk_experiment, config, ranking
from ctxlab.models import Model
from probes import probes

dbutils.widgets.dropdown("stage", "offline", ["offline", "vectors", "judge"])
dbutils.widgets.text("max_calls", "50")
STAGE, MAX_CALLS = dbutils.widgets.get("stage"), int(dbutils.widgets.get("max_calls"))
places = config.Places(spark)
lab, knowledge = places.name("lab"), places.name("knowledge")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")
chunks = faults.all_chunks()
by_words = ranking.keyword_search(chunks)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Two versions of one policy

# COMMAND ----------

question = "What is the return window for most items?"
for day in ("2025-06-30", "2026-06-30"):
    print(day, [c["chunk_id"] for c in by_words(question) if ranking.valid_on(c, day)][:3])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Five planted faults

# COMMAND ----------

counts = []
for name, settings in faults.repairs():
    evaluated = faults.evaluate(settings, chunks)
    n = Counter(stage for _, _, stage in evaluated)
    counts.append({"assistant": name, **{s: n[s] for s in faults.STAGES}})
    if name == "as delivered":
        first = evaluated
display(pd.DataFrame(counts))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The same logs, joined with the catalog
# MAGIC
# MAGIC This needs the tables of `setup/00-setup`.

# COMMAND ----------

LOG = f"{lab}.retrieval_log"
spark.createDataFrame(retrieval_log.rows_of(first, faults.TODAY),
                      retrieval_log.COLUMNS).write.mode("overwrite").saveAsTable(LOG)
for query in (retrieval_log.WHAT_WAS_SHOWN, retrieval_log.NEVER_FOUND):
    for row in spark.sql(query.format(log=LOG, knowledge=knowledge)).collect():
        print(tuple(row))

# COMMAND ----------

# MAGIC %md
# MAGIC ## With a model: words, vectors, both

# COMMAND ----------

searches = {"words": by_words}
if STAGE != "offline":
    embedder, VECTORS = Model(config.EMBEDDING_SERVICE), f"{lab}.ch09_vectors"
    wanted = [c["text"] for c in chunks] + [p["question"] for p in probes()]
    missing = chunk_experiment.embed_missing(spark, VECTORS, embedder, wanted, max_calls=MAX_CALLS)
    if missing:
        print(missing, "texts have no vector yet.")
    else:
        vectors = chunk_experiment.load_vectors(spark, VECTORS, embedder.name)
        by_meaning = measures.vector_search(chunks, vectors, chunk_experiment.hash_of)
        searches["vectors"] = by_meaning
        searches["both"] = lambda q: ranking.fuse(by_words(q)[:20], by_meaning(q)[:20])

report = {}
for name, search in searches.items():
    in_force = lambda q, s=search: [c for c in s(q) if ranking.valid_on(c, faults.TODAY)]      # noqa: E731
    with_answer, without = measures.top_scores(in_force)
    report[name] = {"recall": measures.recall_at(in_force),
                    "scores with an answer": [with_answer[0], with_answer[-1]],
                    "scores without": [without[0], without[-1]],
                    "best threshold": ranking.best_threshold(with_answer, without)}
    print(name, json.dumps(report[name], indent=1))

# COMMAND ----------

# MAGIC %md
# MAGIC ## With a model: are these passages enough?

# COMMAND ----------

if STAGE == "judge" and "both" not in searches:
    print("The judge waits: some vectors are missing. Run this notebook again.")
elif STAGE == "judge":
    search = searches["both"]
    in_force = lambda q: [c for c in search(q) if ranking.valid_on(c, faults.TODAY)]           # noqa: E731
    judge, VERDICTS = Model(config.MODEL), f"{lab}.ch09_verdicts"
    new = measures.judge_all(spark, VERDICTS, judge, in_force, chunk_experiment.hash_of, max_calls=MAX_CALLS)
    current = {(p["question_id"], chunk_experiment.hash_of(str(
        measures.enough_messages(p["question"], in_force(p["question"])[:3])))) for p in probes()}
    verdict = {r[0]: r[2] for r in spark.sql(f"SELECT question_id, prompt_hash, verdict FROM {VERDICTS} "
                                             f"WHERE model = '{judge.name}'").collect()
               if (r[0], r[1]) in current}
    truth = {p["question_id"]: any(measures.holds(c, p) for c in in_force(p["question"])[:3]) for p in probes()}
    table = Counter(("sentence there" if truth[q] else "sentence not there", v or "unreadable")
                    for q, v in verdict.items())
    report["judge"] = {" / ".join(k): n for k, n in sorted(table.items())}
    print(new, "new calls;", report["judge"])

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"counts": counts, "report": report}))
