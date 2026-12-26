"""From saved replies to the tables of the experiment of Chapter 13."""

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


def per_arm(rows, first_rows=()):
    """One line per arm: percent right for each kind of question, percent of points without an answer, and
    tokens. `tokens_before` is what writing the summary, for `headed` its own, and for `pinned` also the list, cost per case."""
    spent = {}
    for r in first_rows:
        spent.setdefault(r["arm"], []).append(r["prompt_tokens"] + r["completion_tokens"])
    cases = max(1, len({r["task_id"] for r in first_rows}))
    write = {call: sum(values) / cases for call, values in spent.items()}
    before = {"summary": write.get("write_summary", 0), "headed": write.get("write_headed", 0),
              "pinned": write.get("write_summary", 0) + write.get("write_list", 0)}
    table = []
    for (arm,), members in sorted(text_experiment.group(rows, "arm").items()):
        right = {kind: round(100 * mean(r["is_correct"] for r in members if r["position"] == kind), 1) for kind in KINDS}
        table.append({"arm": arm, "cases": len({r["task_id"] for r in members}), **right,
                      "no_answer": round(100 * mean(r["outcome"] == "missing" for r in members), 1),
                      "tokens_before": round(before.get(arm, 0)),
                      "prompt_tokens": round(mean(r["prompt_tokens"] for r in members)),
                      "completion_tokens": round(mean(r["completion_tokens"] for r in members))})
    return table


def outcomes(rows):
    """How often each outcome occurs, per arm and kind of question."""
    return [{"arm": arm, "questions": kind, "outcome": result, "answers": len(members)}
            for (arm, kind, result), members in sorted(text_experiment.group(rows, "arm", "position", "outcome").items())]


def where_lost(rows, cases, texts):
    """For the requests in force, in the arms with a summary: named in the text or not, obeyed or not."""
    active = {q["question_id"]: q for c in cases for q in c["questions"] if q["position"] == "active"}
    found = {}
    for r in rows:
        if r["question_id"] in active and r["arm"] in ("summary", "headed", "pinned"):
            text = texts[r["task_id"]]["write_headed" if r["arm"] == "headed" else "write_summary"]
            if r["arm"] == "pinned":
                text += "\n" + texts[r["task_id"]]["write_list"]
            key = (r["arm"], support_cases.still_named(active[r["question_id"]], text))
            found.setdefault(key, []).append(r["is_correct"])
    return [{"arm": arm, "still_named": named, "requests": len(v), "obeyed": sum(v)}
            for (arm, named), v in sorted(found.items())]


def pilot_advice(arms, level):
    """The rule of HYPOTHESIS.md, in its order."""
    active = {line["arm"]: line["active"] for line in arms}
    if len(active) < 5:
        return "Not enough answers yet."
    if any(line.get("no_answer", 0) > 5 for line in arms):
        return ("More than 5% of the points have no answer in at least one arm: replies are empty or cut. Read them. "
                "If they are tool calls, set tool_messages to 'text' and run the pilot again.")
    if active["last_turns"] > 15:
        return "last_turns is above 15%: the questions give the requests away. Repair them. No full run."
    if active["full"] < 80:
        return "full is below 80%: the task is unclear even with everything in sight. Read the wrong answers first."
    if active["summary"] > 80:
        return ("summary is above 80%: no room for the list. " +
                ("Run the pilot at level 'tighter'." if level == "standard" else "No full run: report the pilot."))
    return "Room for a difference: run stage 'full' at this level."
