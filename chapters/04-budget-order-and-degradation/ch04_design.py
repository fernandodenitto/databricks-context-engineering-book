"""The cost and the reach of the experiment of Chapter 4, computed before any call.

    python chapters/04-budget-order-and-degradation/ch04_design.py

Token counts are estimates: characters divided by a ratio. The reach comes from simulated answers.
The notebook uses the same functions after the pilot, with the measured size of an answer.
"""

import pathlib
import random
import sys
from functools import lru_cache
from math import comb
from statistics import mean

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / f) for f in ("shared", "datagen", "questions")] + [str(pathlib.Path(__file__).parent)]

import partner_terms  # noqa: E402
from ctxlab import stats  # noqa: E402

ARMS = ["short", "similar_mid", "unrelated_long", "similar_long", "similar_long_moved"]
ENDS = ["short", "similar_long"]                                # enough to look for room
PILOT_SHEETS, CEILING_SHEETS = [1, 2], [1, 2, 3, 4, 5, 6]
FULL_SHEETS = list(range(101, 115))                             # never mixed with the others; at most 14
FEWEST_SHEETS = 8                                               # with fewer, no full run
TOKEN_BUDGET = 1_480_000                                        # pilots, full run and lost attempts together
MAX_TOKENS = 8000
OPTIONS = {"reasoning_effort": "medium", "temperature": 0.7}    # fixed for the whole experiment, saved with each answer
OUTPUT_TOKENS = 3000                                            # assumed per call until the pilot measures it
MARGIN = 0.15                                                   # the smallest difference that matters

PRIMARY = [("short", "unrelated_long"), ("unrelated_long", "similar_long")]     # tested, corrected with Holm
PLACE = ("edge", "middle")                                                      # an estimate with its interval
OTHERS = [("short", "similar_mid"), ("similar_mid", "similar_long"), ("short", "similar_long")]


# --------------------------------------------------------------------------------------- cost
@lru_cache
def _tokens(numbers, level):
    ratio, tasks = partner_terms.CHARS_PER_TOKEN, partner_terms.make_tasks(numbers, level)
    return {arm: round(mean(sum(len(m["content"]) for m in t["prompts"][arm]) for t in tasks)
                       / ratio["unrelated" if arm == "unrelated_long" else "similar"]) for arm in ARMS}


def tokens_per_arm(numbers, level="standard"):
    """{arm: mean estimated prompt tokens of one call}."""
    return _tokens(tuple(numbers), level)


def affordable_sheets(remaining, answer_tokens, level="standard", scale=1.0, max_tokens=MAX_TOKENS):
    """How many whole sheets, in all five arms, `remaining` tokens pay for. At most 14.

    `scale` is measured prompt tokens over estimated ones. The last sheet starts only if it fits even with
    five answers of the largest size, so that much is kept back."""
    prompts = sum(tokens_per_arm(FULL_SHEETS, level).values()) * scale
    sheet = prompts + len(ARMS) * answer_tokens
    kept = len(ARMS) * max(0, max_tokens - answer_tokens)
    return max(0, min(len(FULL_SHEETS), int((remaining - kept) / sheet)))


def plan_full(pilot_rows, spent, level="standard", max_tokens=MAX_TOKENS):
    """The size of the full run, from the pilot's answers. `spent` is what everything before it has cost."""
    if not pilot_rows:
        return None
    estimated = {n: tokens_per_arm([n], level) for n in CEILING_SHEETS}
    calls = {(r["task_id"], r["arm"]): r for r in pilot_rows}
    scale = (sum(r["prompt_tokens"] for r in calls.values())
             / sum(estimated[int(task[-2:])][arm] for task, arm in calls))
    answers = {arm: mean(r["completion_tokens"] for (_, a), r in calls.items() if a == arm) for _, arm in calls}
    answer = 1.1 * max(answers.values())                        # the arm with the longest answers, and 10% more
    return {"answer_tokens": round(answer), "remaining": TOKEN_BUDGET - spent,
            "sheets": affordable_sheets(TOKEN_BUDGET - spent, answer, level, max(1.0, scale), max_tokens)}


# -------------------------------------------------------------------------------------- reach
@lru_cache(maxsize=None)
def _p_value(totals):
    """The sign-flip test of `text_experiment` on sheet totals. Counts sums, so it is fast."""
    sums = {0: 1}
    for t in totals:
        after = {}
        for s, n in sums.items():
            for value in (s + t, s - t):
                after[value] = after.get(value, 0) + n
        sums = after
    return sums


def p_value(totals):
    """Two-sided p-value of whole-number sheet totals."""
    sums = _p_value(tuple(sorted(abs(t) for t in totals)))
    return sum(n for s, n in sums.items() if abs(s) >= abs(sum(totals))) / 2 ** len(totals)


def simulated_run(rng, sheets, difference, changed, shared):
    """Differences (-1, 0 or 1) per question, as one list per sheet. B loses `difference` against A."""
    down = (changed + difference) / 2                          # A right and B wrong; the rest is the reverse

    def draw():
        u = rng.random()
        return -1 if u < down else 1 if u < changed else 0

    run = []
    for _ in range(sheets):
        common = draw()
        run.append([common if rng.random() < shared else draw() for _ in range(partner_terms.QUESTIONS)])
    return run


def power(difference, changed, alpha=0.05, sheets=12, shared=0.0, runs=4000, seed=1):
    """Share of simulated full runs in which the test finds `difference`.

    `changed` is the share of questions that differ between two arms. With `shared` above 0, that share
    of a sheet's questions moves together, as when one call goes wrong as a whole."""
    rng = random.Random(seed)
    return mean(p_value([sum(s) for s in simulated_run(rng, sheets, difference, changed, shared)]) <= alpha
                for _ in range(runs))


