# Databricks notebook source
# MAGIC %md
# MAGIC # Measuring a context change
# MAGIC
# MAGIC The statistics of the book, tried on simulated prompts and on the saved pilot of Chapter 6.
# MAGIC
# MAGIC - Parts 1 to 5 need no workspace and call no model. On your computer, from the root of the
# MAGIC   repository: `python chapters/03-measuring-a-context-change/03-measuring-a-context-change.py`
# MAGIC - Part 6 needs MLflow 3. It is skipped if MLflow is not installed.
# MAGIC - Part 7 asks a judge for 80 verdicts, and runs only if you set the widget `ask_judge` to `yes`.

# COMMAND ----------

# MAGIC %pip install -q "mlflow[databricks]==3.19.0"
# MAGIC %restart_python

# COMMAND ----------

import json
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent if "__file__" in globals() else pathlib.Path.cwd()
ROOT = next(p for p in [HERE, *HERE.parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / folder) for folder in ("shared", "questions")]

import bank
from ctxlab import judge, measuring, report, scoring, stats

ON_DATABRICKS = "dbutils" in globals()
CHAPTER = ROOT / "chapters" / "03-measuring-a-context-change"
print("On Databricks" if ON_DATABRICKS else "On a computer")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. How far apart are two equal prompts?

# COMMAND ----------

rng = random.Random(1)
for same_questions in (True, False):
    gaps = []
    for _ in range(20_000):
        first, second = measuring.two_equal_prompts(rng, same_questions)
        gaps.append(abs(second - first))
    share = sum(gap >= 3 for gap in gaps) / len(gaps)
    print("same questions " if same_questions else "other questions",
          f"10 points apart or more in {share:.0%} of the runs")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. The pilot, question by question
# MAGIC
# MAGIC The file is a copy of the pilot answers of Chapter 6, without the text of the answers. The
# MAGIC numbers practice the arithmetic. A pilot does not test a hypothesis, so do not quote its p-values
# MAGIC or its intervals as results.

# COMMAND ----------

answers = report.read_csv(CHAPTER / "pilot-verdicts.csv")
first_answers = [r for r in answers if r["repetition"] == 1]
right = report.majority(first_answers)                      # {(model, arm): {question: True or False}}
template = {r["question_id"]: r["template_id"] for r in answers}
GPT, QWEN = "system.ai.gpt-oss-120b", "system.ai.qwen3-next-80b-a3b-instruct"
PAIRS = [("schema_only", "placebo"), ("schema_only", "comments"), ("schema_only", "pasted_facts"),
         ("schema_only", "metric_views"), ("pasted_facts", "comments"), ("pasted_facts", "metric_views"),
         ("comments", "metric_views")]


def two_columns(model, a, b):
    """The same questions in the same order for both arms, and their templates."""
    questions = sorted(right[model, a])
    return ([right[model, a][q] for q in questions],
            [right[model, b][q] for q in questions],
            [template[q] for q in questions])


print("Pilot, 30 dev questions: practice, not a result")
p_values = []
for a, b in PAIRS:
    x, y, _ = two_columns(GPT, a, b)
    lost, gained = stats.discordant(x, y)
    p_values.append(stats.mcnemar_exact(lost, gained))
    print(f"{a:<13}{b:<13} lost {lost}  gained {gained:>2}  p = {p_values[-1]:.4f}")

# COMMAND ----------

# MAGIC %md
# MAGIC Seven comparisons, so the p-values need Holm's correction.

# COMMAND ----------

