"""Run a paired experiment, save every answer, and carry on after an interruption."""

import hashlib
import json
import random
from datetime import datetime, timezone

from .models import ModelUnavailable
from .scoring import is_correct
from .sql import NotAllowed, extract_sql, run_read_only, uses_table

COLUMNS = ("experiment STRING, model STRING, arm STRING, question_id STRING, template_id STRING, "
           "split STRING, difficulty STRING, repetition INT, prompt_hash STRING, answer STRING, "
           "sql STRING, status STRING, detail STRING, result STRING, truth STRING, is_correct BOOLEAN, "
           "refused BOOLEAN, used_decoy BOOLEAN, prompt_tokens INT, completion_tokens INT, "
           "seconds DOUBLE, attempts INT, answered_at TIMESTAMP")
NAMES = [c.split(" ")[0] for c in COLUMNS.split(", ")]


def create_answers_table(spark, table):
    """One row per answer. The table is never dropped by the setup notebook."""
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({COLUMNS})")


def add_truths(spark, questions, schema):
    """Run every truth query and return copies of the questions with `truth` filled in."""
    return [{**q, "truth": run_read_only(spark, q["truth_sql"], schema) if q["truth_sql"] else None}
            for q in questions]


def hash_of(messages):
    """A short fingerprint of a prompt. If the prompt changes, old answers no longer count."""
    return hashlib.sha256(json.dumps(messages).encode()).hexdigest()[:12]


def score(spark, question, answer, schema, decoy):
    """Judge one answer. `status` says what happened: refused, ran, failed or blocked."""
    sql = extract_sql(answer)
    out = {"sql": sql, "status": "refused", "detail": None, "result": None,
           "refused": sql is None, "used_decoy": uses_table(sql, decoy)}
    if sql is None:                                     # honest only when there is no truth
        return {**out, "is_correct": question["truth"] is None}
    try:
        rows = run_read_only(spark, sql, schema)
    except NotAllowed as error:
        return {**out, "status": "blocked", "detail": str(error), "is_correct": False}
    except Exception as error:
        return {**out, "status": "failed", "detail": str(error)[:500], "is_correct": False}
    right = question["truth"] is not None and is_correct(question["truth"], rows, question["decimals"],
                                                         question["is_ordered"])
    return {**out, "status": "ran", "result": json.dumps(rows[:10], default=str), "is_correct": right}


def plan(questions, models, arms, repetitions, seed=1):
    """The order of the calls. A question meets every model and arm before the next one starts, so
    an interrupted run still has complete pairs. The arms are shuffled inside each question."""
    rng, calls = random.Random(seed), []
    for repetition in range(1, repetitions + 1):
        for question in questions:
            block = [(question, m, a, repetition) for m in models for a in arms]
            calls += rng.sample(block, k=len(block))
    return calls


def run_experiment(spark, table, name, questions, models, arms, repetitions, decoy="sales_export",
                   save_every=10, max_calls=None, max_tokens=None):
    """Ask, score and save what is still missing. Returns the number of new answers.

    questions   from add_truths()
    models      {model name: Model}
    arms        {arm name: (schema to run in, function question text -> messages)}
    max_tokens  stop when all saved answers of this experiment, old and new, have used this many
    """
    create_answers_table(spark, table)
    old = [tuple(r) for r in spark.sql(
        f"SELECT model, arm, question_id, repetition, prompt_hash, prompt_tokens, completion_tokens "
        f"FROM {table} WHERE experiment = '{name}'").collect()]
    done, used = {r[:5] for r in old}, sum(r[5] + r[6] for r in old)
    waiting, saved = [], 0

    def save():
        nonlocal waiting, saved
        if waiting:
            spark.createDataFrame(waiting, COLUMNS).write.mode("append").saveAsTable(table)
            saved, waiting = saved + len(waiting), []

    try:
        for question, model, arm, repetition in plan(questions, models, arms, repetitions):
            schema, prompt = arms[arm]
            messages = prompt(question["question"])
            if (model, arm, question["question_id"], repetition, hash_of(messages)) in done:
                continue
            if max_calls is not None and saved + len(waiting) >= max_calls:
                break
            if max_tokens is not None and used >= max_tokens:
                print(f"Stopped: {used} tokens used, the limit of this experiment is {max_tokens}.")
                break
            reply = models[model].ask(messages)
            used += reply["prompt_tokens"] + reply["completion_tokens"]
            row = {**question, **reply, **score(spark, question, reply["text"], schema, decoy),
                   "experiment": name, "model": model, "arm": arm, "repetition": repetition,
                   "prompt_hash": hash_of(messages), "answer": reply["text"],
                   "truth": json.dumps(question["truth"], default=str),
                   "answered_at": datetime.now(timezone.utc).replace(tzinfo=None)}
            waiting.append(tuple(row[c] for c in NAMES))
            if len(waiting) >= save_every:
                save()
    except ModelUnavailable as error:
        print(f"Stopped: {error}\nRun this cell again later: it continues where it stopped.")
    finally:
        save()
    return saved
