"""The cost and the reach of the experiment of Chapter 11, computed before any call.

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
from ctxlab import stats, text_experiment, tool_experiment  # noqa: E402

TOKEN_BUDGET = 1_500_000
OUTPUT_TOKENS = 200                 # assumed per call, reasoning included. The pilot measures it


def tokens_per_arm(requests):
    """{arm: mean estimated prompt tokens of one call}. For the search arm, any five tools will do."""
    found = {("distinct", "clear"): list(catalog.TARGETS)[:tool_arms.SHOWN]}
    tasks = [tool_arms.make_task(r, found) for r in requests]
    return {arm: round(mean(tool_experiment.estimate(t["messages"], t["arms"][arm]["tools"]) for t in tasks))
            for arm in tool_arms.ARMS}


def cost():
    """[(arm, prompt tokens, pilot, full run)]."""
    pilot, full = tool_requests.for_stage("pilot"), tool_requests.for_stage("full")
    return [(arm, prompt, (prompt + OUTPUT_TOKENS) * len(pilot),
             (prompt + OUTPUT_TOKENS) * len(full)) for arm, prompt in tokens_per_arm(full).items()]


def draw(rng, difference, changed):
    """The difference of one request between two arms: 1 lost, -1 gained, 0 the same."""
    u = rng.random()
    return 1 if u < (changed + difference) / 2 else -1 if u < changed else 0


def answers(rng, difference, changed, shared=0.0, noise=0.0, tools=20, each=6):
    """One simulated full run: (one difference per request, the tool of each request).

    `changed`  share of requests with another result in the two arms
    `shared`   how often the requests of one tool move together
    `noise`    share of requests that change in a second pair of arms without a true difference; above 0,
               the test is the one that compares two losses"""
    def of_a_tool(difference, changed):
        common = draw(rng, difference, changed)
        return [common if rng.random() < shared else draw(rng, difference, changed) for _ in range(each)]

    values = []
    for _ in range(tools):
        second = of_a_tool(0, noise) if noise else [0] * each
        values += [a - b for a, b in zip(of_a_tool(difference, changed), second)]
    return values, [tool for tool in range(tools) for _ in range(each)]


def power(difference, alpha, runs=1000, seed=1, **options):
    """Share of simulated full runs in which the test finds `difference`. For the options see `answers`."""
    rng = random.Random(seed)
    return mean(text_experiment.sign_flip(*answers(rng, difference, **options), draws=1000) <= alpha
                for _ in range(runs))


def shown_small(difference, limit=0.15, runs=400, seed=1, **options):
    """Share of simulated full runs whose whole interval lies within `limit`: what hypothesis 3 needs."""
    rng, found = random.Random(seed), 0
    for _ in range(runs):
        values, clusters = answers(rng, difference, **options)
        _, low, high = stats.cluster_bootstrap([0] * len(values), values, clusters, draws=1000)
        found += -limit < low and high < limit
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
                           ("two losses, 25% and 10% change", {"changed": 0.25, "noise": 0.10}),
                           ("two losses, tools move together", {"changed": 0.25, "noise": 0.10, "shared": 0.4})):
        print(f"{label:<44}" + "   ".join(
            f"{100 * d:.0f}: {power(d, alpha=0.05, **options):.0%} / {power(d, alpha=0.05 / 3, **options):.0%}"
            for d in (0.10, 0.15, 0.20, 0.25)))
    print("\nwhole interval within 15 points, by true difference")
    for changed in (0.10, 0.20):
        for shared in (0.0, 0.4):
            print(f"{changed:.0%} change{', tools move together' if shared else '':<24}" + "   ".join(
                f"{100 * d:.0f}: {shown_small(d, changed=changed, shared=shared):.0%}" for d in (0.0, 0.05, 0.10)))
