"""From saved answers to the tables of the capstone: right answers, dollars, and dollars per right answer."""

import random
from statistics import mean, median

import bill
from ctxlab import stats


def pairs(rows, first, second):
    """[(answer of `first`, answer of `second`)] of the questions that both have answered, by question id."""
    by_arm = {arm: {r["question_id"]: r for r in rows if r["arm"] == arm} for arm in (first, second)}
    return [(by_arm[first][q], by_arm[second][q]) for q in sorted(by_arm[first]) if q in by_arm[second]]


def per_arm(rows, price, kind=None):
    """One line per arm. The dollars are those of the model calls only."""
    lines = []
    for arm in sorted({r["arm"] for r in rows}):
        mine = [r for r in rows if r["arm"] == arm and kind in (None, r["kind"])]
        if not mine:
            continue
        cost = bill.per_right_answer(mine, price)
        lines.append({"arm": arm, "kind": kind or "all", "answers": len(mine), "right": sum(r["is_correct"] for r in mine),
                      "gave up": sum(r["gave_up"] for r in mine),
                      "tokens in": round(mean(r["prompt_tokens"] for r in mine)),
                      "tokens out": round(mean(r["completion_tokens"] for r in mine)),
                      "cached": sum(r["cached_tokens"] or 0 for r in mine),
                      "median seconds": round(median(r["seconds"] for r in mine), 1),
                      "cents per right answer": None if cost is None else round(100 * cost, 3)})
    return lines


def compare(rows, first, second):
    """Right answers of two arms on the same questions: the difference, its interval, the p-value."""
    both = pairs(rows, first, second)
    a, b, template = zip(*[(x["is_correct"], y["is_correct"], x["template_id"]) for x, y in both])
    only_first, only_second = stats.discordant(a, b)
    difference, low, high = stats.cluster_bootstrap(a, b, template)
    p = stats.mcnemar_exact(only_first, only_second)
    return {"questions": len(both), "points": round(100 * difference, 1), "low": round(100 * low, 1),
            "high": round(100 * high, 1), f"only {first}": only_first, f"only {second}": only_second, "p": round(p, 4),
            "counts": p < 0.05 and (low > 0 or high < 0)}


def describe(rows, first, second):
    """The same without the test: for the ablations and other looks at the data that were never meant as tests."""
    return {k: v for k, v in compare(rows, first, second).items() if k not in ("p", "counts")}


def cost_ratio(rows, first, second, price, draws=5000, seed=1):
    """Dollars per right answer of `second` divided by those of `first`, with an interval that draws templates.

    An interval with an end of None had draws without a right answer: then there is no honest ratio."""
    groups = {}
    for pair in pairs(rows, first, second):
        groups.setdefault(pair[0]["template_id"], []).append(pair)
    groups, rng = list(groups.values()), random.Random(seed)

    def ratio(chosen):
        costs = [bill.per_right_answer([pair[side] for g in chosen for pair in g], price) for side in (0, 1)]
        return costs[1] / costs[0] if all(costs) else None
    drawn = [ratio(rng.choices(groups, k=len(groups))) for _ in range(draws)]
    if None in drawn:
        return {"ratio": ratio(groups), "low": None, "high": None}
    drawn.sort()
    return {"ratio": round(ratio(groups), 2), "low": round(drawn[int(0.025 * draws)], 2),
            "high": round(drawn[int(0.975 * draws)], 2)}
