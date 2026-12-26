# Databricks notebook source
# MAGIC %md
# MAGIC # What the model sees
# MAGIC
# MAGIC One request of a support assistant, taken apart: which elements it holds and what each one costs.
# MAGIC
# MAGIC - It needs no tables: you can run it before `setup/00-setup`.
# MAGIC - The first half calls no model. The second half makes 23 short calls, about 10,000 tokens, and runs only
# MAGIC   if you set `call_models` to `yes`.

# COMMAND ----------

import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / "shared"), str(ROOT / "chapters" / "01-what-the-model-sees")]

import support_request
from ctxlab import anatomy, config, report
from ctxlab.models import Model

dbutils.widgets.dropdown("call_models", "no", ["no", "yes"])
CALL_MODELS = dbutils.widgets.get("call_models") == "yes"

# COMMAND ----------

# MAGIC %md
# MAGIC ## The request
# MAGIC
# MAGIC Everything the model gets for one answer: a list of messages and a list of tool definitions.

# COMMAND ----------

messages, tools = support_request.messages(), support_request.TOOLS
for m in messages:
    calls = [f"{c['function']['name']} {c['function']['arguments']}" for c in m.get("tool_calls", [])]
    print(f"--- {m['role']}\n{m['content'] or calls}\n")
print(len(tools), "tool definitions")

# COMMAND ----------

# MAGIC %md
# MAGIC ## An estimate, without a model
# MAGIC
# MAGIC Characters divided by four. Good enough to see which element is large, not to compare two that are close.

# COMMAND ----------

print(anatomy.table(anatomy.estimate(messages, tools)))

# COMMAND ----------

# MAGIC %md
# MAGIC The agent sends the whole list again at every step.

# COMMAND ----------

for step, request in enumerate(anatomy.requests_of_run(messages), 1):
    print(step, sum(anatomy.estimate(request, tools).values()), "tokens, estimated")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Real counts, from saved answers
# MAGIC
# MAGIC Chapter 6 saved the prompt tokens of 502 answers. Every question was asked with the bare schema and with
# MAGIC four additions, so the size of an addition is a subtraction. No model is called here.

# COMMAND ----------

results = ROOT / "chapters" / "06-data-as-context" / "results"
pilot = report.read_csv(results / "pilot-answers.csv")
size = {(r["model"], r["arm"], r["question_id"]): r["prompt_tokens"] for r in pilot}
for arm in ("placebo", "pasted_facts", "comments", "metric_views"):
    for model in (config.MODEL, config.SECOND_MODEL):
        added = {n - size[m, "schema_only", q] for (m, a, q), n in size.items()
                 if (m, a) == (model, arm)}
        print(f"{arm:<14}{model.split('.')[-1][:14]:<16}{sorted(added)}")

# COMMAND ----------

# MAGIC %md
# MAGIC The same answer, one word, costs one model 5 tokens and the other many more: it reasons first.

# COMMAND ----------

for model in (config.MODEL, config.SECOND_MODEL):
    out = [r["completion_tokens"] for r in pilot
           if r["model"] == model and r["answer"].strip() == "CANNOT_ANSWER"
           and r["difficulty"] == "unanswerable" and r["repetition"] == 1]
    print(model.split(".")[-1][:14], len(out), "answers of one word,",
          min(out), "to", max(out), "tokens")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The same request, counted by two models
# MAGIC
# MAGIC `wrapping` is what no element explains: the message format of the model and whatever the server adds.

# COMMAND ----------

if CALL_MODELS:
    for name in (config.MODEL, config.SECOND_MODEL):
        print(name)
        print(anatomy.table(anatomy.measure(Model(name), messages, tools)), "\n")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The answer is part of the bill
# MAGIC
# MAGIC The same request, answered. A reasoning model also writes text that you do not see here, and it counts.

# COMMAND ----------

if CALL_MODELS:
    reply = Model(config.MODEL).ask(messages, tools=tools)
    print(reply["text"], "\n")
    print(reply["prompt_tokens"], "tokens in,", reply["completion_tokens"], "tokens out")
