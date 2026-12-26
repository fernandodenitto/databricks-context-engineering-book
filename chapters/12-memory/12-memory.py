# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment of Chapter 12: how many memories should the model see?
# MAGIC
# MAGIC Invented customers have 59 memories each. For one question about a customer, six rules pick the memories
# MAGIC that enter the prompt: none, the 3, 10 or 30 closest in meaning, the 10 closest without replaced ones, or
# MAGIC all the current ones of the right topic.
# MAGIC
# MAGIC The hypotheses are in `HYPOTHESIS.md`, written before the first run. The notebook needs no data from
# MAGIC `setup/00-setup`, only the schema `lab` that it creates. It uses Delta tables and no other store.
# MAGIC
# MAGIC - Every answer and every vector is saved. If the run stops, run the notebook again: it continues.
# MAGIC - The defaults run the pilot: 6 customers, 36 questions, 252 short calls, about 160,000 tokens.
# MAGIC - The full run: `stage` = `full`, 40 other customers, 240 questions, 1,440 calls, about 970,000 tokens.
# MAGIC   Expect several days on Free Edition.
# MAGIC - To look at the analysis without calling a model, set `max_calls` to 0.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
CHAPTER = ROOT / "chapters" / "12-memory"
sys.path[:0] = [str(CHAPTER)] + [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

import customer_memories
import memory_arms
import pandas as pd
from ctxlab import chunk_experiment, config, text_experiment
from ctxlab.models import Model

dbutils.widgets.dropdown("stage", "pilot", ["pilot", "full"])
dbutils.widgets.dropdown("level", "standard", list(customer_memories.LEVELS))
dbutils.widgets.text("max_calls", "1500")
STAGE, LEVEL = dbutils.widgets.get("stage"), dbutils.widgets.get("level")
MAX_CALLS = int(dbutils.widgets.get("max_calls"))
EXPERIMENT, TOPICS = f"ch12-{STAGE}-{LEVEL}", f"ch12-topics-{STAGE}-{LEVEL}"

lab = config.Places(spark).name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")
ANSWERS, VECTORS = f"{lab}.text_answers", f"{lab}.memory_vectors"
MEMORIES = f"{lab}.customer_memories_{STAGE}_{LEVEL}"
models, embedder = {config.MODEL: Model(config.MODEL)}, Model(config.EMBEDDING_SERVICE)


def stop(reason):
    """Leave the notebook before the results: something is still missing."""
    dbutils.notebook.exit(json.dumps({"unfinished": reason}))


def ask(name, tasks, arms, calls_left):
    """One part of the experiment, within the token budget of all its parts."""
    return text_experiment.run(spark, ANSWERS, name, tasks, models, arms, max_calls=calls_left,
                               max_tokens=memory_arms.MAX_TOKENS, token_budget=memory_arms.TOKEN_BUDGET,
                               budget_prefix="ch12-", save_every=10)


def saved(name, tasks):
    """The saved answers to these prompts."""
    rows = text_experiment.read(spark, ANSWERS, name, memory_arms.MAX_TOKENS)
    return memory_arms.of_these_prompts(rows, tasks)

# COMMAND ----------

# MAGIC %md
# MAGIC ## The customers and their memories
# MAGIC
# MAGIC The memories go to a Delta table and come back from it. The questions stay in Python, with their answers.

# COMMAND ----------

numbers = memory_arms.PILOT if STAGE == "pilot" else memory_arms.FULL
customers = [customer_memories.make_customer(n, LEVEL) for n in numbers]
FIELDS = ("memory_id", "customer_id", "topic", "text", "saved_on", "superseded_on", "source_session")
spark.createDataFrame([tuple(m[f] for f in FIELDS) for c in customers for m in c["memories"]],
                      "memory_id STRING, customer_id STRING, topic STRING, text STRING, saved_on DATE, "
                      "superseded_on DATE, source_session STRING").write.mode("overwrite").saveAsTable(MEMORIES)

for customer in customers:
    rows = spark.sql(f"SELECT {', '.join(FIELDS)} FROM {MEMORIES} "
                     f"WHERE customer_id = '{customer['customer_id']}' ORDER BY memory_id").collect()
    customer["memories"] = [dict(zip(FIELDS, row)) for row in rows]

for question in customers[0]["questions"]:
    print(question["kind"].ljust(14), question["question"], "|", question["truth"],
          "| used to be " + ", ".join(question["stale"]) if question["stale"] else "")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Which topic does a question need?
# MAGIC
# MAGIC The structured lookup needs a topic. A model names it, one call per question, and may be wrong.

# COMMAND ----------

topic_tasks = memory_arms.topic_tasks(customers)
used = ask(TOPICS, topic_tasks, ["topics"], MAX_CALLS)
topic_rows = saved(TOPICS, topic_tasks)
topics = memory_arms.read_topics(topic_rows)
if len(topics) < len(topic_tasks):
    stop(f"{len(topic_tasks) - len(topics)} questions have no topic yet")
asked = [q for c in customers for q in c["questions"]]
print("right topic named for", sum(memory_arms.right_topic(q) in topics[q["question_id"]] for q in asked),
      "of", len(asked), "questions")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The vectors

# COMMAND ----------

texts = memory_arms.texts_to_embed(customers)
missing = chunk_experiment.embed_missing(spark, VECTORS, embedder, texts, max_calls=None if MAX_CALLS else 0)
if missing:
    stop(f"{missing} texts have no vector yet")
by_hash = chunk_experiment.load_vectors(spark, VECTORS, embedder.name)
vectors = {t: by_hash[chunk_experiment.hash_of(t)] for t in texts}

# COMMAND ----------

# MAGIC %md
# MAGIC ## The search on its own
# MAGIC
# MAGIC Before a model answers anything: does the search bring what the question needs? `all_10` is the percentage of
# MAGIC questions whose needed memories are all among the first ten, `old_10` the percentage where a replaced version
# MAGIC is there. The second table shows whether a threshold could tell when nothing is known.

# COMMAND ----------

reach = memory_arms.reach(customers, vectors)
display(pd.DataFrame(reach))
best = memory_arms.best_scores(customers, vectors)
for kind in customer_memories.KINDS:
    scores = sorted(s for k, s in best if k == kind)
    print(f"{kind:<14} best similarity: lowest {scores[0]:.3f}, middle {scores[len(scores) // 2]:.3f}, "
          f"highest {scores[-1]:.3f}")
enough = memory_arms.covered(customers, vectors)
print(len(enough), "of", len(asked), "questions have all they need in the first ten")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The prompts

# COMMAND ----------

ARMS = memory_arms.ARMS if STAGE == "pilot" else memory_arms.FULL_ARMS
tasks = memory_arms.tasks(customers, vectors, topics)
for arm in ARMS:
    sizes = [memory_arms.tokens(t["prompts"][arm]) for t in tasks]
    print(f"{arm:<14}{sum(sizes) / len(sizes):>6.0f} tokens on average, estimated")
print("\n" + tasks[1]["prompts"]["semantic_10"][0]["content"], "\n")
print(tasks[1]["prompts"]["semantic_10"][1]["content"])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Run

# COMMAND ----------

new = ask(EXPERIMENT, tasks, ARMS, max(0, MAX_CALLS - used))
print(used + new, "new calls,", f"{text_experiment.tokens_spent(spark, ANSWERS, 'ch12-'):,} tokens spent so far")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per arm
# MAGIC
# MAGIC `stale` counts answers that used to be true, `declined` those that say it is not known, `other` wrong values.
# MAGIC When the answer really is not known, declining is `right`. While the run is unfinished, only questions with an
# MAGIC answer in every arm count. The call that names the topic is a cost of `structured` alone.

# COMMAND ----------

answers = saved(EXPERIMENT, tasks)
rows = memory_arms.score(text_experiment.complete_tasks(answers, ARMS), customers)
complete = len(rows) == len(tasks) * len(ARMS)
if not complete:
    print(f"Not finished: {len(answers)} of {len(tasks) * len(ARMS)} answers. Judge nothing before the last one.")
arms_table = memory_arms.outcomes(rows)
kinds_table = memory_arms.outcomes(rows, "kind", "arm")
if rows:
    display(pd.DataFrame(arms_table))
    display(pd.DataFrame(kinds_table))
topic_tokens = sum(r["prompt_tokens"] + r["completion_tokens"] for r in topic_rows) / len(topic_rows)
print(f"structured: add {topic_tokens:.0f} tokens per question for the call that names the topic")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The four comparisons
# MAGIC
# MAGIC Differences are B minus A, as a share. Test 2 uses only the questions for which ten memories are enough, so
# MAGIC a loss can only come from the twenty extra ones. Test 3 counts stale answers to questions about updated facts.
# MAGIC The tests are made once, when every answer is there. The pilot shows the lines, but tests nothing.

# COMMAND ----------

pairs = text_experiment.rounded(memory_arms.compare(rows, enough)) if complete else []
if pairs:
    display(pd.DataFrame(pairs))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The rule of the pilot

# COMMAND ----------

advice = None
if STAGE == "pilot":
    kept = {a: [r["right"] for r in rows if r["arm"] == a and r["question_id"] in enough]
            for a in ("semantic_10", "semantic_30")}
    if all(kept.values()) and len(kept["semantic_30"]) == len(enough):
        share = {a: 100 * sum(v) / len(v) for a, v in kept.items()}
        if share["semantic_10"] < 70:
            advice = "Below 70% with all that is needed: read the wrong answers before you go on."
        elif share["semantic_30"] > 95 and LEVEL == "standard":
            advice = "semantic_30 is above 95%: no room for a loss. Run the pilot once more at level 'harder'."
        else:
            advice = "Run stage 'full' at this level."
        print(advice)

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"new_calls": used + new, "answers": len(answers), "arms": arms_table, "reach": reach,
                                  "topic_tokens": round(topic_tokens),
                                  "enough": len(enough), "pairs": pairs, "advice": advice}, default=str))
