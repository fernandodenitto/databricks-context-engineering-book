# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment 4: what makes a model choose the wrong tool?
# MAGIC
# MAGIC A model gets one request and a list of tools. We look only at the first tool it asks for. The lists differ
# MAGIC in length (5, 20, 60), in names and texts (clear or overlapping), and in how they were made (all tools, or
# MAGIC the five that a search found).
# MAGIC
# MAGIC The hypotheses are in `HYPOTHESIS.md`, written before the first run. No tool runs, and the notebook needs no
# MAGIC data from `setup/00-setup`, only the schema `lab` that it creates.
# MAGIC
# MAGIC - Every answer is saved. If the run stops, run the notebook again: it continues.
# MAGIC - The defaults run the pilot: 20 requests, 5 arms, 100 calls, about 200,000 tokens.
# MAGIC - The full run: `stage` = `full`, 80 other requests, 9 arms, 720 calls, about 1.2 million tokens. Expect
# MAGIC   several days on Free Edition.
# MAGIC - To look at the analysis without calling a model, set `max_calls` to 0.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
CHAPTER = ROOT / "chapters" / "11-tools-mcp-and-skills"
sys.path[:0] = [str(CHAPTER)] + [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

import ch11_design
import pandas as pd
import tool_arms
import tool_catalog as catalog
import tool_requests
from ctxlab import chunk_experiment, config, text_experiment, tool_experiment
from ctxlab.models import Model, ModelUnavailable

dbutils.widgets.dropdown("stage", "pilot", ["pilot", "full"])
dbutils.widgets.text("max_calls", "800")
dbutils.widgets.text("max_tokens", "1500")
STAGE = dbutils.widgets.get("stage")
MAX_CALLS, MAX_TOKENS = int(dbutils.widgets.get("max_calls")), int(dbutils.widgets.get("max_tokens"))
EXPERIMENT = f"ch11-{STAGE}"

lab = config.Places(spark).name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")
TABLE, VECTORS = f"{lab}.tool_choices", f"{lab}.tool_vectors"
spark.sql(f"CREATE TABLE IF NOT EXISTS {TABLE} ({tool_experiment.COLUMNS})")
model = Model(config.MODEL)
requests = tool_requests.for_stage(STAGE)

# COMMAND ----------

# MAGIC %md
# MAGIC ## The same tool, four times
# MAGIC
# MAGIC Two names and two texts. The parameter never changes.

# COMMAND ----------

for names in ("distinct", "similar"):
    for texts in ("clear", "overlapping"):
        print(json.dumps(catalog.spec("order_delivery", names, texts)["function"], indent=1), "\n")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The search over all sixty tools
# MAGIC
# MAGIC Embeddings of the tools and of the requests, 8 texts per call. They are saved too.

# COMMAND ----------

LOOKS = [("distinct", "clear"), ("similar", "overlapping")]
texts_to_embed = [r["text"] for r in requests] + [
    tool_arms.searchable(k, *look) for look in LOOKS for k in [*catalog.TARGETS, *catalog.OTHER_NAMES]]
embedder = Model(config.EMBEDDING_SERVICE)
missing = chunk_experiment.embed_missing(spark, VECTORS, embedder, texts_to_embed, max_calls=MAX_CALLS)
found = {}
if missing:
    print(missing, "texts have no vector yet: the two search arms wait.")
else:
    vectors = chunk_experiment.load_vectors(spark, VECTORS, embedder.name)
    for r in requests:
        found[r["question_id"]] = {look: tool_arms.search(vectors, chunk_experiment.hash_of, r, *look)
                                   for look in LOOKS}
    for look in LOOKS:
        hits = sum(r["key"] in found[r["question_id"]][look] for r in requests)
        print(f"{' names, '.join(look)} texts: the right tool is among the five for {hits} of {len(requests)}")

tasks = [tool_arms.make_task(r, found.get(r["question_id"])) for r in requests]

# COMMAND ----------

# MAGIC %md
# MAGIC ## Does the platform take sixty tools?
# MAGIC
# MAGIC The documentation allows 32 functions per request. One call tells. If it is refused, the arm `clear_30`
# MAGIC replaces `clear_60`, as written in `HYPOTHESIS.md`. A later run reads the answer from the saved rows.

# COMMAND ----------

used = {r[0] for r in spark.sql(
    f"SELECT DISTINCT arm FROM {TABLE} WHERE startswith(experiment, 'ch11-')").collect()}
LARGE = next((arm for arm in ("clear_60", "clear_30") if arm in used), None)
if LARGE is None and MAX_CALLS > 0:
    try:
        model.ask(tasks[0]["messages"], max_tokens=16, tools=tasks[0]["arms"]["clear_60"]["tools"])
        LARGE = "clear_60"
    except ModelUnavailable as error:
        print(f"Stopped: {error}")
    except ValueError as error:                            # refused for good: a retry cannot help
        print(f"Sixty tools are refused: {error}")
        LARGE = "clear_30"
print("largest list:", LARGE)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Run
# MAGIC
# MAGIC The arms that test the hypotheses go first. If the token budget ends early, it cuts the describing arms.

# COMMAND ----------

def with_large(arms):
    return [LARGE if a == "clear_60" else a for a in arms]


new, FIRST = 0, with_large(tool_arms.PILOT_ARMS)
LATER = [a for a in with_large(tool_arms.ARMS) if a not in FIRST] if STAGE == "full" else []
if LARGE:
    for arms in (FIRST, LATER):
        ready = [a for a in arms if all(a in t["arms"] for t in tasks)]
        new += tool_experiment.run(
            spark, TABLE, EXPERIMENT, tasks, model, ready, max_calls=MAX_CALLS - new, max_tokens=MAX_TOKENS,
            token_budget=ch11_design.TOKEN_BUDGET, budget_prefix="ch11-")
print(new, "new calls,", f"{tool_experiment.tokens_spent(spark, TABLE, 'ch11-'):,} tokens spent so far")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Results per arm
# MAGIC
# MAGIC Shares are percentages of the requests. `sibling` is a tool of the same family, `other` any other tool of the
# MAGIC list, `none` an answer without a tool. `right_is_shown` is below 100 only where a search made the list.

# COMMAND ----------

rows = [r.asDict() for r in spark.sql(f"SELECT * FROM {TABLE} WHERE experiment = '{EXPERIMENT}'").collect()]
rows = tool_experiment.current(rows, tasks)
arms_table = tool_experiment.per_arm(rows)
families_table = tool_experiment.per_arm(rows, "family", "arm")
if rows:
    display(pd.DataFrame(arms_table))
    display(pd.DataFrame(families_table))
prompt = {line["arm"]: line["prompt_tokens"] for line in arms_table}
if LARGE in prompt and "clear_20" in prompt and prompt[LARGE] < 1.2 * prompt["clear_20"]:
    print("The longest list costs hardly more than twenty tools: the platform may drop tools. Do not use this arm.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The three tests
# MAGIC
# MAGIC The first and the third compare two arms: B minus A, as a share, so -0.15 is 15 points lost. The second compares
# MAGIC two losses: what overlap costs at 20 tools, minus what length costs from 5 tools to the longest list.
# MAGIC `p_holm` corrects for the three. The other lines describe.

# COMMAND ----------

PRIMARY = [("clear_20", "overlap_20"), ("length", "overlap"), (LARGE, "few_clear")]
OTHERS = [("clear_5", LARGE), ("clear_5", "overlap_5"), ("clear_20", "names_20"), ("clear_20", "texts_20"),
          ("overlap_20", "few_overlap")]
two_losses = tool_experiment.losses(rows, {"length": ("clear_5", LARGE), "overlap": ("clear_20", "overlap_20")})
pairs = (text_experiment.compare(rows, PRIMARY + OTHERS)
         + text_experiment.compare(two_losses, PRIMARY, score="loss"))
pairs = text_experiment.rounded(text_experiment.holm(pairs, PRIMARY))
if pairs:
    display(pd.DataFrame(pairs))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The wrong choices, one by one
# MAGIC
# MAGIC Read them before you believe a number. A request with two defensible tools is a fault of ours.

# COMMAND ----------

text_of = {r["question_id"]: r["text"] for r in requests}
wrong = [{"arm": r["arm"], "request": text_of[r["question_id"]], "right": r["right_tool"],
          "called": r["called"], "outcome": r["outcome"]} for r in rows if not r["is_correct"]]
if wrong:
    display(pd.DataFrame(sorted(wrong, key=lambda w: (w["request"], w["arm"]))))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The rule of the pilot

# COMMAND ----------

right, advice = {line["arm"]: line["right"] for line in arms_table}, None
complete = all(line["requests"] == len(requests) for line in arms_table) and set(FIRST) <= set(right)
if STAGE == "pilot" and complete:
    if right["clear_5"] < 80:
        advice = "clear_5 is below 80%: our clear texts or requests are not clear. Rewrite them once, new pilot."
    elif min(right.values()) == 100:
        advice = "No error in any arm: no full run. Report the pilot with its interval."
    else:
        advice = "Run stage 'full'."
    print(advice)

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"new_calls": new, "answers": len(rows), "largest": LARGE, "arms": arms_table,
                                  "pairs": pairs, "advice": advice}, default=str))
