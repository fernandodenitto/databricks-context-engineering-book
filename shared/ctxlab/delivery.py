"""The same question over two ways to deliver the same data. Each arm is an agent.

An arm is a function without arguments that makes a fresh agent around the model it gets:

    arms = {"pasted_table": lambda model: Agent(model, ...), "query_tool": lambda model: Agent(model, ...)}

An agent may make several model calls for one question, so the unit here is a question with all its calls.
"""

import hashlib
import json
import random
import re
from statistics import mean, median

from .models import ModelUnavailable

COLUMNS = ("experiment STRING, model STRING, arm STRING, question_id STRING, kind STRING, "
           "prompt_hash STRING, truth STRING, answer STRING, status STRING, is_correct BOOLEAN, "
           "prompt_tokens INT, completion_tokens INT, model_calls INT, tool_errors INT, "
           "seconds DOUBLE, tool_calls STRING")
NAMES = [c.split(" ")[0] for c in COLUMNS.split(", ")]


class Metered:
    """A model that remembers what it used, also when a run breaks off in the middle."""

    def __init__(self, model):
        self.model, self.name = model, model.name
        self.prompt_tokens = self.completion_tokens = self.calls = 0

    def ask(self, messages, **options):
        reply = self.model.ask(messages, **options)
        self.prompt_tokens += reply["prompt_tokens"]
        self.completion_tokens += reply["completion_tokens"]
        self.calls += 1
        return reply


def plain(text):
    """Special spaces and hyphens as the usual ones: some models write 1 795 with a narrow space."""
    text = re.sub(r"[\u00a0\u2007\u2009\u202f]", " ", text)
    return re.sub(r"[\u2010\u2011]", "-", text).replace("\u2212", "-")


def final_answer(text):
    """What follows the last `ANSWER:`, or None."""
    found = re.findall(r"ANSWER:\s*(.+)", plain(text).replace("*", ""))
    return found[-1].strip().rstrip(".") if found else None


def is_right(truth, answer):
    """A whole number must be equal. A name must be the same text, in any case."""
    if answer is None:
        return False
    if isinstance(truth, int):
        joined = re.sub(r"(?<=\d) (?=\d{3}\b)", "", answer)                 # 1 795 is one number
        numbers = re.findall(r"-?\d[\d,]*(?:\.\d+)?", joined)
        return len(numbers) == 1 and float(numbers[0].replace(",", "")) == truth
    return answer.strip(" \"'").lower() == truth.lower()


def fingerprint(agent, question):
    """Changes when the instructions, the tools, the options or the question change."""
    specs = [tool.spec() for tool in agent.tools.values()]
    text = json.dumps([agent.instructions, specs, agent.options, agent.max_steps, question])
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def largest(agent, question, max_tokens):
    """A high estimate for one question: every step taken, every answer full. Rows that a tool returns are not in it."""
    prompt = (len(agent.instructions) + len(question)) / 2.5         # tables have short tokens
    tools = sum(len(json.dumps(tool.spec())) for tool in agent.tools.values()) / 4
    steps = agent.max_steps
    return round(steps * (prompt + tools + max_tokens) + max_tokens * steps * (steps - 1) / 2)