def chance_inside(changed, sheets=12, shared=0.0, difference=0.0, runs=400, seed=1):
    """Share of simulated runs whose 95% interval lies within the margin, when the true difference is this."""
    rng, inside = random.Random(seed), 0
    for _ in range(runs):
        run = simulated_run(rng, sheets, difference, changed, shared)
        after, sheet_of = [d for s in run for d in s], [i for i, s in enumerate(run) for _ in s]
        _, low, high = stats.cluster_bootstrap([0] * len(after), after, sheet_of, draws=500)
        inside += -MARGIN < low and high < MARGIN
    return inside / runs


CASES = [(changed, shared) for shared in (0.0, 0.3) for changed in (0.2, 0.3)]


def reach(sheets, runs=4000):
    """What a full run of this size detects, one line per case. Two tests, so Holm's first step is at 2.5%."""
    lines = []
    for changed, shared in CASES:
        line = {"questions that change": f"{changed:.0%}", "moving together": f"{shared:.0%}"}
        for d in (0.10, 0.15, 0.20):
            line[f"{100 * d:.0f} points"] = " / ".join(
                f"{power(d, changed, alpha, sheets, shared, runs):.0%}" for alpha in (0.05, 0.025))
        line["place, if equal"] = f"{chance_inside(changed, sheets, shared):.0%}"
        lines.append(line)
    return lines


# ----------------------------------------------------------------------------- what may be said
def highest_error(wrong, questions, level=0.95):
    """The largest true share of errors that still fits `wrong` of `questions` (one-sided)."""
    if wrong >= questions:
        return 1.0
    low, high = 0.0, 1.0
    for _ in range(50):
        share = (low + high) / 2
        chance = sum(comb(questions, k) * share ** k * (1 - share) ** (questions - k) for k in range(wrong + 1))
        low, high = (share, high) if chance > 1 - level else (low, share)
    return high


def error_bounds(wrong, questions):
    """The same bound twice: questions independent, and partly moving together, which halves their number."""
    return highest_error(wrong, questions), highest_error((wrong + 1) // 2, questions // 2)


def advice(accuracy, sheets, level, cut=0):
    """The rule after a pilot. `accuracy` is {arm: percent right}, for these many sheets at this level, and
    `cut` how many answers were lost at the limit."""
    if cut:
        return (f"{cut} answers were cut at the limit. Set 'max_tokens' to {2 * MAX_TOKENS} and run this stage again "
                "before you read the accuracy.")
    if accuracy["short"] < 70 and level == "standard":
        return "short is below 70%: hard without any filler. Run stage 'pilot' at level 'easier'."
    if accuracy["similar_long"] <= 95:
        return f"There is room for a loss: run stage 'full' at level '{level}'."
    if level == "standard":
        return "similar_long is above 95%: no room. Run stage 'pilot' at level 'harder'."
    if sheets < len(CEILING_SHEETS):
        return f"Still above 95%, on {sheets} sheets. Run stage 'ceiling' at level '{level}' before you conclude."
    return "Above 95% on 6 sheets: no full run. Report 'no loss seen', with the error that is still possible."


def place_verdict(line):
    """What the interval of edge against middle allows. `line` comes from text_experiment.compare."""
    if -MARGIN < line["low"] and line["high"] < MARGIN:
        return "no difference that matters: the whole interval is inside the margin"
    if line["low"] > 0 or line["high"] < 0:
        return "a difference, perhaps smaller than the margin"
    return "not decided: the interval holds zero and differences that matter"


if __name__ == "__main__":
    pilot, full = tokens_per_arm(PILOT_SHEETS), tokens_per_arm(FULL_SHEETS)
    harder = tokens_per_arm(CEILING_SHEETS, "harder")
    print(f"{'arm':<20}{'prompt':>8}{'one call':>10}   (with {OUTPUT_TOKENS:,} for the answer)")
    for arm in ARMS:
        print(f"{arm:<20}{full[arm]:>8,}{full[arm] + OUTPUT_TOKENS:>10,}")
    first = len(PILOT_SHEETS) * sum(t + OUTPUT_TOKENS for t in pilot.values())
    one_more = sum(harder[a] + OUTPUT_TOKENS for a in ENDS)
    print(f"\npilot, 2 sheets, 5 arms: {first:,}   harder pilot, 2 sheets, 2 arms: {2 * one_more:,}   "
          f"4 sheets more: {4 * one_more:,}")
    print("\nsheets of the full run, by the size of an answer")
    print(f"{'answer':>8}{'after the pilot':>18}{'after a harder one':>20}{'after 6 harder sheets':>23}")
    for answer in (1000, 2000, 3000, 4000, 5000, 6000):
        spent = [first + 10 * (answer - OUTPUT_TOKENS)]
        spent += [spent[0] + n * (one_more + 2 * (answer - OUTPUT_TOKENS)) for n in (2, 6)]
        n = [affordable_sheets(TOKEN_BUDGET - s, 1.1 * answer, level)
             for s, level in zip(spent, ("standard", "harder", "harder"))]
        print(f"{answer:>8,}{n[0]:>18}{n[1]:>20}{n[2]:>23}")
    for sheets in (12, FEWEST_SHEETS):
        print(f"\npower with {sheets} sheets at alpha 0.05 / 0.025, and the chance to confirm equal places")
        for line in reach(sheets):
            print("   ".join(f"{k}: {v}" for k, v in line.items()))
    print("\nlargest error rate still possible (independent / partly together)")
    for wrong, questions in ((0, 24), (0, 72), (1, 72), (2, 72), (3, 72)):
        a, b = error_bounds(wrong, questions)
        print(f"{questions - wrong} of {questions} right: {a:.1%} / {b:.1%}")
