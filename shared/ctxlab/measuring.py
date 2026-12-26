"""Planning and checking a comparison: what luck can do, and how small a difference a run can see.

`stats.py` analyses the answers of an experiment. This file helps before and around it:

- `holm`                  several comparisons in one experiment
- `share_interval`        how uncertain is a percentage
- `exact_power`           the chance that a run of this size detects a difference
- `smallest_difference`   what a run of this size can detect
- simulations of prompts that are equally good: whatever difference they show is luck
"""

import random
from functools import lru_cache
from math import comb, sqrt
from statistics import NormalDist

from . import stats


def holm(p_values):
    """Adjust p-values for the number of comparisons. Same order in and out."""
    n = len(p_values)
    order = sorted(range(n), key=lambda i: p_values[i])      # smallest first
    adjusted, highest = [0.0] * n, 0.0
    for place, i in enumerate(order):
        highest = max(highest, min(1.0, p_values[i] * (n - place)))
        adjusted[i] = highest
    return adjusted


def share_interval(yes, total, level=0.95):
    """(share, low, high) for `yes` out of `total`: the Wilson interval, which also works near 0 and 1."""
    z, share = NormalDist().inv_cdf((1 + level) / 2), yes / total
    middle = (share + z * z / (2 * total)) / (1 + z * z / total)
    half = z / (1 + z * z / total) * sqrt(share * (1 - share) / total + z * z / (4 * total * total))
    return share, max(0.0, middle - half), min(1.0, middle + half)


# --------------------------------------------------------------------------------- planning
def _binomial(n, share):
    """The chance of 0, 1, ... n successes."""
    return [comb(n, k) * share ** k * (1 - share) ** (n - k) for k in range(n + 1)]


@lru_cache(maxsize=None)
def _largest_loser(changed, alpha):
    """With `changed` questions, the most the losing arm may win for p < alpha (-1 if none)."""
    best = -1
    while best + 1 <= changed // 2 and stats.mcnemar_exact(best + 1, changed - best - 1) < alpha:
        best += 1
    return best


def exact_power(questions, changed_share, difference, alpha=0.05):
    """The chance that the exact McNemar test finds a true `difference` in the right direction.

    `changed_share` is the share of questions whose result differs between the two arms."""
    loser = (changed_share - difference) / 2 / changed_share
    power = 0.0
    for changed, chance in enumerate(_binomial(questions, changed_share)):
        limit = _largest_loser(changed, alpha)
        if limit >= 0 and chance > 1e-12:
            power += chance * sum(_binomial(changed, loser)[:limit + 1])
    return power


def smallest_difference(questions, changed_share, power=0.8):
    """The smallest true difference, in whole points, that a run of this size detects. None if none."""
    for points in range(1, int(round(100 * changed_share)) + 1):
        if exact_power(questions, changed_share, points / 100) >= power:
            return points
    return None


# ------------------------------------------------------------------------------ simulations
# 30 questions: 12 easy ones, 10 hard ones, 8 that can go either way.
CHANCES = [0.95] * 12 + [0.10] * 10 + [0.50] * 8


def two_equal_prompts(rng, same_questions=True, chances=CHANCES):
    """Right answers of two prompts that are equally good on every question."""
    first = second = chances
    if not same_questions:
        first = rng.choices(chances, k=len(chances))
        second = rng.choices(chances, k=len(chances))
    return (sum(rng.random() < chance for chance in first),
            sum(rng.random() < chance for chance in second))


def _gains_and_losses(rng, questions, flip):
    """How many questions gain and how many lose, when both have the same chance."""
    draws = rng.choices(("gain", "loss", "same"), (flip, flip, 1 - 2 * flip), k=questions)
    return draws.count("gain"), draws.count("loss")


def false_alarms_from_repetitions(rng, questions=30, repetitions=10, flip=0.15, runs=20_000):
    """Two arms equal on average: 15% of questions gain, 15% lose, and every repetition agrees.

    Returns how often p < 0.05 when the test counts questions, and when it counts answers."""
    alarms = [0, 0]
    for _ in range(runs):
        gained, lost = _gains_and_losses(rng, questions, flip)
        alarms[0] += stats.mcnemar_exact(lost, gained) < 0.05
        alarms[1] += stats.mcnemar_exact(lost * repetitions, gained * repetitions) < 0.05
    return alarms[0] / runs, alarms[1] / runs


def false_alarms_from_peeking(rng, looks=10, step=20, flip=0.15, runs=20_000):
    """Two arms equal on average. Returns how often p < 0.05 at the end, and at any of the looks."""
    at_the_end = at_any_look = 0
    for _ in range(runs):
        gained = lost = 0
        alarms = []
        for _ in range(looks):
            more = _gains_and_losses(rng, step, flip)
            gained, lost = gained + more[0], lost + more[1]
            alarms.append(stats.mcnemar_exact(lost, gained) < 0.05)
        at_the_end, at_any_look = at_the_end + alarms[-1], at_any_look + any(alarms)
    return at_the_end / runs, at_any_look / runs


def false_alarms_from_templates(rng, templates=30, size=5, together=0.8, flip=0.15, runs=2000, draws=400):
    """Two arms equal on average, but the questions of one template often change together.

    Returns how often each method finds a difference: McNemar on the questions, and an interval that
    leaves out zero when it draws questions, or whole templates."""
    alarms = [0, 0, 0]
    clusters = [t for t in range(templates) for _ in range(size)]
    outcome = lambda: rng.choices((1, -1, 0), (flip, flip, 1 - 2 * flip))[0]            # noqa: E731
    for run in range(runs):
        changes = []
        for _ in range(templates):
            common = outcome()
            changes += [common if rng.random() < together else outcome() for _ in range(size)]
        a, b = [c == -1 for c in changes], [c == 1 for c in changes]
        alarms[0] += stats.mcnemar_exact(*stats.discordant(a, b)) < 0.05
        _, low, high = stats.paired_bootstrap(a, b, draws=draws, seed=run)
        alarms[1] += low > 0 or high < 0
        _, low, high = stats.cluster_bootstrap(a, b, clusters, draws=draws, seed=run)
        alarms[2] += low > 0 or high < 0
    return [n / runs for n in alarms]


def best_of(rng, prompts=10, true_share=0.6, dev=30, heldout=200, runs=2000):
    """Pick the best of several equally good prompts on `dev`, then score it on `heldout`.

    Returns the average share right of the winner in the two places."""
    def score(questions):
        return sum(rng.random() < true_share for _ in range(questions)) / questions
    on_dev = sum(max(score(dev) for _ in range(prompts)) for _ in range(runs)) / runs
    on_heldout = sum(score(heldout) for _ in range(runs)) / runs
    return on_dev, on_heldout
