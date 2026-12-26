"""Paired experiments whose answers are text, not SQL.

`experiment.py` asks one question per call and runs the SQL of the answer. Here one call carries a
sheet of several questions over one long context, and code compares each answer with a known truth.

A task is a dictionary:
    task_id     the sheet; the unit that statistics draw again
    questions   [{"question_id", "kind", "position", "truth"}], in the order they are asked
    prompts     {arm: messages}
"""

import hashlib
import json
import random
import re
from datetime import date, datetime, timezone
from itertools import product
from statistics import mean, median

from . import stats
from .models import ModelUnavailable

COLUMNS = ("experiment STRING, model STRING, arm STRING, task_id STRING, question_id STRING, kind STRING, "
           "position STRING, repetition INT, prompt_hash STRING, answer STRING, truth STRING, "
           "status STRING, is_correct BOOLEAN, reply STRING, questions_in_call INT, prompt_tokens INT, "
           "completion_tokens INT, seconds DOUBLE, attempts INT, answered_at TIMESTAMP")
NAMES = [c.split(" ")[0] for c in COLUMNS.split(", ")]


# ------------------------------------------------------------------------- reading an answer
def read_answers(reply):
    """{question number: answer} from lines such as `3 = 28`. A later line replaces an earlier one."""
    found = {}
    for line in reply.splitlines():
        match = re.match(r"\W*(\d{1,2})\W*?[=:.)]\s*(.+)", line)
        if match:
            found[int(match[1])] = match[2].strip(" *`.")
    return found


def is_right(truth, answer):
    """Compare by the type of the truth: a date, a number, or a name."""
    if answer is None:
        return False
    if isinstance(truth, date):
        return re.findall(r"\d{4}-\d{2}-\d{2}", answer) == [truth.isoformat()]
    if isinstance(truth, (int, float)):
        numbers = re.findall(r"-?\d+(?:\.\d+)?", answer.replace(",", ""))
        return len(numbers) == 1 and abs(float(numbers[0]) - truth) < 0.005
    return answer.strip().lower() == truth.lower()


def score(task, reply, max_tokens):
    """One row per question. `status`: answered, missing, or cut (the reply reached its limit)."""
    answers, rows = read_answers(reply["text"]), []
    was_cut = reply.get("finish_reason") == "length" or reply["completion_tokens"] >= max_tokens
    for number, question in enumerate(task["questions"], 1):
        answer = answers.get(number)
        status = "answered" if answer else "cut" if was_cut else "missing"
        rows.append({**question, "answer": answer, "status": status, "truth": str(question["truth"]),
                     "is_correct": is_right(question["truth"], answer)})
    return rows


# ---------------------------------------------------------------------------------- running
def hash_of(messages):
    """A short fingerprint of a prompt. If the prompt changes, old answers no longer count."""
    return hashlib.sha256(json.dumps(messages).encode()).hexdigest()[:12]


def plan(tasks, models, arms, repetitions=1, seed=1):
    """The order of the calls: every arm of one sheet, shuffled, before the next sheet starts."""
    rng, calls = random.Random(seed), []
    for repetition in range(1, repetitions + 1):
        for task in tasks:
            block = [(task, m, a, repetition) for m in models for a in arms]
            calls += rng.sample(block, k=len(block))
    return calls


def tokens_spent(spark, table, prefix):
    """Tokens of every saved call of the experiments whose name starts with `prefix`."""
    row = spark.sql(f"SELECT SUM((prompt_tokens + completion_tokens) / questions_in_call) FROM {table} "
                    f"WHERE startswith(experiment, '{prefix}')").collect()[0]
    return round(row[0] or 0)


def run(spark, table, name, tasks, models, arms, repetitions=1, max_calls=None, token_budget=None,
        budget_prefix=None, max_tokens=8000, chars_per_token=4.0, save_every=5):
    """Ask what is still missing, score it, save it. Returns the number of new calls.

    It stops cleanly at the daily limit, at `max_calls`, and before a call that could take the
    experiments whose name starts with `budget_prefix` over `token_budget`. Run it again to continue."""
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({COLUMNS})")
    done = {tuple(r) for r in spark.sql(
        f"SELECT DISTINCT model, arm, task_id, repetition, prompt_hash FROM {table} "
        f"WHERE experiment = '{name}'").collect()}
    spent = tokens_spent(spark, table, budget_prefix or name)
    waiting, calls = [], 0

    def save():
        nonlocal waiting
        if waiting:
            spark.createDataFrame(waiting, COLUMNS).write.mode("append").saveAsTable(table)
            waiting = []

    try:
        for task, model, arm, repetition in plan(tasks, models, arms, repetitions):
            messages = task["prompts"][arm]
            if (model, arm, task["task_id"], repetition, hash_of(messages)) in done:
                continue
            if max_calls is not None and calls >= max_calls:
                break
            size = sum(len(m["content"]) for m in messages) / chars_per_token + max_tokens
            if token_budget is not None and spent + size > token_budget:
                print(f"Stopped: {spent:,} tokens spent, the next call could pass {token_budget:,}.")
                break
            reply = models[model].ask(messages, max_tokens=max_tokens)
            calls, spent = calls + 1, spent + reply["prompt_tokens"] + reply["completion_tokens"]
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            for row in score(task, reply, max_tokens):
                row = {**row, **reply, "experiment": name, "model": model, "arm": arm,
                       "task_id": task["task_id"], "repetition": repetition, "reply": reply["text"],
                       "prompt_hash": hash_of(messages), "questions_in_call": len(task["questions"]),
                       "answered_at": now}
                waiting.append(tuple(row[c] for c in NAMES))
            if calls % save_every == 0:
                save()
    except ModelUnavailable as error:
        print(f"Stopped: {error}\nRun this cell again later: it continues where it stopped.")
    finally:
        save()
    return calls


