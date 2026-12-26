# Databricks notebook source
# MAGIC %md
# MAGIC # Experiment: curating a Genie Agent, one kind of context at a time
# MAGIC
# MAGIC The notebook creates a Genie Agent, adds one kind of context per step, and runs the same benchmark
# MAGIC after each step. `HYPOTHESIS.md` says what we expect. It was written before the first run.
# MAGIC
# MAGIC Run `setup/00-setup` first.
# MAGIC
# MAGIC - Every result is saved. Run the notebook again and it continues with the next step.
# MAGIC - One step asks Genie 42 questions. `max_runs` limits the steps per execution. Set it to 0 to look at
# MAGIC   saved results without asking anything.
# MAGIC - The benchmark API is in Beta.

# COMMAND ----------

# MAGIC %pip install --quiet "databricks-sdk>=0.180.0"

# COMMAND ----------

# MAGIC %restart_python

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
HERE = ROOT / "chapters" / "07-curating-genie-agents"
sys.path[:0] = [str(ROOT / folder) for folder in ("shared", "datagen", "questions")] + [str(HERE)]

import bank
import curation
import genie_client
import shop
from ctxlab import config, experiment, measuring, report
from ctxlab.scoring import is_correct
from ctxlab.sql import run_read_only, uses_table
from databricks.sdk import WorkspaceClient

dbutils.widgets.text("experiment", "ch07-steps")
dbutils.widgets.text("questions", "42")
dbutils.widgets.text("max_runs", "2")
dbutils.widgets.text("warehouse_id", "")
dbutils.widgets.text("judge_again", "")          # name of an earlier experiment: judge its answers, ask nothing
EXPERIMENT = dbutils.widgets.get("experiment")
N, MAX_RUNS = int(dbutils.widgets.get("questions")), int(dbutils.widgets.get("max_runs"))

spark.conf.set("spark.sql.session.timeZone", "UTC")
places = config.Places(spark)
bare, documented, clean, lab = (places.name(s) for s in ("bare", "documented", "shop", "lab"))
w = WorkspaceClient()
WAREHOUSE = dbutils.widgets.get("warehouse_id") or next(iter(w.warehouses.list())).id

# COMMAND ----------

# MAGIC %md
# MAGIC ## The benchmark
# MAGIC
# MAGIC Questions of the `dev` split that the data can answer, spread over the templates. Their reference SQL
# MAGIC reads the clean tables, which the agent never sees.

# COMMAND ----------

dev = [q for q in bank.usable(bank.build_bank()) if q["split"] == "dev" and q["truth_sql"]]
questions = experiment.add_truths(spark, bank.pick(dev, N), clean)
benchmarks = [curation.benchmark(n, q, clean, shop.SCHEMAS) for n, q in enumerate(questions)]
by_id = {b["id"]: q for b, q in zip(benchmarks, questions)}
print(len(questions), "questions from", len({q["template_id"] for q in questions}), "templates")

# COMMAND ----------

# MAGIC %md
# MAGIC ## What each step holds
# MAGIC
# MAGIC Nothing is sent yet. `serialize` checks the rules that the documentation of the API lists.

# COMMAND ----------

spaces = {step: curation.build_space(step, bare, documented, benchmarks)
          for step in curation.RUNS}
print(report.as_text([{"step": step, **curation.count_parts(s), "chars": len(curation.serialize(s))}
                      for step, s in spaces.items()]))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Run the steps that are missing
# MAGIC
# MAGIC The whole configuration is replaced at every step. Then the notebook reads it back and compares the
# MAGIC number of entries of each kind: a setting that the platform dropped would make the step a fiction.
# MAGIC Joins that the platform adds from the keys of the tables are reported, and the step goes on.
# MAGIC
# MAGIC The id of a benchmark run is saved as soon as the run starts. If this cell stops, run it again: it
# MAGIC picks up that run and does not ask its questions a second time.
# MAGIC
# MAGIC `is_right` is our own verdict: the rows of Genie's query against the rows of the truth. `assessment`
# MAGIC is the verdict of the benchmark.

# COMMAND ----------

