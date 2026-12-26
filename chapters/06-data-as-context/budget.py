"""What the full run of the experiment of Chapter 6 costs, and what it can detect. No workspace, no model.

    pip install duckdb sqlglot requests
    python chapters/06-data-as-context/budget.py

It runs the notebook up to the first model call, takes the prompts it built, and estimates:

- prompt tokens    from the length of each part of the prompt. The pilot tells how many tokens a
                   character makes in each part: its prompts can be rebuilt exactly.
- answer tokens    the pilot's average for the same model, arm and difficulty
- the smallest difference with 80% power, from the pilot's share of changed questions and its
  correlation inside a template
"""

import pathlib
import sys
from statistics import mean

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "shared")]

import local_workspace  # noqa: E402

from ctxlab import report, stats  # noqa: E402

PILOT = pathlib.Path(__file__).parent / "results" / "pilot-answers.csv"
CAP = 1_500_000                                              # for the experiment, the pilot included

# Characters that each part of the prompt had in the pilot. Tokens per character follow from them.
PILOT_CHARS = {"comments": 1725, "metric_views": 3356, "pasted_facts": 1515, "placebo": 1920}
PILOT_WORDS = 358                                            # of the placebo
QUESTION_CHARS = 66.5                                        # average length of a pilot question
PER_CHAR = 0.24                                              # tokens per character of a question


def pilot_rows():
    return [r for r in report.read_csv(PILOT) if r["repetition"] == 1]


def average(rows, key, **where):
    return mean([r[key] for r in rows if all(r[k] == v for k, v in where.items())])


def prompt_tokens(rows, model, arm, added, question):
    """Tokens of one prompt. `added` is the number of characters the arm puts after the schema."""
    base = average(rows, "prompt_tokens", model=model, arm="schema_only")
    tokens = base + PER_CHAR * (len(question) - QUESTION_CHARS)
    if arm != "schema_only":
        part = average(rows, "prompt_tokens", model=model, arm=arm) - base
        tokens += part * added / PILOT_CHARS[arm]
    return tokens


def cost(built, rows):
    """One line per model and arm of the design, for one repetition."""
    empty = {arm: len(prompt("")[0]["content"]) for arm, (_, prompt) in built["ARMS"].items()}
    table = []
    for model, arms in built["DESIGN"].items():
        for arm in arms:
            added = empty[arm] - empty["schema_only"]
            read = [prompt_tokens(rows, model, arm, added, q["question"]) for q in built["questions"]]
            written = [average(rows, "completion_tokens", model=model, arm=arm, difficulty=q["difficulty"])
                       for q in built["questions"]]
            table.append({"model": model, "arm": arm, "answers": len(read), "prompt": round(mean(read)),
                          "answer": round(mean(written)), "total": round(sum(read) + sum(written))})
    return table


def cluster_size(rows):
    """Average number of questions in the template of a question."""
    count = {}
    for r in {r["question_id"]: r for r in rows}.values():
        count[r["template_id"]] = count.get(r["template_id"], 0) + 1
    return sum(n * n for n in count.values()) / sum(count.values())


def smallest_difference(changed, pairs, alpha=0.05):
    """The smallest difference, in points, for which `pairs` independent questions are enough."""
    for points in range(1, round(100 * changed) + 1):
        need = stats.pairs_needed(changed, points / 100, alpha=alpha)
        if need is not None and need <= pairs:
            return points
    return None


def detectable(built, rows):
    """One line per comparison. The pilot's design effect is first carried over to larger clusters."""
    questions, table = built["questions"], []
    small, large = cluster_size(rows), cluster_size(questions)
    for line in report.per_pair(rows, built["CONTRASTS"]):
        arms = built["DESIGN"].get(line["model"], [])
        if line["A"] not in arms or line["B"] not in arms:
            continue
        together = min(1.0, max(0.0, (line["design_effect"] - 1) / (small - 1)))
        effect, tests = 1 + (large - 1) * together, sum(a in arms and b in arms for a, b in built["CONTRASTS"])
        changed = line["changed"] / 100
        table.append({"model": line["model"], "A": line["A"], "B": line["B"], "changed": line["changed"],
                      "effect": round(effect, 2), "worth": round(len(questions) / effect),
                      "detects": smallest_difference(changed, len(questions) / effect),
                      "with_holm": smallest_difference(changed, len(questions) / effect, 0.05 / tests),
                      "pilot_saw": line["difference"]})
    return table


def placebo_words(built, rows):
    """How many words of the guides have as many tokens as the facts."""
    one = {"model": rows[0]["model"], "arm": "schema_only"}
    part = {arm: average(rows, "prompt_tokens", **{**one, "arm": arm}) - average(rows, "prompt_tokens", **one)
            for arm in ("pasted_facts", "placebo")}
    facts = part["pasted_facts"] * (len(built["facts"]) + 2) / PILOT_CHARS["pasted_facts"]
    return round(facts * PILOT_WORDS / part["placebo"])


def build(**widgets):
    """The notebook, up to the first model call."""
    return local_workspace.run_notebook(until="experiment.run_experiment(", **widgets)


if __name__ == "__main__":
    from contextlib import redirect_stdout
    from io import StringIO
    with redirect_stdout(StringIO()):
        notebook = build()
    pilot = pilot_rows()
    lines = cost(notebook, pilot)
    total, written = sum(x["total"] for x in lines), sum(x["answer"] * x["answers"] for x in lines)
    templates = len({q["template_id"] for q in notebook["questions"]})
    print(len(notebook["questions"]), "questions,", templates, "templates, one repetition\n")
    print(report.as_text(lines))
    spent = sum(r["prompt_tokens"] + r["completion_tokens"] for r in report.read_csv(PILOT))
    print(f"\nthis run {total:,} tokens; {round(total + written / 2):,} if the answers are half as long again")
    print(f"with the {spent:,} of the pilot: {total + spent:,}, limit {CAP:,}\n")
    print(report.as_text(detectable(notebook, pilot)))
    print("\nplacebo:", placebo_words(notebook, pilot), "words")
