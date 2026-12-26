# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment 3: where should a document be cut?
# MAGIC
# MAGIC The same forty documents, cut in five ways. The same questions search all five. Labels are places in the
# MAGIC source documents, so they do not depend on how we cut.
# MAGIC
# MAGIC The hypotheses are in `HYPOTHESIS.md`, written before the first run. The notebook needs no data from
# MAGIC `setup/00-setup`, only the schema `lab` that it creates.
# MAGIC
# MAGIC - Every vector is saved. If the run stops, run the notebook again: it continues.
# MAGIC - It makes about 230 embedding calls of 8 texts, about 430,000 tokens. It calls no chat model.
# MAGIC - To look at the analysis without calling a model, set `max_calls` to 0.

# COMMAND ----------

import json
import pathlib
import sys
from statistics import mean

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
CHAPTER = ROOT / "chapters" / "08-chunks"
sys.path[:0] = [str(CHAPTER)] + [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

import chunk_arms
import long_documents
import pandas as pd
import retrieval
from ctxlab import chunk_experiment, config, text_experiment
from ctxlab.models import Model

dbutils.widgets.dropdown("split", "pilot", ["pilot", "full"])
dbutils.widgets.text("max_calls", "300")
SPLIT, MAX_CALLS = dbutils.widgets.get("split"), int(dbutils.widgets.get("max_calls"))

lab = config.Places(spark).name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")
VECTORS = f"{lab}.chunk_vectors"
model = Model(config.EMBEDDING_SERVICE)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Documents, questions, labels

# COMMAND ----------

documents = long_documents.long_document_rows()
queries = retrieval.build_queries(documents)
content = {d["doc_id"]: d["content"] for d in documents}
for query in queries[::60]:
    print(query["question"])
    for doc_id, start, end in query["labels"]:
        print("   ", doc_id, start, end, "|", content[doc_id][start:end])

# COMMAND ----------

# MAGIC %md
# MAGIC ## The five ways to cut

# COMMAND ----------

arms = chunk_arms.make_arms(documents)
cut = chunk_arms.cut_labels(arms, queries)
display(pd.DataFrame([{**line, "labels_cut": round(cut[line["arm"]], 3)} for line in chunk_arms.cost(arms)]))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Embed

# COMMAND ----------

everything = [q["question"] for q in queries] + [c["text"] for chunks in arms.values() for c in chunks]
missing = chunk_experiment.embed_missing(spark, VECTORS, model, everything, max_calls=MAX_CALLS)
print(missing, "texts still have no vector")
if missing:
    dbutils.notebook.exit(json.dumps({"missing": missing}))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Search and judge
# MAGIC
# MAGIC Plain Python compares every question with every chunk. It takes some seconds.

# COMMAND ----------

METRICS = ["ndcg", "recall", "whole", "recall_budget"]
vectors = chunk_experiment.load_vectors(spark, VECTORS, model.name)
rows = chunk_experiment.evaluate([q for q in queries if q["split"] == SPLIT], arms, documents, vectors)


def averages(*keys):
    """The mean of every metric for each value of the keys."""
    return [{**dict(zip(keys, values)), "queries": len(group),
             **{m: round(mean(r[m] for r in group), 3) for m in METRICS}}
            for values, group in sorted(text_experiment.group(rows, *keys).items())]


arms_table = averages("arm")
display(pd.DataFrame(arms_table))
display(pd.DataFrame(averages("family", "arm")))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per pair of arms
# MAGIC
# MAGIC Four comparisons of nDCG@10 test the hypotheses, and `p_holm` corrects for them. The other metrics describe.
# MAGIC The clusters are the kinds of question.

# COMMAND ----------

PRIMARY = [("fixed", "headings"), ("fixed", "fixed_overlap"), ("fixed_matched", "headings"), ("fixed", "paragraphs")]
pairs = {m: text_experiment.compare(rows, PRIMARY, score=m, cluster="kind") for m in METRICS}
pairs = {m: text_experiment.rounded(text_experiment.holm(t, PRIMARY) if m == "ndcg" else t)
         for m, t in pairs.items()}
for metric, table in pairs.items():
    print(metric)
    display(pd.DataFrame(table))

# COMMAND ----------

# MAGIC %md
# MAGIC ## What the full set can detect
# MAGIC
# MAGIC The smallest true difference found with 80% power by a single test at 5%, from the spread seen here.

# COMMAND ----------

n = sum(q["split"] == "full" for q in queries)
detectable = {f"{t['A']} / {t['B']}": round(2.8 * t["sd"] * (max(1, t["design_effect"]) / n) ** 0.5, 3)
              for t in pairs["ndcg"]}
print(n, "queries:", detectable)

# COMMAND ----------

# The scores, so that nobody has to embed again to repeat the analysis.
names = ["arm", "question_id", "kind", "family", "split", *METRICS]
spark.createDataFrame([tuple(r[c] for c in names) for r in rows], ", ".join(
    f"{c} {'DOUBLE' if c in METRICS else 'STRING'}" for c in names)
).write.mode("overwrite").saveAsTable(f"{lab}.chunk_scores_{SPLIT}")

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"missing": 0, "split": SPLIT, "arms": arms_table, "pairs": pairs,
                                  "detectable": detectable}))