TITLE = "Lakeshore curation lab"
ABOUT = "Test agent of a book chapter. Its context changes from step to step."
RESULTS, STARTED = f"{lab}.genie_answers", f"{lab}.genie_runs"
COLUMNS = ("experiment STRING, step STRING, run_id STRING, question_id STRING, template_id STRING, "
           "status STRING, assessment STRING, reasons STRING, sql STRING, text STRING, "
           "is_right BOOLEAN, used_decoy BOOLEAN")
RUN_COLUMNS = "experiment STRING, step STRING, agent STRING, run_id STRING, joins_added INT"
spark.sql(f"CREATE TABLE IF NOT EXISTS {RESULTS} ({COLUMNS})")
spark.sql(f"CREATE TABLE IF NOT EXISTS {STARTED} ({RUN_COLUMNS})")


def saved(table, name=EXPERIMENT):
    """The rows of an experiment as dictionaries."""
    rows = spark.sql(f"SELECT * FROM {table} WHERE experiment = '{name}'").collect()
    return [r if isinstance(r, dict) else r.asDict() for r in rows]


def judge(question, sql, genie_rows, schema):
    """Our verdict on one query of Genie: the same scorer as in every other chapter."""
    if not sql:
        return False
    try:
        rows = run_read_only(spark, sql.strip().rstrip("; \n"), schema)      # Genie may end with a semicolon
    except Exception:              # it may hold parameters: take the rows that Genie got, if any
        rows = genie_rows or []
    rows = [tuple(curation.plain(cell) for cell in row) for row in rows]
    return is_correct(question["truth"], rows, question["decimals"], question["is_ordered"])


def judge_again(name):
    """Copy the answers of an earlier experiment to this one with new verdicts. Its own rows stay as they are.

    The rows that Genie got are not saved. A query that does not run without them keeps its verdict."""
    by_question, rows = {q["question_id"]: q for q in questions}, []
    for r in saved(RESULTS, name):
        schema = documented if r["step"] not in ("names", "data") else bare
        right = r["is_right"] or judge(by_question[r["question_id"]], r["sql"], None, schema)
        rows.append(tuple({**r, "experiment": EXPERIMENT, "is_right": right}[c.split()[0]] for c in COLUMNS.split(", ")))
    spark.createDataFrame(rows, COLUMNS).write.mode("append").saveAsTable(RESULTS)


def start_step(step):
    """Send one configuration, check what was stored, start the benchmark."""
    config_text = curation.serialize(spaces[step])
    agent = genie_client.save_agent(w, TITLE, ABOUT, WAREHOUSE, config_text)
    stored = genie_client.read_agent(w, agent)
    changed, joins = curation.compare(spaces[step], stored)
    if changed:
        raise RuntimeError(f"step {step}, (sent, stored): {changed}")
    if joins:
        print(f"{step}: the platform added {joins} joins")
    run_id = genie_client.start_benchmark(w, agent, list(by_id))
    row = (EXPERIMENT, step, agent, run_id, joins)
    line = spark.createDataFrame([row], RUN_COLUMNS)
    line.write.mode("append").saveAsTable(STARTED)
    return agent, run_id


def started(step):
    """The run that an interrupted execution left behind, or None."""
    for r in saved(STARTED):
        if r["step"] == step:
            run = w.genie.genie_get_eval_run(r["agent"], r["run_id"])
            if genie_client.text_of(run.eval_run_status) not in genie_client.BROKEN:
                return r["agent"], r["run_id"]
    return None


