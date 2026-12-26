"""Runs jobs of two stages: one shared first stage, then one branch per arm.

A job is a dictionary with `task_id`, `stage_1`, `stage_2` {kind: text} and `tools`.
Each leg is one agent run or one written handoff, and one row in the table:

    first     stage 1, one for the whole job
    note      the handoff of an arm, if it has one
    second    stage 2, one for each kind of job and arm
"""

import hashlib
import json
import random
from datetime import datetime, timezone

from .agent import Agent, Result, Step
from .models import ModelUnavailable

COLUMNS = ("experiment STRING, model STRING, task_id STRING, kind STRING, arm STRING, leg STRING, "
           "leg_hash STRING, stopped STRING, answer STRING, messages STRING, steps INT, tool_calls INT, "
           "prompt_tokens INT, completion_tokens INT, seconds DOUBLE, answered_at TIMESTAMP")
NAMES = [c.split(" ")[0] for c in COLUMNS.split(", ")]


class Meter:
    """A model that counts what it used, so that a run broken off halfway is not forgotten."""

    def __init__(self, model):
        self.model, self.name = model, model.name
        self.clear()

    def clear(self):
        self.prompt = self.completion = 0

    def ask(self, messages, **options):
        reply = self.model.ask(messages, **options)
        self.prompt += reply["prompt_tokens"]
        self.completion += reply["completion_tokens"]
        return reply


def tokens_spent(spark, table, prefix):
    """Tokens of every saved leg, broken ones too, of the experiments whose name starts with `prefix`."""
    row = spark.sql(f"SELECT SUM(prompt_tokens + completion_tokens) FROM {table} "
                    f"WHERE startswith(experiment, '{prefix}')").collect()[0]
    return int(row[0] or 0)


class Stop(Exception):
    """The budget or the limit of runs is reached."""


