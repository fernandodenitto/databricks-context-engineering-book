"""Statistics for paired experiments, in plain Python.

"Paired" means: every condition answered the same questions. Then only the questions where two
conditions disagree carry information, and these functions look at exactly those.
"""

import random
from math import ceil, comb, sqrt
from statistics import NormalDist, mean


def discordant(a, b):
    """(questions only `a` got right, questions only `b` got right)."""
    return sum(x and not y for x, y in zip(a, b)), sum(y and not x for x, y in zip(a, b))


def mcnemar_exact(only_a, only_b):
    """Two-sided exact p-value: how surprising is this split if A and B are equally good?"""
    n, k = only_a + only_b, min(only_a, only_b)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def _interval(values, level):
    """The middle `level` share of the simulated values."""
    values = sorted(values)
    cut = (1 - level) / 2
    return values[int(cut * len(values))], values[min(len(values) - 1, int((1 - cut) * len(values)))]


def paired_bootstrap(a, b, level=0.95, draws=5000, seed=1):
    """(mean of b - a, low, high). Draws whole questions again, so pairs stay together."""
    return cluster_bootstrap(a, b, range(len(a)), level, draws, seed)


def cluster_bootstrap(a, b, clusters, level=0.95, draws=5000, seed=1):
    """The same, but draws whole clusters. Questions from one template rise and fall together, and
    treating them as independent makes the interval too narrow."""
    groups = {}
    for x, y, c in zip(a, b, clusters):
        groups.setdefault(c, []).append(float(y) - float(x))
    rng, groups = random.Random(seed), list(groups.values())
    sums = [(sum(g), len(g)) for g in groups]
    results = []
    for _ in range(draws):
        drawn = rng.choices(sums, k=len(sums))
        results.append(sum(s for s, _ in drawn) / sum(n for _, n in drawn))
    return (mean(d for g in groups for d in g), *_interval(results, level))


def design_effect(a, b, clusters):
    """How many times more questions you need because they come in clusters (1 = no loss)."""
    diffs, groups = [float(y) - float(x) for x, y in zip(a, b)], {}
    for d, c in zip(diffs, clusters):
        groups.setdefault(c, []).append(d)
    centre, n = mean(diffs), len(diffs)
    alone = sum((d - centre) ** 2 for d in diffs)
    if alone == 0:
        return 1.0
    together = sum(sum(d - centre for d in g) ** 2 for g in groups.values())
    small_sample = len(groups) / (len(groups) - 1) * (n - 1) / n
    return together / alone * small_sample


def pairs_needed(discordant_share, difference, power=0.8, alpha=0.05):
    """Paired questions needed to see `difference`, when this share of questions changes result.

    None if it is impossible: a difference cannot be larger than the share that changes."""
    if difference > discordant_share:
        return None
    z_alpha, z_power = NormalDist().inv_cdf(1 - alpha / 2), NormalDist().inv_cdf(power)
    top = z_alpha * sqrt(discordant_share) + z_power * sqrt(discordant_share - difference ** 2)
    return ceil((top / difference) ** 2)
