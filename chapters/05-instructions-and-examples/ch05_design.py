"""The cost and the reach of the experiment of Chapter 5, computed before any call.

    python chapters/05-instructions-and-examples/ch05_design.py          (two minutes)

Token counts are estimates: characters divided by a ratio. The reach comes from simulated answers.
"""

import pathlib
import random
import sys
from statistics import mean

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / f) for f in ("shared", "datagen", "questions")] + [str(pathlib.Path(__file__).parent)]

import triage_prompts  # noqa: E402
import triage_tickets  # noqa: E402
from ctxlab import text_experiment  # noqa: E402

TOKEN_BUDGET = 1_100_000            # pilot, full run and the stage `parts`. The notebook stops before it
OPTIMIZER_BUDGET = 300_000          # GEPA starts no new round after it. Labels and rewrites both count
OPTIMIZER_LIMIT = 390_000           # no call can pass it. A run that gets here is thrown away
CHARS_PER_TOKEN = 4.4               # measured on these prompts with the public tokenizer o200k_base
WRAPPING = 80                       # what the server adds to a request, assumed from the pilot of Chapter 6
OUTPUT_TOKENS = 200                 # assumed: one label and the reasoning before it. The pilot measures it
OPTIMIZED_CHARS = 4000              # assumed: nobody knows the length of a prompt that does not exist yet

# The smallest difference that matters, in points: on borderline tickets, and the loss we accept on clear ones.
MATTERS, HARM = 20, 10
PRIMARY = [("hand", "one_rule"), ("hand", "three_chosen"), ("three_typical", "three_chosen"), ("hand", "optimized")]
OTHERS = [("hand", "three_typical"), ("hand", "twelve"), ("three_chosen", "twelve"), ("one_rule", "twelve"),
          ("one_rule", "optimized")]


def tokens_per_arm(part):
    """{arm: estimated tokens of one call, answer included}."""
    body = mean(len(r["body"]) for r in triage_tickets.tickets(part))
    prompts = {**triage_prompts.system_prompts(), "optimized": "x" * OPTIMIZED_CHARS}
    return {arm: round((len(p) + body) / CHARS_PER_TOKEN) + WRAPPING + OUTPUT_TOKENS for arm, p in prompts.items()}


def power(difference, changed, alpha, together=0.0, per_pair=8, pairs=15, runs=2000, seed=1):
    """Share of simulated full runs in which the test finds `difference` on the borderline tickets.

    `changed` is the share of tickets with another result in the second arm. With `together` above 0, that
    share of the tickets of one pair of topics moves as one, as when a prompt gets the pair right or wrong."""
    rng, found = random.Random(seed), 0
    gained = (changed + difference) / 2

    def draw():
        u = rng.random()
        return 1 if u < gained else -1 if u < changed else 0

    for _ in range(runs):
        differences, clusters = [], []
        for pair in range(pairs):
            common = draw()
            for _ in range(per_pair):
                differences.append(common if rng.random() < together else draw())
                clusters.append(pair)
        found += text_experiment.sign_flip(differences, clusters, draws=1000) <= alpha
    return found / runs


if __name__ == "__main__":
    pilot, full = tokens_per_arm("pilot"), tokens_per_arm("full")
    pilot.pop("optimized")                                             # it does not exist yet in the pilot
    sizes = {part: len(triage_tickets.tickets(part)) for part in ("pilot", "full")}
    print(f"{'arm':<15}{'one call':>9}{'pilot':>10}{'full':>10}")
    for arm in full:
        print(f"{arm:<15}{full[arm]:>9,}{pilot.get(arm, 0) * sizes['pilot']:>10,}{full[arm] * sizes['full']:>10,}")
    total = sum(pilot.values()) * sizes["pilot"] + sum(full.values()) * sizes["full"]
    print(f"pilot and full run together: {total:,} of {TOKEN_BUDGET:,}")
    print("\npower on 120 borderline tickets at alpha 0.05 / at 0.05/4 (Holm, worst case)")
    for together in (0.0, 0.3, 0.6):
        for changed in (0.3, 0.45):
            line = [f"{100 * d:.0f} points: {power(d, changed, 0.05, together):.0%} / "
                    f"{power(d, changed, 0.05 / 4, together):.0%}" for d in (0.15, 0.20, 0.25, 0.30)]
            print(f"changed {changed:.0%}, moving together {together:.0%}:  " + "   ".join(line))
