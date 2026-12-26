"""Experiments about the first tool a model chooses. No tool runs.

One call is one request with one set of tools. Code compares the name in the first tool call with the name
of the right tool. The statistics are those of `text_experiment.py`.

A task is a dictionary:
    question_id   the request
    task_id       its right tool; the unit that statistics draw again
    family        the group of siblings
    messages      the same in every arm
    argument      the value the tool call should carry
    arms          {arm: {"tools": specs, "right": name, "siblings": names}}
"""

import hashlib
import json
from datetime import datetime, timezone
from statistics import mean

from . import text_experiment
from .models import ModelUnavailable

COLUMNS = ("experiment STRING, model STRING, arm STRING, task_id STRING, question_id STRING, family STRING, "
           "request_hash STRING, tools_shown INT, right_tool STRING, right_is_shown BOOLEAN, called STRING, "
           "calls INT, outcome STRING, is_correct BOOLEAN, argument_ok BOOLEAN, reply STRING, "
           "prompt_tokens INT, completion_tokens INT, seconds DOUBLE, attempts INT, answered_at TIMESTAMP")
NAMES = [c.split(" ")[0] for c in COLUMNS.split(", ")]
OUTCOMES = ("right", "sibling", "other", "unknown", "none", "cut")


def score(task, arm, reply):
    """Judge the first tool call.

    right      the right tool
    sibling    a tool of the same family
    other      any other tool of the list
    unknown    a name that is not in the list
    none       no tool call, but text
    cut        no tool call, because the reply reached its limit
    """
    shown = task["arms"][arm]
    names = [t["function"]["name"] for t in shown["tools"]]
    calls = reply["tool_calls"]
    called = calls[0]["function"]["name"] if calls else None
    if called is None:
        outcome = "cut" if reply.get("finish_reason") == "length" else "none"
    elif called not in names:
        outcome = "unknown"
    else:
        outcome = ("right" if called == shown["right"] else
                   "sibling" if called in shown["siblings"] else "other")
    return {"called": called, "calls": len(calls), "outcome": outcome, "is_correct": outcome == "right",
            "argument_ok": bool(calls) and has_argument(calls[0], task["argument"]),
            "right_is_shown": shown["right"] in names, "tools_shown": len(names)}


def has_argument(call, expected):
    """Whether one of the arguments is the expected value, whatever the case."""
    try:
        values = json.loads(call["function"].get("arguments") or "{}").values()
    except (json.JSONDecodeError, AttributeError):
        return False
    return any(str(v).strip().lower() == expected.lower() for v in values)


def hash_of(messages, tools):
    """A fingerprint of the whole request. If a description changes, old answers no longer count."""
    return hashlib.sha256(json.dumps([messages, tools]).encode()).hexdigest()[:12]


def estimate(messages, tools):
    """Prompt tokens, from the number of characters."""
    return (sum(len(m["content"]) for m in messages) + len(json.dumps(tools))) // 4


def tokens_spent(spark, table, prefix):
    """Tokens of every saved call of the experiments whose name starts with `prefix`."""
    row = spark.sql(f"SELECT SUM(prompt_tokens + completion_tokens) FROM {table} "
                    f"WHERE startswith(experiment, '{prefix}')").collect()[0]
    return int(row[0] or 0)


def run(spark, table, name, tasks, model, arms, max_calls=None, token_budget=None, budget_prefix=None,
        max_tokens=1500, save_every=10):
    """Ask what is still missing, score it, save it. Returns the number of new calls.

    It stops cleanly at the daily limit, at `max_calls`, and before a call that could take the experiments
    whose name starts with `budget_prefix` over `token_budget`. Run it again to continue."""
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({COLUMNS})")
    done = {tuple(r) for r in spark.sql(
        f"SELECT arm, question_id, request_hash FROM {table} "
        f"WHERE experiment = '{name}' AND model = '{model.name}'").collect()}
    spent, waiting, calls = tokens_spent(spark, table, budget_prefix or name), [], 0

    def save():
        nonlocal waiting
        if waiting:
            spark.createDataFrame(waiting, COLUMNS).write.mode("append").saveAsTable(table)
            waiting = []

    try:
        by_id = {t["question_id"]: t for t in tasks}
        order = text_experiment.plan([{"task_id": q} for q in by_id], [model.name], arms)
        for cell, _, arm, _ in order:                      # all arms of one request, then the next request
            task = by_id[cell["task_id"]]
            messages, tools = task["messages"], task["arms"][arm]["tools"]
            fingerprint = hash_of(messages, tools)
            if (arm, task["question_id"], fingerprint) in done:
                continue
            if max_calls is not None and calls >= max_calls:
                break
            if token_budget is not None and spent + estimate(messages, tools) + max_tokens > token_budget:
                print(f"Stopped: {spent:,} tokens spent, the next call could pass {token_budget:,}.")
                break
            reply = model.ask(messages, max_tokens=max_tokens, tools=tools)
            calls, spent = calls + 1, spent + reply["prompt_tokens"] + reply["completion_tokens"]
            row = {**reply, **score(task, arm, reply), "experiment": name, "model": model.name, "arm": arm,
                   "task_id": task["task_id"], "question_id": task["question_id"], "family": task["family"],
                   "request_hash": fingerprint, "right_tool": task["arms"][arm]["right"],
                   "reply": reply["text"], "answered_at": datetime.now(timezone.utc).replace(tzinfo=None)}
            waiting.append(tuple(row[c] for c in NAMES))
            if calls % save_every == 0:
                save()
    except ModelUnavailable as error:
        print(f"Stopped: {error}\nRun this cell again later: it continues where it stopped.")
    finally:
        save()
    return calls


# -------------------------------------------------------------------------------- analysis
def current(rows, tasks):
    """Only the rows whose request is still the one of today, so a changed text leaves no old answers."""
    valid = {(arm, t["question_id"], hash_of(t["messages"], a["tools"]))
             for t in tasks for arm, a in t["arms"].items()}
    return [r for r in rows if (r["arm"], r["question_id"], r["request_hash"]) in valid]


def per_arm(rows, *keys):
    """One line per arm: outcomes in percent, how often the right tool was shown, and the cost."""
    table = []
    for values, members in sorted(text_experiment.group(rows, *(keys or ("arm",))).items()):
        share = {o: round(100 * mean(r["outcome"] == o for r in members), 1) for o in OUTCOMES}
        table.append({**dict(zip(keys or ("arm",), values)), "requests": len(members), **share,
                      "right_is_shown": round(100 * mean(r["right_is_shown"] for r in members), 1),
                      "argument_ok": round(100 * mean(r["argument_ok"] for r in members), 1),
                      "prompt_tokens": round(mean(r["prompt_tokens"] for r in members)),
                      "completion_tokens": round(mean(r["completion_tokens"] for r in members))})
    return table


def losses(rows, pairs):
    """Rows for a comparison of losses. `pairs` is {label: (better arm, worse arm)}.

    The loss of a request is 1 if only the better arm found the tool, -1 if only the worse arm did, else 0.
    Requests that lack one of the arms are left out."""
    found = {(r["arm"], r["question_id"]): r for r in rows}
    complete = [q for q in sorted({r["question_id"] for r in rows})
                if all((arm, q) in found for pair in pairs.values() for arm in pair)]
    return [{"arm": label, "question_id": q, "task_id": found[a, q]["task_id"],
             "loss": int(found[a, q]["is_correct"]) - int(found[b, q]["is_correct"])}
            for q in complete for label, (a, b) in pairs.items()]
