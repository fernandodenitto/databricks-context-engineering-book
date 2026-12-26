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

import requests

from . import stats
from .models import ModelUnavailable

COLUMNS = ("experiment STRING, model STRING, arm STRING, task_id STRING, question_id STRING, kind STRING, "
           "position STRING, repetition INT, prompt_hash STRING, answer STRING, truth STRING, "
           "status STRING, is_correct BOOLEAN, reply STRING, questions_in_call INT, prompt_tokens INT, "
           "completion_tokens INT, seconds DOUBLE, attempts INT, answered_at TIMESTAMP, "
           "max_tokens INT, options STRING, finish_reason STRING, reasoning_tokens INT, cached_tokens INT, "
           "lost_tokens INT")
NAMES = [c.split(" ")[0] for c in COLUMNS.split(", ")]


# ------------------------------------------------------------------------- reading an answer
# Models write typographic dashes and spaces, for example U+2011 inside a date. They mean the plain ones.
PLAIN = {**dict.fromkeys(range(0x2010, 0x2016), "-"), 0x2212: "-", 0xA0: " ", 0x2007: " ", 0x2009: " ", 0x202F: " "}


def read_answers(reply):
    """{question number: answer} from lines such as `3 = 28`, `Q3: 28` or `| 3 | 28 |`. A later line
    replaces an earlier one."""
    found = {}
    for line in reply.translate(PLAIN).splitlines():
        match = re.match(r"\W*(?:(?:question|q)\W*)?(\d{1,2})\W*?[=:.)|]\s*(.+)", line, re.IGNORECASE)
        if match:
            found[int(match[1])] = match[2].strip(" *`.|=")
    return found


def dates_in(text):
    """Every date in a text: 2025-06-16, 16 June 2025 or June 16, 2025."""
    found = re.findall(r"\d{4}-\d{2}-\d{2}", text)
    written = re.findall(r"(\d{1,2}) ([A-Za-z]+),? (\d{4})", text)
    written += [(d, m, y) for m, d, y in re.findall(r"([A-Za-z]+) (\d{1,2}),? (\d{4})", text)]
    for parts in written:
        try:
            found.append(datetime.strptime(" ".join(parts), "%d %B %Y").date().isoformat())
        except ValueError:                                     # not the name of a month
            continue
    return found


def is_right(truth, answer):
    """Compare by the type of the truth: a date, a number, or a name. The form may vary, the value may not:
    a remark in brackets at the end is dropped, and of `29 + 14 = 43` the result counts."""
    if answer is None:
        return False
    answer = re.sub(r"\s*\((?![^)]*\bor\b)[^)]*\)\W*$", "", answer.translate(PLAIN))
    if isinstance(truth, date):
        return dates_in(answer.split("=")[-1]) == [truth.isoformat()]
    if isinstance(truth, (int, float)):
        numbers = re.findall(r"-?\d+(?:\.\d+)?", answer.split("=")[-1].replace(",", ""))
        return len(numbers) == 1 and abs(float(numbers[0]) - truth) < 0.005
    same = lambda name: " ".join(name.lower().replace("&", " and ").split())                    # noqa: E731
    return same(answer) == same(truth)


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
    """Tokens of every saved call of the experiments whose name starts with `prefix`, with the estimate
    for calls that timed out."""
    row = spark.sql(f"SELECT SUM((prompt_tokens + completion_tokens + COALESCE(lost_tokens, 0)) / questions_in_call) "
                    f"FROM {table} WHERE startswith(experiment, '{prefix}')").collect()[0]
    return round(row[0] or 0)


def create_table(spark, table):
    """The table of answers. One made by an older version gets the new columns, empty for the old rows."""
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({COLUMNS})")
    present = {row[0] for row in spark.sql(f"DESCRIBE TABLE {table}").collect()}
    for column in COLUMNS.split(", "):
        if column.split(" ")[0] not in present:
            spark.sql(f"ALTER TABLE {table} ADD COLUMN {column}")


class TimeoutGuard:
    """Send requests, but give up at the second timeout in a row: a lost attempt may still cost tokens.

        guard = TimeoutGuard()
        model = Model(name, post=guard)              and pass `guard` to run()"""

    def __init__(self, post=requests.post):
        self.post, self.in_a_row, self.lost = post, 0, 0

    def __call__(self, url, **request):
        try:
            reply = self.post(url, **request)
        except requests.Timeout:
            self.in_a_row, self.lost = self.in_a_row + 1, self.lost + 1
            if self.in_a_row < 2:
                raise                                          # the model sends it once more
            self.in_a_row = 0
            raise ModelUnavailable("two timeouts in a row")
        self.in_a_row = 0
        return reply

    def take_lost(self):
        """How many attempts timed out since the last look."""
        lost, self.lost = self.lost, 0
        return lost