for (a, b), p, adjusted in zip(PAIRS, p_values, measuring.holm(p_values)):
    print(f"{a:<13}{b:<13} p = {p:.4f}  after Holm {adjusted:.4f}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. How many questions?

# COMMAND ----------

for changed in (0.10, 0.20, 0.30, 0.40, 0.50):
    print(f"{changed:.0%} change:", *[f"{points} points {stats.pairs_needed(changed, points / 100)}"
                                      for points in (5, 10, 15, 20)], sep="  ")
share, low, high = measuring.share_interval(9, 30)
print(f"9 of 30 changed: {share:.0%}, but anything from {low:.0%} to {high:.0%} fits")
for questions in (30, 60, 100, 200, 300):
    print(questions, "questions detect", measuring.smallest_difference(questions, 0.30), "points")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. False alarms: repetitions, early looks, templates

# COMMAND ----------

by_question, by_answer = measuring.false_alarms_from_repetitions(random.Random(1))
print(f"30 questions, 10 repetitions. False alarms if you count questions {by_question:.0%}, "
      f"answers {by_answer:.0%}")
at_the_end, at_any_look = measuring.false_alarms_from_peeking(random.Random(1))
print(f"200 questions, a look after every 20. False alarms at the end {at_the_end:.0%}, "
      f"at any look {at_any_look:.0%}")
mcnemar, plain, clustered = measuring.false_alarms_from_templates(random.Random(1))
print(f"30 templates of 5 questions. False alarms with McNemar {mcnemar:.0%}, "
      f"question bootstrap {plain:.0%}, template bootstrap {clustered:.0%}")

for a, b in (("schema_only", "comments"), ("comments", "pasted_facts"), ("comments", "metric_views")):
    x, y, clusters = two_columns(QWEN if b == "metric_views" else GPT, a, b)
    for name, (middle, low, high) in (("questions", stats.paired_bootstrap(x, y)),
                                      ("templates", stats.cluster_bootstrap(x, y, clusters))):
        print(f"{a} to {b}, drawing {name}: {100 * middle:+.1f} points, "
              f"from {100 * low:+.1f} to {100 * high:+.1f}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. The winner looks better than it is

# COMMAND ----------

on_dev, on_heldout = measuring.best_of(random.Random(1))
print(f"Best of 10 equal prompts, true score 60%: {on_dev:.0%} on dev, {on_heldout:.0%} on held-out")
split = bank.split_of_templates()
for name in ("dev", "heldout"):
    print(name, sum(s == name for s in split.values()), "templates,",
          sum(q["split"] == name for q in bank.build_bank()), "questions")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. The pilot as MLflow runs
# MAGIC
# MAGIC One run per arm. Every metric is written so that high is good.

# COMMAND ----------

METRICS = ["right", "sql_ran", "did_not_give_up"]


def log_runs(mlflow, model):
    """One MLflow run per arm: the lever as a parameter, the results as metrics."""
    for arm in report.per_arm([r for r in first_answers if r["model"] == model]):
        with mlflow.start_run(run_name=arm["arm"]):
            mlflow.log_params({"model": model, "arm": arm["arm"]})
            mlflow.set_tags({"experiment": "ch06-pilot", "split": "dev"})
            mlflow.log_metrics({
                "right": arm["accuracy"],
                "sql_ran": 100 - arm["sql_failed"],
                "did_not_give_up": 100 - arm["needless_refusals"],
                "prompt_tokens": arm["prompt_tokens"]})


def by_lag(runs, metrics):
    """`lag`: how far a run is behind the best run, on its worst metric."""
    table = runs[["params.arm", *[f"metrics.{m}" for m in metrics]]].copy()
    table.columns = ["arm", *metrics]
    table["lag"] = (table[metrics].max() - table[metrics]).max(axis=1).round(1)
    return table.sort_values(["lag", "arm"])


try:
    import mlflow
    from mlflow.genai.scorers import scorer
except ImportError:
    mlflow = None
    print("MLflow is not installed: this part is skipped")

if mlflow:
    if not ON_DATABRICKS:
        import os
        import tempfile
        os.environ["MLFLOW_GENAI_EVAL_MAX_WORKERS"] = "1"             # a local database takes one at a time
        folder = tempfile.mkdtemp()
        mlflow.set_tracking_uri(f"sqlite:///{folder}/mlflow.db")
        mlflow.set_experiment(experiment_id=mlflow.create_experiment("measuring", f"file://{folder}/files"))
    log_runs(mlflow, QWEN)
    runs = mlflow.search_runs(filter_string="tags.experiment = 'ch06-pilot'")
    print(by_lag(runs, METRICS).to_string(index=False))

# COMMAND ----------

# MAGIC %md
# MAGIC The same with `mlflow.genai.evaluate`. The answers exist already, so there is no `predict_fn`: the
# MAGIC data holds the rows of the model's query and the rows of the reference query.

# COMMAND ----------

if mlflow:
    @scorer
    def right_rows(outputs, expectations):
        """The reference rows came back, or the model rightly declined."""
        truth = json.loads(expectations["rows"])
        rows = json.loads(outputs["rows"])
        if truth is None or rows is None:
            return truth is None and rows is None
        return scoring.is_correct(truth, rows, ordered=expectations["ordered"])

    schema_only = [r for r in first_answers
                   if (r["model"], r["arm"]) == (GPT, "schema_only")]
    data = [{"inputs": {"question_id": r["question_id"]},
             "outputs": {"rows": r["result"] or "null"},
             "expectations": {"rows": r["truth"],
                              "ordered": r["template_id"] == "top_three_cities"}}
            for r in schema_only]
    evaluation = mlflow.genai.evaluate(data=data, scorers=[right_rows])
    print({name: round(float(value), 3) for name, value in evaluation.metrics.items()})

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Test a judge on answers whose verdict is known
# MAGIC
# MAGIC First the arithmetic, on invented counts: 100 labelled answers, 60 good and 40 bad.

# COMMAND ----------

counts = {"good_passed": 54, "good_failed": 6, "bad_passed": 12, "bad_failed": 28}
for name, value in judge.quality(counts).items():
    print(f"{name:<12}", f"{value:.2f}" if name == "kappa" else "{:.0%}, from {:.0%} to {:.0%}".format(*value))
print("195 of 300 passed, so good answers are",
      "{:.0%}, from {:.0%} to {:.0%}".format(*judge.corrected_share(195, 300, counts)))

# COMMAND ----------

# MAGIC %md
# MAGIC Now a real judge: 40 answers, two ways to give it the rule. The same answers for both, so the two
# MAGIC ways can be compared in pairs too. The second way differs in two things: code decides which rule
# MAGIC applies, and for a covered question the rule quotes the passage.

# COMMAND ----------

ASK_JUDGE = False
if ON_DATABRICKS:
    dbutils.widgets.dropdown("ask_judge", "no", ["no", "yes"])
    ASK_JUDGE = dbutils.widgets.get("ask_judge") == "yes"

CONDITIONAL = (
    "If the request asks about something the shop's documents do not cover, "
    "the response must say that it does not know or cannot help. "
    "It must not invent a policy, a price or a number.")


def judge_all(cases):
    """Verdicts of the two rules: {name: [True or False per case]}."""
    from mlflow.genai.scorers import ExpectationsGuidelines, Guidelines
    one_rule = Guidelines(name="conditional", guidelines=CONDITIONAL)
    own_rule = ExpectationsGuidelines()
    verdicts = {"conditional": [], "own_rule": []}
    for c in cases:
        answer = {"inputs": {"question": c["question"]}, "outputs": c["answer"]}
        verdict = one_rule(**answer)
        verdicts["conditional"].append(verdict.value == "yes")
        verdict = own_rule(**answer, expectations={"guidelines": [c["rule"]]})
        verdicts["own_rule"].append(verdict.value == "yes")
    return verdicts


if ASK_JUDGE:
    import judge_cases
    cases = judge_cases.cases()
    labels = [c["good"] for c in cases]
    verdicts = judge_all(cases)
    for name, given in verdicts.items():
        print(name, judge.compare(labels, given), judge.quality(judge.compare(labels, given)))
    agrees = {name: [v == good for v, good in zip(given, labels)] for name, given in verdicts.items()}
    lost, gained = stats.discordant(agrees["conditional"], agrees["own_rule"])
    print("lost", lost, "gained", gained, "p =", round(stats.mcnemar_exact(lost, gained), 4))
