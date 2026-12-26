"""The experiment of Chapter 6 compares three places for the same facts. Is it the same facts?

The tests read the prompts that the notebook builds, not the lists they come from: a fact that is
in the catalog and never reaches the prompt does not count.
"""

import re

import pytest
from local_workspace import run_notebook

import bank
import business_facts
from business_facts import FACT_MARKS, FACTS, FOREIGN_KEYS, METRIC_VIEWS, NOT_IN_METRIC_VIEWS

BUILT = run_notebook(until="experiment.run_experiment(")
PROMPT = {arm: prompt("the question")[0]["content"] for arm, (_, prompt) in BUILT["ARMS"].items()}
PLACES = ("pasted_facts", "comments", "metric_views")
# The facts behind each trap of the question bank.
FACTS_OF_TRAP = {"codes": {"codes", "reason", "segment"}, "net": {"net", "one_refund"}}


def marks(fact, arm):
    return FACT_MARKS[fact][PLACES.index(arm)]


@pytest.mark.parametrize("arm", PLACES)
@pytest.mark.parametrize("fact", FACTS)
def test_every_fact_reaches_every_arm(fact, arm):
    if arm == "metric_views" and fact in NOT_IN_METRIC_VIEWS:
        assert not marks(fact, arm), "it is there after all: take it off the list"
        return
    assert marks(fact, arm)
    for mark in marks(fact, arm):
        assert mark in PROMPT[arm], (fact, mark)


def sentences(arm):
    """What an arm adds to the bare schema, cut into sentences."""
    if arm == "pasted_facts":
        notes = FACTS.values()
    else:                                                   # everything after "--" on a line
        notes = re.findall(r"  -- (.*)", PROMPT[arm])
    return [s for note in notes for s in re.split(r"(?<=[.])\s+(?=[A-Z])", note)]


# Sentences of the metric views that say how to use the view and hold no fact about the data.
ABOUT_THE_VIEW = ("Orders and revenue.", "Sales by product and category.", "Refunds by the day they were issued.",
                  "For net revenue use sales_metrics.", "Day the customer signed up, as a date",
                  "Settled orders with a refund")


@pytest.mark.parametrize("arm", PLACES)
def test_no_arm_says_something_without_an_id(arm):
    """This is the test that was missing: "Refunds, at most one per order" was in the comments only."""
    for sentence in sentences(arm):
        known = any(m in sentence or sentence.rstrip(".") in m for f in FACTS for m in marks(f, arm))
        assert known or sentence in ABOUT_THE_VIEW, (arm, sentence)


@pytest.mark.parametrize("arm", ["schema_only", "placebo"])
def test_the_other_arms_hold_no_fact(arm):
    for fact in FACTS:
        for mark in marks(fact, "pasted_facts") + marks(fact, "comments"):
            assert mark not in PROMPT[arm], (fact, mark)


def test_every_foreign_key_is_told():
    for table, keys in FOREIGN_KEYS.items():
        text = PROMPT["comments"].split(f"TABLE {table} ")[1].split("TABLE ")[0]
        for column, target in keys.items():
            assert re.search(rf"  {column} \w+  -- Joins to {target}\.", text), (table, column)
            clause = next(c for c in FACTS["joins"].split(";") if c.rstrip(".").endswith(f" to {target}"))
            assert f"{table}.{column}" in clause


def test_no_question_needs_what_the_views_cannot_say():
    needed = {f for q in bank.build_bank() for t in filter(None, q["traps"].split(","))
              for f in FACTS_OF_TRAP.get(t, {t})}
    assert needed <= set(FACTS)
    assert not needed & set(NOT_IN_METRIC_VIEWS)


def test_comments_are_valid_yaml():
    """A colon and a space, or a space and a hash, would end the comment or break the view."""
    for view in METRIC_VIEWS.values():
        for comment in re.findall(r"comment: (.*)", view):
            assert ": " not in comment and " #" not in comment, comment


def test_same_schema_everywhere():
    for arm in ("metric_views", "pasted_facts", "placebo"):
        assert PROMPT[arm].startswith(PROMPT["schema_only"])
    bare = re.sub(r"  -- .*", "", PROMPT["comments"])
    assert bare == PROMPT["schema_only"]
    assert business_facts.glossary() in PROMPT["pasted_facts"]
