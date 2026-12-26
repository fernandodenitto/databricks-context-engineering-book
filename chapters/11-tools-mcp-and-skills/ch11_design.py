"""The cost and the reach of Experiment 4, computed before any call.

    python chapters/11-tools-mcp-and-skills/ch11_design.py

Token counts are characters divided by four. The reach comes from simulated answers.
"""

import pathlib
import random
import sys
from statistics import mean

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "shared"), str(pathlib.Path(__file__).parent)]

import tool_arms  # noqa: E402
import tool_catalog as catalog  # noqa: E402
import tool_requests  # noqa: E402
from ctxlab import text_experiment, tool_experiment  # noqa: E402

TOKEN_BUDGET = 1_500_000
OUTPUT_TOKENS = 200                 # assumed per call, reasoning included. The pilot measures it


def tokens_per_arm(requests):
    """{arm: mean estimated prompt tokens of one call}. For the search arms, any five tools will do."""
    found = {(n, t): list(catalog.TARGETS)[:tool_arms.SHOWN]
             for n, t in (("distinct", "clear"), ("similar", "overlapping"))}
    tasks = [tool_arms.make_task(r, found) for r in requests]
    return {arm: round(mean(tool_experiment.estimate(t["messages"], t["arms"][arm]["tools"]) for t in tasks))
            for arm in tool_arms.ARMS}


def cost():
    """[(arm, prompt tokens, pilot, full run)]."""
    pilot, full = tool_requests.for_stage("pilot"), tool_requests.for_stage("full")
    return [(arm, prompt, (prompt + OUTPUT_TOKENS) * len(pilot) * (arm in tool_arms.PILOT_ARMS),
             (prompt + OUTPUT_TOKENS) * len(full)) for arm, prompt in tokens_per_arm(full).items()]


def draw(rng, difference, changed):
    """The difference of one request between two arms: 1 lost, -1 gained, 0 the same."""
    u = rng.random()
    return 1 if u < (changed + difference) / 2 else -1 if u < changed else 0


def power(difference, changed, alpha, shared=0.0, noise=0.0, tools=20, each=4, runs=600, seed=1):
    """Share of simulated full runs in which the test finds `difference`.

    `changed`  share of requests with another result in the two arms
    `shared`   how often the requests of one tool move together
    `noise`    share of requests that change in a second pair of arms without a true difference; above 0,
               the test is the one that compares two losses"""
    rng, found = random.Random(seed), 0
    for _ in range(runs):
        values, clusters = [], []
        for tool in range(tools):
            common = draw(rng, difference, changed)
            for _ in range(each):
                own = common if rng.random() < shared else draw(rng, difference, changed)
                values.append(own - (draw(rng, 0, noise) if noise else 0))
                clusters.append(tool)
        found += text_experiment.sign_flip(values, clusters, draws=1000) <= alpha
    return found / runs


if __name__ == "__main__":
    lines = cost()
    print(f"{'arm':<13}{'prompt':>8}{'pilot':>10}{'full':>10}   (with {OUTPUT_TOKENS} for the answer)")
    for arm, prompt, pilot, full in lines:
        print(f"{arm:<13}{prompt:>8,}{pilot:>10,}{full:>10,}")
    a, b = sum(x[2] for x in lines), sum(x[3] for x in lines)
    print(f"{'all':<13}{'':>8}{a:>10,}{b:>10,}   together {a + b:,} of {TOKEN_BUDGET:,}")
    print("\npower at alpha 0.05 / at 0.05/3 (Holm, worst case)")
    for label, options in (("two arms, 25% change", {"changed": 0.25}),
                           ("two arms, 25% change, tools move together", {"changed": 0.25, "shared": 0.4}),
                           ("two losses, 25% and 10% change", {"changed": 0.25, "noise": 0.10})):
        print(f"{label:<44}" + "   ".join(
            f"{100 * d:.0f}: {power(d, alpha=0.05, **options):.0%} / {power(d, alpha=0.05 / 3, **options):.0%}"
            for d in (0.10, 0.15, 0.20, 0.25)))
