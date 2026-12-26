# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment of Chapter 11: what makes a model choose the wrong tool?
# MAGIC
# MAGIC A model gets one request and a list of tools. We look only at the first tool it asks for. The lists differ
# MAGIC in length (5, 20, 60), in names and texts (clear or overlapping), and in how they were made (all tools, or
# MAGIC the five that a search found). Five arms, three tests.
# MAGIC
# MAGIC The hypotheses are in `HYPOTHESIS.md`, written before the first run. No tool runs, and the notebook needs no
# MAGIC data from `setup/00-setup`, only the schema `lab` that it creates.
# MAGIC
# MAGIC - Every answer is saved. If the run stops, run the notebook again: it continues.
# MAGIC - The defaults run the pilot: 20 requests, 5 arms, 100 calls, about 200,000 tokens.
# MAGIC - The full run: `stage` = `full`, 120 other requests, 5 arms, 600 calls, about 1.2 million tokens. Expect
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
# MAGIC ## The same tool, twice
# MAGIC
# MAGIC Name and text change together. The parameter never changes.

# COMMAND ----------

for look in (("distinct", "clear"), ("similar", "overlapping")):
    print(json.dumps(catalog.spec("order_delivery", *look)["function"], indent=1), "\n")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The search over all sixty tools
# MAGIC
# MAGIC Embeddings of the tools and of the requests, 8 texts per call. They are saved too.

# COMMAND ----------

CLEAR = ("distinct", "clear")
texts_to_embed = [r["text"] for r in requests] + [
    tool_arms.searchable(k, *CLEAR) for k in [*catalog.TARGETS, *catalog.OTHER_NAMES]]
embedder = Model(config.EMBEDDING_SERVICE)
missing = chunk_experiment.embed_missing(spark, VECTORS, embedder, texts_to_embed, max_calls=MAX_CALLS)
found = {}
if missing:
    print(missing, "texts have no vector yet: the search arm waits.")
else:
    vectors = chunk_experiment.load_vectors(spark, VECTORS, embedder.name)
    for r in requests:
        found[r["question_id"]] = {CLEAR: tool_arms.search(vectors, chunk_experiment.hash_of, r, *CLEAR)}
    hits = sum(r["key"] in found[r["question_id"]][CLEAR] for r in requests)
    print(f"The right tool is among the five for {hits} of {len(requests)} requests")

tasks = [tool_arms.make_task(r, found.get(r["question_id"])) for r in requests]

# COMMAND ----------

# MAGIC %md
# MAGIC ## Does the platform take sixty tools?
# MAGIC
# MAGIC The documentation allows 32 functions per request. One call tells. If it is refused, the arm `clear_30`
# MAGIC replaces `clear_60`, as written in `HYPOTHESIS.md`. The same happens if the saved calls show that sixty tools
# MAGIC cost hardly more tokens than twenty: then the platform drops some. A later run reads this from the saved rows.

# COMMAND ----------

def tools_are_dropped(prompt, large):
    """Whether the longest list costs less than 1.2 times the tokens of twenty tools."""
    return large in prompt and "clear_20" in prompt and prompt[large] < 1.2 * prompt["clear_20"]


used = {r[0]: r[1] for r in spark.sql(
    f"SELECT arm, AVG(prompt_tokens) FROM {TABLE} WHERE startswith(experiment, 'ch11-') GROUP BY arm").collect()}
LARGE = next((arm for arm in ("clear_60", "clear_30") if arm in used), None)
if tools_are_dropped(used, "clear_60"):
    LARGE = "clear_30"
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
# MAGIC All five arms of a request run one after the other, and one request of every tool before the second of any. If
# MAGIC the token budget ends early, the last requests are missing, in every arm.

# COMMAND ----------

new, ARMS = 0, [LARGE if arm == "clear_60" else arm for arm in tool_arms.ARMS]
if LARGE:
    ready = [a for a in ARMS if all(a in t["arms"] for t in tasks)]
    new = tool_experiment.run(
        spark, TABLE, EXPERIMENT, tasks, model, ready, max_calls=MAX_CALLS, max_tokens=MAX_TOKENS,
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
DROPPED = tools_are_dropped(prompt, LARGE)
if DROPPED:
    print(f"{LARGE} costs hardly more than twenty tools: the platform may drop tools. Do not use this arm.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The three tests
# MAGIC
# MAGIC The first and the third compare two arms: B minus A, as a share, so -0.15 is 15 points lost. The second compares
# MAGIC two losses: what overlap costs at 20 tools, minus what length costs from 5 tools to the longest list.
# MAGIC `p_holm` corrects for the three. The other lines describe.

# COMMAND ----------

PRIMARY = [("clear_20", "overlap_20"), ("length", "overlap"), (LARGE, "few_clear")]
OTHERS = [("clear_5", LARGE), ("clear_20", LARGE)]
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

right = {line["arm"]: line["right"] for line in arms_table if line["requests"] == len(requests)}
advice = None
if STAGE == "pilot" and set(ARMS) <= set(right):
    if DROPPED and LARGE == "clear_60":
        advice = "The platform drops tools. Run the pilot again: clear_30 takes the place of clear_60."
    elif right["clear_5"] < 80:
        advice = "clear_5 is below 80%: our clear texts or requests are not clear. Rewrite them once, new pilot."
    elif min(right[arm] for arm in ARMS) == 100:
        advice = "No error in any arm: no full run. Report the pilot with its interval."
    else:
        advice = "Run stage 'full'."
    print(advice)

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"new_calls": new, "answers": len(rows), "largest": LARGE, "arms": arms_table,
                                  "pairs": pairs, "advice": advice}, default=str))
