"""One last comparison of whole agents: save every answer, resume, stop at the budget or at the daily limit.

Chapter 10 compared two ways to deliver one table. Here an arm may skip a kind of question, the scorer comes from outside,
and cached and reasoning tokens are saved too, because the bill needs them.
"""

import hashlib
import json
import random
import re

from .models import ModelUnavailable

COLUMNS = ("experiment STRING, model STRING, arm STRING, question_id STRING, template_id STRING, kind STRING, "
           "prompt_hash STRING, truth STRING, answer STRING, status STRING, is_correct BOOLEAN, gave_up BOOLEAN, "
           "prompt_tokens INT, completion_tokens INT, cached_tokens INT, reasoning_tokens INT, model_calls INT, "
           "tool_errors INT, seconds DOUBLE, tool_calls STRING")
NAMES = [c.split(" ")[0] for c in COLUMNS.split(", ")]


class Meter:
    """Around a model: adds up what every call used, also when the run breaks off in the middle."""

    def __init__(self, model):
        self.model, self.name = model, model.name
        self.used = {"prompt_tokens": 0, "completion_tokens": 0, "cached_tokens": None, "reasoning_tokens": None,
                     "model_calls": 0}

    def ask(self, messages, **options):
        reply = self.model.ask(messages, **options)
        for name in self.used:
            if name in reply:                                  # a model that reports no cache leaves None, not 0
                self.used[name] = (self.used[name] or 0) + reply[name]
        self.used["model_calls"] += 1
        return reply

    @property
    def tokens(self):
        return self.used["prompt_tokens"] + self.used["completion_tokens"]


def answer_line(text):
    """What follows the last `ANSWER:`, or None."""
    found = re.findall(r"(?:\bANSWER|^\W*(?:[Ff]inal )?[Aa]nswer)[ \t]*:[ \t]*(\S.*)", re.sub("[*`]", "", text), re.M)
    return found[-1].strip().rstrip(".") if found else None


def fingerprint(agent, question):
    """Changes when the instructions, the tools, the options, the question or `agent.setup` change.

    A search with other settings looks the same to the model. `setup` names what the prompt does not show."""
    specs = [tool.spec() for tool in agent.tools.values()]
    text = json.dumps([agent.instructions, specs, agent.options, agent.max_steps, getattr(agent, "setup", None), question])
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def wanted(arms, kinds, model, questions):
    """Every (arm, question id, prompt hash) that the run should have."""
    return {(arm, q["question_id"], fingerprint(make(model), q["question"]))
            for q in questions for arm, make in arms.items() if q["kind"] in kinds[arm]}


def run(spark, table, name, questions, model, arms, kinds, score, token_budget, reserve):
    """Ask what is missing, question by question, all arms before the next question. Returns the number of new rows.

    `score(question, answer line)` returns (right, gave up). `reserve` is kept free for one answer: the run stops when an
    answer of that size could pass `token_budget`. The budget counts everything saved under `name`."""
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({COLUMNS})")
    saved = [tuple(r) for r in spark.sql(
        f"SELECT arm, question_id, prompt_hash, status, prompt_tokens + completion_tokens FROM {table} "
        f"WHERE experiment = '{name}' AND model = '{model.name}'").collect()]
    done = {row[:3] for row in saved if row[3] != "broken off"}
    missing = wanted(arms, kinds, model, questions) - done
    spent, new, rng = sum(row[4] for row in saved), 0, random.Random(name)
    for q in questions:
        for arm in rng.sample(sorted(arms), k=len(arms)):      # a new order per question, the same on every run
            agent = arms[arm](meter := Meter(model))
            mark = (arm, q["question_id"], fingerprint(agent, q["question"]))
            if mark not in missing:
                continue
            if spent + reserve > token_budget:
                print(f"Stopped: {spent:,} tokens spent, one more answer could pass {token_budget:,}.")
                return new
            row, stop = _ask(agent, q, score)
            row.update(experiment=name, model=model.name, arm=arm, question_id=q["question_id"], kind=q["kind"],
                       template_id=q["template_id"], prompt_hash=mark[2], truth=str(q["truth"]), **meter.used)
            if meter.used["model_calls"]:
                spark.createDataFrame([tuple(row.get(c) for c in NAMES)],
                                      COLUMNS).write.mode("append").saveAsTable(table)
            spent += meter.tokens
            if stop:
                print(f"Stopped: {stop}\nRun this notebook again later: it continues where it stopped.")
                return new
            new += 1
    return new


def _ask(agent, q, score):
    """(the row of one answer, the error that ends the run or None).

    If the platform refuses the first call, something is set up wrongly, and the error is raised. If it refuses a later one,
    the agent has built a request that cannot be sent: that is a wrong answer, or the run could never pass this question."""
    try:
        result = agent.run(q["question"])
    except ValueError:
        if not agent.model.used["model_calls"]:
            raise
        return {"status": "request refused", "is_correct": False, "gave_up": False}, None
    except ModelUnavailable as error:                          # what was used so far still counts
        return {"status": "broken off", "is_correct": False, "gave_up": False}, error
    answer = answer_line(result.answer) if result.stopped == "answered" else None
    calls = [call for step in result.steps for call in step.calls]
    right, gave_up = score(q, answer)
    return {"answer": answer, "is_correct": right, "gave_up": gave_up,
            "status": result.stopped if result.stopped != "answered" or answer else "no answer line",
            "tool_errors": sum(call["error"] is not None for call in calls),
            "seconds": round(sum(s.seconds for s in result.steps) + sum(c["seconds"] for c in calls), 2),
            "tool_calls": json.dumps([[c["tool"], c["arguments"]] for c in calls])}, None


def read(spark, table, name, model, questions, arms, kinds):
    """The saved answers to the current prompts, as dictionaries. Nothing broken off, nothing twice."""
    keep = wanted(arms, kinds, model, questions)
    found = {}
    for r in spark.sql(f"SELECT * FROM {table} WHERE experiment = '{name}' AND model = '{model.name}' "
                       "AND status <> 'broken off'").collect():
        row = dict(zip(NAMES, tuple(r)))
        mark = (row["arm"], row["question_id"], row["prompt_hash"])
        if mark in keep:
            found.setdefault(mark, row)
    return list(found.values()), len(keep)


def other_versions(spark, table, name, model, questions, arms, kinds):
    """How many finished answers under `name` belong to other prompts, settings or questions than the present ones."""
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({COLUMNS})")
    keep = wanted(arms, kinds, model, questions)
    return sum(tuple(r) not in keep for r in spark.sql(
        f"SELECT arm, question_id, prompt_hash FROM {table} WHERE experiment = '{name}' AND status <> 'broken off'").collect())