# -------------------------------------------------------------------------------- analysis
def group(rows, *keys):
    """{values of the keys: rows}."""
    groups = {}
    for row in rows:
        groups.setdefault(tuple(row[k] for k in keys), []).append(row)
    return groups


def per_arm(rows, *keys):
    """One line per arm (or per any other `keys`), with accuracy in percent and the cost of a call."""
    table = []
    for values, members in sorted(group(rows, *(keys or ("model", "arm"))).items()):
        table.append({**dict(zip(keys or ("model", "arm"), values)), "answers": len(members),
                      "accuracy": round(100 * mean(r["is_correct"] for r in members), 1),
                      "missing": sum(r["status"] == "missing" for r in members),
                      "cut": sum(r["status"] == "cut" for r in members),
                      "prompt_tokens": round(mean(r["prompt_tokens"] for r in members)),
                      "completion_tokens": round(mean(r["completion_tokens"] for r in members)),
                      "median_seconds": round(median(r["seconds"] for r in members), 1)})
    return table


def sign_flip(differences, clusters, draws=20000, seed=1):
    """Two-sided p-value for "A and B are equally good", valid when questions come in clusters.

    If the arms are equal, each cluster's total could as well have had the other sign. Count how often
    random signs give a total as far from zero as the real one. Up to 14 clusters, try all signs."""
    totals = {}
    for d, c in zip(differences, clusters):
        totals[c] = totals.get(c, 0.0) + float(d)
    totals = list(totals.values())
    real = abs(sum(totals)) - 1e-9
    if len(totals) <= 14:
        flips = [abs(sum(s * t for s, t in zip(signs, totals)))
                 for signs in product((1, -1), repeat=len(totals))]
        return sum(f >= real for f in flips) / len(flips)
    rng, hits = random.Random(seed), 0
    for _ in range(draws):
        bits = rng.getrandbits(len(totals))
        hits += abs(sum(t if bits >> i & 1 else -t for i, t in enumerate(totals))) >= real
    return (hits + 1) / (draws + 1)


def compare(rows, contrasts, score="is_correct", cluster="task_id"):
    """One line per contrast (A, B): the mean of B - A over the questions both arms answered.

    `changed` is the share of questions with another score, `sd` the spread of the differences."""
    scores, cluster_of, table = {}, {}, []
    for (arm, question), members in group(rows, "arm", "question_id").items():
        scores.setdefault(arm, {})[question] = mean(float(r[score]) for r in members)
        cluster_of[question] = members[0][cluster]
    for a, b in contrasts:
        shared = sorted(set(scores.get(a, {})) & set(scores.get(b, {})))
        clusters = [cluster_of[q] for q in shared]
        if len(set(clusters)) < 2:
            continue
        x, y = [scores[a][q] for q in shared], [scores[b][q] for q in shared]
        differences = [q - p for p, q in zip(x, y)]
        centre, low, high = stats.cluster_bootstrap(x, y, clusters)
        spread = (sum((d - centre) ** 2 for d in differences) / (len(shared) - 1)) ** 0.5
        table.append({"A": a, "B": b, "questions": len(shared), "clusters": len(set(clusters)),
                      "mean_A": mean(x), "mean_B": mean(y), "difference": centre, "low": low, "high": high,
                      "p": sign_flip(differences, clusters),
                      "changed": mean(abs(d) > 1e-9 for d in differences), "sd": spread,
                      "design_effect": stats.design_effect(x, y, clusters)})
    return table


def holm(table, primary):
    """Add `p_holm` to the lines whose (A, B) is in `primary`: p corrected for several tests."""
    lines, highest = sorted((t for t in table if (t["A"], t["B"]) in primary), key=lambda t: t["p"]), 0.0
    for rank, line in enumerate(lines):
        highest = max(highest, min(1.0, line["p"] * (len(primary) - rank)))
        line["p_holm"] = highest
    return table


def rounded(table, digits=3):
    """The same lines with fewer decimals, for display."""
    return [{k: round(v, digits) if isinstance(v, float) else v for k, v in line.items()} for line in table]