def run(spark, table, name, tasks, models, arms, repetitions=1, max_calls=None, token_budget=None,
        budget_prefix=None, max_tokens=8000, chars_per_token=4.0, save_every=5, options=None, whole_tasks=False,
        guard=None):
    """Ask what is still missing, score it, save it. Returns the number of new calls.

    It stops cleanly at the daily limit, at `max_calls`, and before a call that could take the experiments
    whose name starts with `budget_prefix` over `token_budget`. With `whole_tasks` it stops before a task
    whose missing calls could do that, so no task is left half done. Run it again to continue.

    `options` go to the model with every call. An answer is used again only if the prompt, `max_tokens` and
    the options are the same. With a `guard`, timed-out attempts are counted at their largest size."""
    options = options or {}
    settings = json.dumps(options, sort_keys=True)
    create_table(spark, table)
    done = {tuple(r) for r in spark.sql(
        f"SELECT DISTINCT model, arm, task_id, repetition, prompt_hash, max_tokens, options FROM {table} "
        f"WHERE experiment = '{name}' AND status <> 'timeout'").collect()}
    spent = tokens_spent(spark, table, budget_prefix or name)
    waiting, calls = [], 0

    def is_done(task, model, arm, repetition):
        return (model, arm, task["task_id"], repetition, hash_of(task["prompts"][arm]), max_tokens, settings) in done

    def largest(task, arm):
        return sum(len(m["content"]) for m in task["prompts"][arm]) / chars_per_token + max_tokens

    def save():
        nonlocal waiting
        if waiting:
            spark.createDataFrame(waiting, COLUMNS).write.mode("append").saveAsTable(table)
            waiting = []

    todo, started = [c for c in plan(tasks, models, arms, repetitions) if not is_done(*c)], None
    try:
        for task, model, arm, repetition in todo:
            if max_calls is not None and calls >= max_calls:
                break
            size, block = largest(task, arm), (task["task_id"], repetition)
            if whole_tasks:
                if block != started:
                    needed = sum(largest(t, a) for t, _, a, r in todo if (t["task_id"], r) == block)
                started = block
            else:
                needed = size
            if token_budget is not None and spent + needed > token_budget:
                print(f"Stopped: {spent:,} tokens spent, the next {'task' if whole_tasks else 'call'} could pass "
                      f"{token_budget:,}.")
                break
            messages = task["prompts"][arm]
            common = {"experiment": name, "model": model, "arm": arm, "task_id": task["task_id"],
                      "repetition": repetition, "prompt_hash": hash_of(messages), "max_tokens": max_tokens,
                      "options": settings, "answered_at": datetime.now(timezone.utc).replace(tzinfo=None)}
            try:
                reply = models[model].ask(messages, max_tokens=max_tokens, **options)
            except ModelUnavailable:
                lost = round(size * guard.take_lost()) if guard else 0
                if lost:                                       # one row, so that the budget knows
                    row = {**common, "question_id": "none", "status": "timeout", "questions_in_call": 1,
                           "prompt_tokens": 0, "completion_tokens": 0, "lost_tokens": lost}
                    waiting.append(tuple(row.get(c) for c in NAMES))
                raise
            lost = round(size * guard.take_lost()) if guard else 0
            needed -= size
            calls, spent = calls + 1, spent + reply["prompt_tokens"] + reply["completion_tokens"] + lost
            for row in score(task, reply, max_tokens):
                row = {**row, **reply, **common, "reply": reply["text"], "questions_in_call": len(task["questions"]),
                       "lost_tokens": lost}
                waiting.append(tuple(row.get(c) for c in NAMES))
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


def quoted(text):
    """`text` as a string literal of Databricks SQL. A backslash and an apostrophe need a backslash before them."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def read(spark, table, name, max_tokens, options=None):
    """The answers of one experiment that were asked with this limit and these options, as dictionaries."""
    settings = json.dumps(options or {}, sort_keys=True)
    return [r.asDict() for r in spark.sql(
        f"SELECT * FROM {table} WHERE experiment = {quoted(name)} AND status <> 'timeout' "
        f"AND max_tokens = {max_tokens} AND options = {quoted(settings)}").collect()]


def complete_tasks(rows, arms):
    """The rows of the tasks that have an answer in every one of `arms`. A call that timed out is no answer."""
    rows, seen = [r for r in rows if r.get("status") != "timeout"], {}
    for r in rows:
        seen.setdefault((r["model"], r["task_id"]), set()).add(r["arm"])
    return [r for r in rows if set(arms) <= seen[r["model"], r["task_id"]]]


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