def run(spark, table, name, questions, model, arms, max_tokens, token_budget, max_questions=None):
    """Ask what is missing, question by question, both arms before the next one. Returns the new rows.

    It stops cleanly at the daily limit, and before a question that could pass `token_budget`."""
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({COLUMNS})")
    saved = [tuple(r) for r in spark.sql(
        f"SELECT arm, question_id, prompt_hash, status, prompt_tokens + completion_tokens FROM {table} "
        f"WHERE experiment = '{name}' AND model = '{model.name}'").collect()]
    done = {row[:3] for row in saved if row[3] != "broken off"}
    spent, new, rng = sum(row[4] for row in saved), 0, random.Random(name)

    for number, q in enumerate(questions):
        order = rng.sample(sorted(arms), k=len(arms))                # drawn even when nothing is missing
        missing = [a for a in order
                   if (a, q["question_id"], fingerprint(arms[a](model), q["question"])) not in done]
        needed = sum(largest(arms[a](model), q["question"], max_tokens) for a in missing)
        if missing and spent + needed > token_budget:
            print(f"Stopped: {spent:,} tokens spent, the next question could pass {token_budget:,}.")
            return new
        if max_questions is not None and number >= max_questions:
            return new
        for arm in missing:
            meter = Metered(model)
            agent = arms[arm](meter)
            row = {"experiment": name, "model": model.name, "arm": arm, "question_id": q["question_id"],
                   "kind": q["kind"], "prompt_hash": fingerprint(agent, q["question"]), "truth": str(q["truth"])}
            stop = None
            try:
                row.update(_ask(agent, q))
            except ModelUnavailable as error:                        # what was used so far still counts
                row.update(status="broken off", is_correct=False)
                stop = error
            row.update(prompt_tokens=meter.prompt_tokens, completion_tokens=meter.completion_tokens,
                       model_calls=meter.calls)
            if meter.calls:
                spark.createDataFrame([tuple(row.get(c) for c in NAMES)],
                                      COLUMNS).write.mode("append").saveAsTable(table)
            if stop:
                print(f"Stopped: {stop}\nRun this cell again later: it continues where it stopped.")
                return new
            new, spent = new + 1, spent + meter.prompt_tokens + meter.completion_tokens
    return new


def _ask(agent, q):
    """Run one question and score it."""
    result = agent.run(q["question"])
    answer = final_answer(result.answer)
    calls = [call for step in result.steps for call in step.calls]
    status = result.stopped if result.stopped != "answered" or answer else "no answer line"
    return {"answer": answer, "status": status, "is_correct": is_right(q["truth"], answer),
            "tool_errors": sum(call["error"] is not None for call in calls),
            "seconds": round(sum(s.seconds for s in result.steps) + sum(c["seconds"] for c in calls), 2),
            "tool_calls": json.dumps([[c["tool"], c["arguments"]] for c in calls])}


# --------------------------------------------------------------------------------- analysis
def read_pairs(spark, table, name, model, questions, arms):
    """{question_id: {arm: row}} of the questions that every arm has finished, with the current prompts."""
    wanted = {(a, q["question_id"], fingerprint(make(model), q["question"]))
              for q in questions for a, make in arms.items()}
    found = {}
    for r in spark.sql(f"SELECT * FROM {table} WHERE experiment = '{name}' AND model = '{model.name}' "
                       "AND status <> 'broken off'").collect():
        row = dict(zip(NAMES, tuple(r)))
        if (row["arm"], row["question_id"], row["prompt_hash"]) in wanted:
            found.setdefault(row["question_id"], {})[row["arm"]] = row
    return {q: rows for q, rows in sorted(found.items()) if len(rows) == len(arms)}


def tokens(row):
    """All tokens of one question, in and out."""
    return row["prompt_tokens"] + row["completion_tokens"]


def summary(pairs, *kinds):
    """One line per kind and arm: right answers, tokens in and out, model calls, seconds."""
    lines = []
    for kind in kinds:
        chosen = [rows for rows in pairs.values() if next(iter(rows.values()))["kind"] == kind]
        for arm in sorted(chosen[0]) if chosen else []:
            mine = [rows[arm] for rows in chosen]
            lines.append({"kind": kind, "arm": arm, "questions": len(mine),
                          "right": sum(r["is_correct"] for r in mine),
                          "tokens in": round(mean(r["prompt_tokens"] for r in mine)),
                          "tokens out": round(mean(r["completion_tokens"] for r in mine)),
                          "model calls": round(mean(r["model_calls"] for r in mine), 1),
                          "median seconds": round(median(r["seconds"] for r in mine), 1),
                          "not answered": sum(r["status"] != "answered" for r in mine)})
    return lines
