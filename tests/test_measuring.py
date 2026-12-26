"""Chapter 3: planning, simulations and judge validation. No workspace, no model."""

import random
import runpy
import sys

import pytest
from local_shop import ROOT

from ctxlab import judge, measuring, stats

CHAPTER = ROOT / "chapters" / "03-measuring-a-context-change"
sys.path.append(str(CHAPTER))
import judge_cases  # noqa: E402
import texts  # noqa: E402


def test_holm_by_hand():
    assert measuring.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert measuring.holm([0.5, 0.6]) == [1.0, 1.0]
    assert measuring.holm([0.02]) == [0.02]


def test_share_interval():
    assert measuring.share_interval(85, 100) == pytest.approx((0.85, 0.767, 0.907), abs=0.001)
    assert measuring.share_interval(0, 30)[1:] == pytest.approx((0, 0.1135), abs=0.001)


def test_exact_power_agrees_with_a_simulation():
    rng, found = random.Random(3), 0
    for _ in range(4000):
        draws = rng.choices(("gain", "loss", "same"), (0.20, 0.10, 0.70), k=234)
        lost, gained = draws.count("loss"), draws.count("gain")
        found += gained > lost and stats.mcnemar_exact(lost, gained) < 0.05
    assert measuring.exact_power(234, 0.30, 0.10) == pytest.approx(found / 4000, abs=0.03)


def test_smallest_difference_shrinks_with_more_questions():
    sizes = [measuring.smallest_difference(n, 0.30) for n in (30, 100, 300)]
    assert sizes == sorted(sizes, reverse=True)
    assert measuring.smallest_difference(30, 0.10) is None


def test_simulations_behave():
    by_question, by_answer = measuring.false_alarms_from_repetitions(random.Random(1), runs=500)
    assert by_question <= 0.07 < 0.3 < by_answer
    mcnemar, plain, clustered = measuring.false_alarms_from_templates(random.Random(1), runs=150)
    assert clustered < 0.12 < mcnemar and clustered < plain
    on_dev, on_heldout = measuring.best_of(random.Random(1), runs=500)
    assert on_dev > on_heldout + 0.08 and on_heldout == pytest.approx(0.6, abs=0.01)


def test_judge_quality_by_hand():
    labels = [True] * 6 + [False] * 4
    counts = judge.compare(labels, [True] * 5 + [False] + [True] + [False] * 3)
    assert counts == {"good_passed": 5, "good_failed": 1, "bad_passed": 1, "bad_failed": 3}
    result = judge.quality(counts)
    assert result["agreement"][0] == 0.8
    assert result["kappa"] == pytest.approx((0.8 - 0.52) / 0.48)


def test_corrected_share():
    perfect = {"good_passed": 50, "good_failed": 0, "bad_passed": 0, "bad_failed": 50}
    assert judge.corrected_share(70, 100, perfect)[0] == pytest.approx(0.7)
    counts = {"good_passed": 54, "good_failed": 6, "bad_passed": 12, "bad_failed": 28}
    share, low, high = judge.corrected_share(195, 300, counts)
    assert share == pytest.approx(0.35 / 0.6) and low < share < high
    with pytest.raises(ValueError):
        judge.corrected_share(5, 10, {"good_passed": 5, "good_failed": 5, "bad_passed": 5, "bad_failed": 5})


def test_judge_cases_match_the_documents():
    documents = " ".join(d["content"] for d in texts.document_rows())
    for question, _, evidence in judge_cases.COVERED:
        assert evidence in documents, question
    for question, _, word in judge_cases.NOT_COVERED:
        assert word not in documents.lower(), question
    cases = judge_cases.cases()
    assert len(cases) == 40 and sum(c["good"] for c in cases) == 30


def test_notebook_runs_without_a_workspace(capsys):
    runpy.run_path(str(CHAPTER / "03-measuring-a-context-change.py"))
    out = capsys.readouterr().out
    assert "p = 0.0625" in out and "after Holm 0.0859" in out