class Runner:
    """Runs what is missing and saves it. Start it again to continue."""

    def __init__(self, spark, table, name, model, instructions, arms, note_request, second_start,
                 max_steps=8, max_tokens=3000, token_budget=None, budget_prefix=None, reserve=30_000):
        self.spark, self.table, self.name = spark, table, name
        self.model, self.instructions, self.arms = Meter(model), instructions, arms
        self.note_request, self.second_start = note_request, second_start
        self.max_steps, self.max_tokens = max_steps, max_tokens
        self.token_budget, self.reserve = token_budget, reserve
        spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({COLUMNS})")
        self.spent = tokens_spent(spark, table, budget_prefix or name)
        self.done = {(r["task_id"], r["kind"], r["arm"], r["leg"], r["leg_hash"]): r for r in read(spark, table, name)}
        self.waiting, self.new, self.start, self.max_legs = [], 0, 0, None

    # ------------------------------------------------------------------ the whole experiment
    def run(self, jobs, max_legs=None):
        """All the arms of one job, then the next job. Returns the number of new legs."""
        self.max_legs, self.start = max_legs, self.new
        try:
            for job in jobs:
                branches = [(kind, arm) for kind, arms in self.arms.items() for arm in arms]
                random.Random(job["task_id"]).shuffle(branches)
                for kind, arm in branches:
                    self.branch(job, kind, arm)
                    self.save()
        except Stop as reason:
            print(f"Stopped: {reason}")
        except ModelUnavailable as error:
            print(f"Stopped: {error}\nRun this cell again later: it continues where it stopped.")
        finally:
            self.save()
        return self.new - self.start

    def finished(self, jobs):
        """The branches that are complete with the texts of today. It calls no model."""
        self.max_legs, self.start, found = 0, self.new, []
        for job in jobs:
            for kind, arms in self.arms.items():
                for arm in arms:
                    try:
                        found.append(self.branch(job, kind, arm))
                    except Stop:
                        pass
        return found

    def branch(self, job, kind, arm):
        """The legs of one arm. The first leg is the same row for every arm of the job."""
        first = self.leg(job, "both", "all", "first", self.agent_run(job, [], job["stage_1"]))
        messages = json.loads(first["messages"])
        if not messages[-1]["content"]:             # an empty answer: some models refuse an empty message
            messages[-1]["content"] = "(no answer)"
        request, note = self.note_request(arm, messages, job, kind), None
        if request:
            note = self.leg(job, kind, arm, "note", self.written(request))
        text = (note["answer"] or "(empty)") if note else None
        history, question = self.second_start(arm, messages, job, kind, text)
        second = self.leg(job, kind, arm, "second", self.agent_run(job, history, question))
        return {"task_id": job["task_id"], "kind": kind, "arm": arm, "first": first, "note": note, "second": second}

    # ------------------------------------------------------------------ one leg
    def agent_run(self, job, history, question):
        """(what the leg depends on, a function that does it)."""
        sent = [self.instructions, [t.spec() for t in job["tools"]], history, question, self.max_steps]
        agent = Agent(self.model, self.instructions, job["tools"], self.max_steps, max_tokens=self.max_tokens)
        return sent, lambda: agent.run(question, history)

    def written(self, request):
        """A handoff: one call, no tools."""
        def write():
            r = self.model.ask(request, max_tokens=self.max_tokens)
            return Result(r["text"].strip(), request, [Step(1, r["prompt_tokens"], r["completion_tokens"],
                                                            r["seconds"])], r.get("finish_reason") or "stop")
        return request, write

    def leg(self, job, kind, arm, leg, work):
        """The saved row of this leg, or a new one."""
        sent, act = work
        text = json.dumps([sent, self.model.name, self.max_tokens], default=str)
        key = (job["task_id"], kind, arm, leg, hashlib.sha256(text.encode()).hexdigest()[:12])
        if key in self.done:
            return self.done[key]
        if self.max_legs is not None and self.new - self.start >= self.max_legs:
            raise Stop(f"{self.max_legs} new legs, the limit of this run")
        if self.token_budget is not None and self.spent + self.reserve > self.token_budget:
            raise Stop(f"{self.spent:,} tokens spent, the next leg could pass {self.token_budget:,}")
        self.model.clear()
        row = {**dict.fromkeys(NAMES), "experiment": self.name, "model": self.model.name,
               **dict(zip(["task_id", "kind", "arm", "leg", "leg_hash"], key))}
        try:
            result = act()
            row.update(stopped=result.stopped, answer=result.answer, messages=json.dumps(result.messages),
                       steps=len(result.steps), seconds=sum(s.seconds for s in result.steps),
                       tool_calls=sum(len(s.calls) for s in result.steps))
            self.done[key], self.new = row, self.new + 1
            return row
        except Exception:                           # the limit of the day, or a request that was refused
            row["stopped"] = "broken_off"
            raise
        finally:
            row.update(prompt_tokens=self.model.prompt, completion_tokens=self.model.completion,
                       answered_at=datetime.now(timezone.utc).replace(tzinfo=None))
            self.spent += self.model.prompt + self.model.completion
            if row["stopped"] and (self.model.prompt or row["stopped"] != "broken_off"):
                self.waiting.append(tuple(row[c] for c in NAMES))

    def save(self):
        if self.waiting:
            self.spark.createDataFrame(self.waiting, COLUMNS).write.mode("append").saveAsTable(self.table)
            self.waiting = []


def read(spark, table, name):
    """The finished legs of one experiment, as dictionaries."""
    return [r.asDict() for r in spark.sql(
        f"SELECT * FROM {table} WHERE experiment = '{name}' AND stopped <> 'broken_off'").collect()]


# -------------------------------------------------------------------------------- analysis
def legs(branch):
    """The legs of a branch that exist."""
    return [branch[name] for name in ("first", "note", "second") if branch[name]]


def tokens(branch):
    """What the whole job cost in this arm. The shared first stage counts in every arm."""
    return sum(leg["prompt_tokens"] + leg["completion_tokens"] for leg in legs(branch))


def within(points, budget):
    """The same points, but a run that used more than `budget` tokens gets none."""
    return [{**p, "is_correct": p["is_correct"] and p["tokens"] <= budget} for p in points]
