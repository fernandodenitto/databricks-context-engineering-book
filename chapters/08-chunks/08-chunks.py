# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment of Chapter 8: where should a document be cut?
# MAGIC
# MAGIC The same forty documents, cut in five ways. The same questions search all five. Labels are places in the
# MAGIC source documents, so they do not depend on how we cut.
# MAGIC
# MAGIC The hypotheses are in `HYPOTHESIS.md`, written before the first run. The notebook needs no data from
# MAGIC `setup/00-setup`, only the schema `lab` that it creates.
# MAGIC
# MAGIC - Every vector is saved. If the run stops, run the notebook again: it continues.
# MAGIC - It makes about 220 embedding calls of 8 texts, about 450,000 tokens. It calls no chat model.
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
# MAGIC
# MAGIC `recall_800w` decides: the share of the answer in the first 800 words that the search returns. Beside every
# MAGIC score stands what a search gets that finds the right document and then guesses.

# COMMAND ----------

DECIDES = "recall_800w"
METRICS = ["recall_400w", DECIDES, "recall_1600w", "ndcg", "recall", "whole"]
MARGIN = 0.10                                       # the smallest difference that matters
vectors = chunk_experiment.load_vectors(spark, VECTORS, model.name)
asked = [q for q in queries if q["split"] == SPLIT]
rows = chunk_experiment.evaluate(asked, arms, documents, vectors)
guessed = chunk_experiment.guess(asked, arms, documents)


def averages(*keys):
    """The mean of every metric for each value of the keys, and the same for the search that guesses."""
    by_guess = text_experiment.group(guessed, *keys)
    return [{**dict(zip(keys, values)), "queries": len(group),
             **{name: round(mean(r[m] for r in part), 3) for m in METRICS
                for name, part in ((m, group), (f"{m}_guess", by_guess[values]))}}
            for values, group in sorted(text_experiment.group(rows, *keys).items())]


arms_table = averages("arm")
display(pd.DataFrame(arms_table))
display(pd.DataFrame(averages("family", "arm")))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per pair of arms
# MAGIC
# MAGIC Three comparisons of `recall_800w` are tested, and `p_holm` corrects for them. Overlap is judged by its interval
# MAGIC alone: "no difference that matters" needs the whole interval within the margin. The other metrics describe.
# MAGIC The clusters are the kinds of question.

# COMMAND ----------

TESTED = [("fixed", "headings"), ("fixed_matched", "headings"), ("fixed", "paragraphs")]
OVERLAP = ("fixed", "fixed_overlap")
pairs = {m: text_experiment.compare(rows, [*TESTED, OVERLAP], score=m, cluster="kind") for m in METRICS}
pairs = {m: text_experiment.rounded(text_experiment.holm(t, TESTED) if m == DECIDES else t)
         for m, t in pairs.items()}
for metric, table in pairs.items():
    print(metric)
    display(pd.DataFrame(table))
overlap = next(t for t in pairs[DECIDES] if (t["A"], t["B"]) == OVERLAP)
within_margin = -MARGIN < overlap["low"] and overlap["high"] < MARGIN
print("overlap:", "no difference that matters" if within_margin else "no claim, the numbers only describe")

# COMMAND ----------

# MAGIC %md
# MAGIC ## What the full set can detect
# MAGIC
# MAGIC The smallest true difference found with 80% power by a single test at 5%, from the spread seen here.
# MAGIC Questions of one kind move together, and the design effect says how much that costs. The pilot has two
# MAGIC questions per kind and the full run nine, so the pilot cannot measure it: until the full run it is the planned 1.5.

# COMMAND ----------

PLANNED_EFFECT = 1.5
n = sum(q["split"] == "full" for q in queries)
effects = [max(1, t["design_effect"]) if SPLIT == "full" else PLANNED_EFFECT for t in pairs[DECIDES]]
detectable = {f"{t['A']} / {t['B']}": round(2.8 * t["sd"] * (effect / n) ** 0.5, 3)
              for t, effect in zip(pairs[DECIDES], effects)}
print(n, "queries:", detectable)

# COMMAND ----------

# The scores, so that nobody has to embed again to repeat the analysis.
names = ["arm", "question_id", "kind", "family", "split", *METRICS]
spark.createDataFrame([tuple(r[c] for c in names) for r in rows], ", ".join(
    f"{c} {'DOUBLE' if c in METRICS else 'STRING'}" for c in names)
).write.mode("overwrite").saveAsTable(f"{lab}.chunk_scores_{SPLIT}")

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"missing": 0, "split": SPLIT, "arms": arms_table, "pairs": pairs,
                                  "detectable": detectable, "overlap_within_margin": within_margin}))
