"""Check a judge against labels that people gave, before you believe its scores.

A judge is a model that says pass or fail. `labels` and `verdicts` are lists of True (the answer is
acceptable) and False, in the same order.
"""

from math import sqrt
from statistics import NormalDist

from .measuring import share_interval


def compare(labels, verdicts):
    """The four counts: what the judge did with the good answers and with the bad ones."""
    pairs = list(zip(labels, verdicts, strict=True))
    return {"good_passed": sum(l and v for l, v in pairs), "good_failed": sum(l and not v for l, v in pairs),
            "bad_passed": sum(v and not l for l, v in pairs),
            "bad_failed": sum(not l and not v for l, v in pairs)}


def quality(counts):
    """Agreement and its parts, each as (share, low, high), and Cohen's kappa."""
    gp, gf, bp, bf = (counts[k] for k in ("good_passed", "good_failed", "bad_passed", "bad_failed"))
    n = gp + gf + bp + bf
    by_chance = ((gp + gf) * (gp + bp) + (bp + bf) * (gf + bf)) / n ** 2
    agreement = (gp + bf) / n
    return {"agreement": share_interval(gp + bf, n),
            "passes_good": share_interval(gp, gp + gf) if gp + gf else None,
            "fails_bad": share_interval(bf, bp + bf) if bp + bf else None,
            "kappa": (agreement - by_chance) / (1 - by_chance) if by_chance < 1 else None}


def corrected_share(passed, total, counts, level=0.95):
    """The share of good answers behind a judge's pass rate: (estimate, low, high).

    Rogan and Gladen's correction. The interval counts two doubts: the answers judged now, and the
    labelled answers that told us how often the judge is wrong. (Formula 10 in arXiv 2511.21140.)"""
    good, bad = counts["good_passed"] + counts["good_failed"], counts["bad_passed"] + counts["bad_failed"]
    q1, q0, p = counts["good_passed"] / good, counts["bad_failed"] / bad, passed / total
    skill = q1 + q0 - 1
    if skill <= 0:
        raise ValueError("This judge is no better than a coin: its pass rate says nothing.")
    share = min(1.0, max(0.0, (p + q0 - 1) / skill))
    spread = sqrt(p * (1 - p) / total + (1 - share) ** 2 * q0 * (1 - q0) / bad
                  + share ** 2 * q1 * (1 - q1) / good) / skill
    half = NormalDist().inv_cdf((1 + level) / 2) * spread
    return share, max(0.0, share - half), min(1.0, share + half)
