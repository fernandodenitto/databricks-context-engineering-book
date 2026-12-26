"""The notebook of Chapter 6, run from top to bottom with a fake model. And its budget."""

import json
import sys

import pytest
from local_workspace import NOTEBOOK, LocalSpark, cells, run_notebook

sys.path.insert(0, str(NOTEBOOK.parent))

import budget  # noqa: E402

from ctxlab import report  # noqa: E402


class FakeModel:
    """Answers every question with the same query and counts its calls."""
    calls = 0

    def __init__(self, name):
        self.name = name

    def ask(self, messages):
        FakeModel.calls += 1
        return {"text": "SELECT COUNT(*) FROM ord_hdr", "prompt_tokens": 1000, "completion_tokens": 100,
                "seconds": 0.5, "attempts": 1}


def test_the_whole_notebook(capsys):
    spark = LocalSpark()
    first = run_notebook(spark, model=FakeModel, questions=4)
    assert json.loads(first["exit"])["new"] == 4 * 8 == len(spark.saved)
    assert {(r["model"], r["arm"]) for r in spark.saved} == {(m, a) for m, arms in first["DESIGN"].items() for a in arms}
    assert all("p_holm" in line for line in first["pairs_table"])
    assert {r["experiment"] for r in spark.saved} == {"ch06-full"}
    calls = FakeModel.calls
    again = run_notebook(spark, model=FakeModel, questions=5)                 # only what is missing
    assert json.loads(again["exit"])["new"] == 8 == FakeModel.calls - calls
    only_reading = run_notebook(spark, model=FakeModel, max_calls=0)
    assert json.loads(only_reading["exit"]) ["new"] == 0 and FakeModel.calls == calls + 8
    capsys.readouterr()


def test_the_run_stops_at_the_token_limit(capsys):
    spark = LocalSpark()
    for _ in range(2):                                                        # the second run adds nothing
        run_notebook(spark, model=FakeModel, max_tokens=11_000)
        assert len(spark.saved) == 10
    assert "the limit of this experiment is 11000" in capsys.readouterr().out


def test_the_pilot_cells_need_no_workspace(capsys):
    """The first two code cells run with nothing but Python and give the numbers of the book."""
    names = {}
    for cell in cells()[:2]:
        exec(cell, names)
    out = capsys.readouterr().out
    assert "spark" not in names and "gpt-oss-120b" in out
    right = {(a["model"].split("-")[0][10:], a["arm"]): a["accuracy"] for a in report.per_arm(names["first"])}
    assert right["gpt", "metric_views"] == 100 and right["gpt", "schema_only"] == 46.7


def test_heldout_questions_are_not_printed(capsys):
    built = budget.build(questions=10)
    out = capsys.readouterr().out
    assert built["SPLIT"] == "heldout" and not any(q["question"] in out for q in built["questions"])


@pytest.fixture(scope="module")
def built():
    return budget.build()


def test_the_design(built):
    templates = {}
    for q in built["questions"]:
        templates.setdefault(q["template_id"], []).append(q)
    assert len(built["questions"]) == 91 and len(templates) == 46
    assert max(map(len, templates.values())) == 2


def test_the_budget(built):
    pilot = budget.pilot_rows()
    lines = budget.cost(built, pilot)
    spent = sum(r["prompt_tokens"] + r["completion_tokens"] for r in report.read_csv(budget.PILOT))
    longer = sum(x["total"] + x["answer"] * x["answers"] / 2 for x in lines)
    assert spent + longer < budget.CAP and spent + built["MAX_TOKENS"] < budget.CAP
    assert longer < built["MAX_TOKENS"]


def test_the_placebo_is_as_long_as_the_facts(built):
    pilot = budget.pilot_rows()
    assert len(built["words"]) > built["PLACEBO_WORDS"] == budget.placebo_words(built, pilot)
