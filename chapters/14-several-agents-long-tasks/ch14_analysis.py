"""From saved runs to the tables of the experiment of Chapter 14."""

from statistics import mean

import restock_jobs
import team_arms
from ctxlab import team_experiment, text_experiment

POINTS = restock_jobs.QUESTIONS[1:]                 # the supplier itself is given in the separable version
PRIMARY = [("dependent task_only", "dependent notes")]          # a difference
CLOSE = [("dependent notes", "dependent one_agent"),            # no difference
         ("separable one_agent", "separable task_only")]
OTHERS = [("dependent summary", "dependent notes"),             # description
          ("dependent task_only", "dependent one_agent"),
          ("dependent task_only", "dependent summary")]
MARGIN = 0.20                                   # one point of the five of a job
FEWEST_JOBS = 20                                # with fewer, the full run could not answer its questions


def answers_of(text):
    """{question number: answer}. A reply with exactly one line per question and no number in front is read in order.

    The instruction asks for `1 = ...`. The first scoring counted a reply without the numbers as six wrong answers."""
    found = text_experiment.read_answers(text or "")
    lines = [line.strip(" *`") for line in (text or "").splitlines() if line.strip()]
    return found or (dict(enumerate(lines, 1)) if len(lines) == len(restock_jobs.QUESTIONS) else {})


def points(branches, jobs):
    """One row per question of stage 2. The questions of a job share its task_id."""
    by_id, rows = {j["task_id"]: j for j in jobs}, []
    for b in branches:
        truth = by_id[b["task_id"]]["orders"][b["kind"]]["truth"]
        answers = answers_of(b["second"]["answer"])
        for number, name in enumerate(restock_jobs.QUESTIONS, 1):
            if name in POINTS:
                rows.append({"arm": f"{b['kind']} {b['arm']}", "task_id": b["task_id"], "point": name,
                             "question_id": f"{b['task_id']} {name}", "answer": answers.get(number),
                             "truth": str(truth[name]), "tokens": team_experiment.tokens(b),
                             "is_correct": restock_jobs.is_right(truth[name], answers.get(number))})
    return rows


def first_tokens(branch):
    return branch["first"]["prompt_tokens"] + branch["first"]["completion_tokens"]


def complete(branches):
    """Only the jobs that are finished in every arm."""
    arms = sum(map(len, team_arms.ARMS.values()))
    return [b for b in branches if sum(c["task_id"] == b["task_id"] for c in branches) == arms]


def tokens_per_job(branches):
    """What one job costs with all its arms. The first stage is paid once."""
    firsts = {b["task_id"]: first_tokens(b) for b in branches}
    later = sum(team_experiment.tokens(b) - first_tokens(b) for b in branches)
    return round((later + sum(firsts.values())) / max(1, len(firsts)))


def contradicts(branch):
    """Stage 2 of a dependent job worked with another supplier than stage 1 chose."""
    chosen = restock_jobs.first_supplier(branch["first"]["answer"])
    used = answers_of(branch["second"]["answer"]).get(1)
    return bool(chosen and used and chosen not in used)


def per_arm(branches, jobs):
    """One line per arm: quality and cost beside each other."""
    table, rows = [], points(branches, jobs)
    for (arm,), mine in text_experiment.group(rows, "arm").items():
        runs = [b for b in branches if f"{b['kind']} {b['arm']}" == arm]
        table.append({
            "arm": arm, "jobs": len(runs), "right": round(100 * mean(r["is_correct"] for r in mine), 1),
            "all_five": sum(all(r["is_correct"] for r in mine if r["task_id"] == b["task_id"]) for b in runs),
            "contradicts": sum(map(contradicts, runs)) if arm.startswith("dependent") else None,
            "no_numbers": sum(not text_experiment.read_answers(b["second"]["answer"] or "") for b in runs),
            "unfinished": sum(b["second"]["stopped"] != "answered" for b in runs),
            "cut_notes": sum(b["note"]["stopped"] == "length" or not b["note"]["answer"] for b in runs if b["note"]),
            "note_words": round(mean(len(b["note"]["answer"].split()) for b in runs)) if runs[0]["note"] else None,
            "tokens": round(mean(map(team_experiment.tokens, runs))),
            "stage_2_tokens": round(mean(team_experiment.tokens(b) - first_tokens(b) for b in runs)),
            "stage_2_steps": round(mean(b["second"]["steps"] for b in runs), 1)})
    return table


def first_stage_right(branches, jobs):
    """(jobs whose first stage chose the right supplier, jobs)."""
    by_id = {j["task_id"]: j for j in jobs}
    firsts = {b["task_id"]: b["first"] for b in branches}
    return sum(restock_jobs.first_supplier(row["answer"]) == by_id[t]["orders"]["dependent"]["truth"]["supplier"]
               for t, row in firsts.items()), len(firsts)


def tests(rows):
    """One line per pair of arms. `close` says whether the whole interval lies inside the margin."""
    table = text_experiment.compare(rows, PRIMARY + CLOSE + OTHERS)
    for line in table:
        pair = (line["A"], line["B"])
        line["role"] = "primary" if pair in PRIMARY else "closeness" if pair in CLOSE else "description"
        line["close"] = -MARGIN < line["low"] and line["high"] < MARGIN if pair in CLOSE else None
    return text_experiment.rounded(table)


def same_budget(rows, budgets):
    """Percent right per arm if every run over the budget counts as wrong."""
    table = []
    for budget in budgets:
        kept = team_experiment.within(rows, budget)
        table.append({"budget": budget, **{arm: round(100 * mean(r["is_correct"] for r in mine), 1)
                                           for (arm,), mine in text_experiment.group(kept, "arm").items()}})
    return table


def advice(table, first_right, jobs, level, affordable):
    """The rule of the pilot, in the order of HYPOTHESIS.md. `affordable`: full jobs the budget still pays for."""
    right = {line["arm"]: line["right"] for line in table}
    if len(right) < 6 or any(line["jobs"] < jobs for line in table):
        return "The pilot is not complete."
    if first_right < 0.8 * jobs or right["dependent one_agent"] < 70:
        return "The task is too hard or unclear, even with everything in sight. Repair it. No full run."
    if right["dependent task_only"] >= 95:
        return ("The bare arm finds everything again. New pilot at level 'harder'." if level == "standard" else
                "Still no room for a difference in quality. No full run: report the tokens of the pilots.")
    if affordable < FEWEST_JOBS:
        return f"The budget pays for {affordable} jobs only. No full run: report the pilot as a description."
    return f"Run stage 'full' at level '{level}'. The budget pays for about {affordable} jobs."
