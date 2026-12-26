"""The cost and the reach of Experiment 1, computed before any call.

    python chapters/04-budget-order-and-degradation/ch04_design.py

Token counts are estimates: characters divided by a ratio. The reach comes from simulated answers.
"""

import pathlib
import random
import sys
from statistics import mean

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / f) for f in ("shared", "datagen", "questions")] + [str(pathlib.Path(__file__).parent)]

import partner_terms  # noqa: E402
from ctxlab import text_experiment  # noqa: E402

PILOT_SHEETS, FULL_SHEETS = [1, 2], list(range(101, 113))      # different sheets, never mixed
TOKEN_BUDGET = 1_500_000
OUTPUT_TOKENS = 3000                # assumed per call: about 250 per question. The pilot measures it


def tokens_per_arm(numbers, level="standard"):
    """{arm: mean estimated prompt tokens of one call}."""
    ratio, tasks = partner_terms.CHARS_PER_TOKEN, partner_terms.make_tasks(numbers, level)
    return {arm: round(mean(sum(len(m["content"]) for m in t["prompts"][arm]) for t in tasks)
                       / ratio["unrelated" if arm == "unrelated_long" else "similar"])
            for arm in tasks[0]["prompts"]}


def power(difference, changed, alpha, sheets=len(FULL_SHEETS), shared=0.0, runs=1500, seed=1):
    """Share of simulated full runs in which the test finds `difference`.

    `changed` is the share of questions that differ between two arms. With `shared` above 0, that share
    of a sheet's questions moves together, as when one call goes wrong as a whole."""
    rng, found = random.Random(seed), 0
    down = (changed + difference) / 2                      # A right and B wrong; the rest is the reverse

    def draw():
        u = rng.random()
        return -1 if u < down else 1 if u < changed else 0

    for _ in range(runs):
        differences, clusters = [], []
        for sheet in range(sheets):
            common = draw()
            for _ in range(partner_terms.QUESTIONS):
                differences.append(common if rng.random() < shared else draw())
                clusters.append(sheet)
        found += text_experiment.sign_flip(differences, clusters) <= alpha
    return found / runs


if __name__ == "__main__":
    pilot, full, total = tokens_per_arm(PILOT_SHEETS), tokens_per_arm(FULL_SHEETS), 0
    print(f"{'arm':<20}{'prompt':>8}{'pilot':>10}{'full':>12}   (pilot and full with {OUTPUT_TOKENS} for the answer)")
    for arm in full:
        a = (pilot[arm] + OUTPUT_TOKENS) * len(PILOT_SHEETS)
        b = (full[arm] + OUTPUT_TOKENS) * len(FULL_SHEETS)
        total += a + b
        print(f"{arm:<20}{full[arm]:>8,}{a:>10,}{b:>12,}")
    print(f"pilot and full run together: {total:,} of {TOKEN_BUDGET:,}")
    print("\npower at alpha 0.05 / at 0.05/3 (Holm, worst case)")
    for shared in (0.0, 0.3):
        for changed in (0.2, 0.3):
            line = [f"{100 * d:.0f} points: {power(d, changed, 0.05, shared=shared, runs=400):.0%} / "
                    f"{power(d, changed, 0.05 / 3, shared=shared, runs=400):.0%}" for d in (0.10, 0.15, 0.20)]
            print(f"changed {changed:.0%}, moving together {shared:.0%}:  " + "   ".join(line))
