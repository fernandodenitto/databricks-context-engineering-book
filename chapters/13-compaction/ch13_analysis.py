"""From saved replies to the tables of Experiment 6."""

from statistics import mean

import support_cases
from ctxlab import text_experiment

KINDS = [*support_cases.ROLES, *support_cases.FACTS]


def judged(rows, cases):
    """The same rows with `outcome`, and `is_correct` set from it. The options are not in the table,
    so the questions are made again."""
    questions = {q["question_id"]: q for c in cases for q in c["questions"]}
    kept = []
    for row in rows:
        if row["question_id"] in questions:
            result = support_cases.outcome(questions[row["question_id"]], row["answer"])
            kept.append({**row, "outcome": result, "is_correct": result == "right"})
    return kept


def per_arm(rows):
    """One line per arm: percent right for each kind of question, and the tokens of a call."""
    table = []
    for (arm,), members in sorted(text_experiment.group(rows, "arm").items()):
        right = {kind: round(100 * mean(r["is_correct"] for r in members if r["position"] == kind), 1) for kind in KINDS}
        table.append({"arm": arm, "cases": len({r["task_id"] for r in members}), **right,
                      "prompt_tokens": round(mean(r["prompt_tokens"] for r in members)),
                      "completion_tokens": round(mean(r["completion_tokens"] for r in members))})
    return table


def outcomes(rows):
    """How often each outcome occurs, per arm and kind of question."""
    return [{"arm": arm, "questions": kind, "outcome": result, "answers": len(members)}
            for (arm, kind, result), members in sorted(text_experiment.group(rows, "arm", "position", "outcome").items())]


def where_lost(rows, cases, texts):
    """For the requests in force, in the two arms with a summary: named in the text or not, obeyed or not."""
    keys = {q["question_id"]: q["key"].lower().removesuffix(":00") for c in cases for q in c["questions"]
            if q["position"] == "active"}
    found = {}
    for r in rows:
        if r["question_id"] in keys and r["arm"] in ("summary", "pinned"):
            text = texts[r["task_id"]]["write_summary"]
            if r["arm"] == "pinned":
                text += "\n" + texts[r["task_id"]]["write_list"]
            key = (r["arm"], keys[r["question_id"]] in text.lower())
            found.setdefault(key, []).append(r["is_correct"])
    return [{"arm": arm, "still_named": named, "requests": len(v), "obeyed": sum(v)}
            for (arm, named), v in sorted(found.items())]


def pilot_advice(arms, level):
    """The rule of HYPOTHESIS.md, in its order."""
    active = {line["arm"]: line["active"] for line in arms}
    if len(active) < 5:
        return "Not enough answers yet."
    if active["last_turns"] > 15:
        return "last_turns is above 15%: the questions give the requests away. Repair them. No full run."
    if active["full"] < 80:
        return "full is below 80%: the task is unclear even with everything in sight. Read the wrong answers first."
    if active["summary"] > 80:
        return ("summary is above 80%: no room for the list. " +
                ("Run the pilot at level 'tighter'." if level == "standard" else "No full run: report the pilot."))
    return "Room for a difference: run stage 'full' at this level."