def run_step(step):
    """Start the benchmark of a step or pick it up, wait, save one row per question."""
    agent, run_id = started(step) or start_step(step)
    status = genie_client.wait_for_benchmark(w, agent, run_id)
    if status != "DONE":
        raise RuntimeError(f"step {step}: {status}, nothing saved")
    results = genie_client.read_results(w, agent, run_id)
    if len(results) != len(by_id) or all(r["status"] == "EVALUATION_FAILED" for r in results):
        raise RuntimeError(f"step {step}: {len(results)} results, nothing saved. Look at run {run_id} "
                           "in the agent. After a repair, use another `experiment` name")
    schema, rows = documented if step not in ("names", "data") else bare, []
    for r in results:
        q = by_id[r["benchmark_id"]]
        rows.append((EXPERIMENT, step, run_id, q["question_id"], q["template_id"], r["status"],
                     r["assessment"], r["reasons"], r["sql"], r["text"],
                     judge(q, r["sql"], r["rows"], schema), uses_table(r["sql"], "sales_export")))
    spark.createDataFrame(rows, COLUMNS).write.mode("append").saveAsTable(RESULTS)
    print(f"{step:<12} {len(rows)} answers, run {run_id}")


if dbutils.widgets.get("judge_again") and not saved(RESULTS):
    judge_again(dbutils.widgets.get("judge_again"))
done = {r["step"] for r in saved(RESULTS)}
for step in [s for s in spaces if s not in done][:MAX_RUNS]:
    run_step(step)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Right answers after each step
# MAGIC
# MAGIC `disagree` counts the questions that we call right and the benchmark bad, or the reverse. Read those by
# MAGIC hand. `review` are the ones it leaves to a person. `failed` are the ones without an assessment: Genie gave
# MAGIC no answer, or the reference query did not run. Look which of the two before you blame Genie.

# COMMAND ----------

answers = saved(RESULTS)
per_step = []
for step in spaces:
    rows = [r for r in answers if r["step"] == step]
    if rows:
        per_step.append({
            "step": step, "questions": len(rows), "right": sum(r["is_right"] for r in rows),
            "good": sum(r["assessment"] == "GOOD" for r in rows),
            "review": sum(r["assessment"] == "NEEDS_REVIEW" for r in rows),
            "failed": sum(r["status"] == "EVALUATION_FAILED" for r in rows),
            "disagree": sum(r["assessment"] == ("BAD" if r["is_right"] else "GOOD") for r in rows),
            "no_sql": sum(r["sql"] is None for r in rows), "decoy": sum(r["used_decoy"] for r in rows)})
print(report.as_text(per_step))

# COMMAND ----------

# MAGIC %md
# MAGIC ## What each step changed
# MAGIC
# MAGIC `only_A` are the questions lost by going from A to B, `only_B` the questions gained.
# MAGIC
# MAGIC The first six lines are the tests of `HYPOTHESIS.md`. The others have no `p_holm`: nobody tests them.
# MAGIC The correction is for six tests from the first step on, also while some of them are still missing.
# MAGIC `text` against `text again` compares two runs of the same agent, so it shows how much changes when
# MAGIC nothing changes. The last two compare metric views with SQL expressions.

# COMMAND ----------

verdicts = [{"model": "genie", "arm": r["step"], "question_id": r["question_id"],
             "template_id": r["template_id"], "is_correct": r["is_right"]} for r in answers]
pairs = report.per_pair(verdicts, curation.TESTED + curation.LOOKED_AT)
tested = [p for p in pairs if (p["A"], p["B"]) in curation.TESTED]
missing = [1.0] * (len(curation.TESTED) - len(tested))
for line, p in zip(tested, measuring.holm([line["p"] for line in tested] + missing)):
    line["p_holm"] = round(p, 4)
print(report.as_text([{**p, "p_holm": p.get("p_holm", "")} for p in pairs],
                     ["A", "B", "questions", "only_A", "only_B", "difference", "low", "high", "p", "p_holm"]))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Read the failures
# MAGIC
# MAGIC The wrong answers of the last step that ran, with the reasons of the benchmark. Start here before you
# MAGIC write the next piece of context.

# COMMAND ----------

ran = [step for step in curation.STEPS if any(r["step"] == step for r in answers)]
wording = {q["question_id"]: q["question"] for q in questions}
for r in [r for r in answers if ran and r["step"] == ran[-1] and not r["is_right"]]:
    print(f"{r['question_id']} | {wording.get(r['question_id'])}\n  {r['assessment']}: {r['reasons']}")
    print(f"  {r['sql'] or r['text']}\n")

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"steps": per_step, "pairs": pairs}))
