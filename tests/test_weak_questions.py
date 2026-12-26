"""Every `dev` question tells a right query from the plausible wrong ones (questions/mistakes.py).

For `heldout` the same rule runs blind: a failure names question ids, never a question or an answer.
"""

import json
import re

import pytest
from local_shop import ROOT, connect, run

import bank
import mistakes
from ctxlab.scoring import is_correct

CON = connect()
BANK = [q for q in bank.build_bank() if q["truth_sql"]]
TRUTH = {q["question_id"]: run(CON, "shop", q["truth_sql"]) for q in BANK}


def fooled_by(question):
    """The mistakes that still give the right answer."""
    out = []
    for wrong in mistakes.mistakes_for(question):
        rows = run(CON, "shop", mistakes.wrong_query(question["truth_sql"], wrong))
        if is_correct(TRUTH[question["question_id"]], rows, question["decimals"], question["is_ordered"]):
            out.append(tuple(sorted(wrong)))
    return out


def weak_questions(split):
    """{question_id: mistakes that go unseen}. A mistake that changes nothing in a whole template
    is no mistake there: DISTINCT on something that is already unique."""
    found, count = {}, {}
    for q in (q for q in BANK if q["split"] == split):
        found[q["question_id"]] = (q["template_id"], fooled_by(q))
        count[q["template_id"]] = count.get(q["template_id"], 0) + 1
    inert = {(t, m) for t in count for m in {m for name, ms in found.values() if name == t for m in ms}
             if len(m) == 1 and mistakes.MISTAKES[m[0]][0] is None
             and sum(name == t and m in ms for name, ms in found.values()) == count[t]}
    return {q: left for q, (t, ms) in found.items() if (left := [m for m in ms if (t, m) not in inert])}


def test_the_tables_without_a_mistake_give_the_truth():
    for q in BANK:
        rows = run(CON, "shop", mistakes.wrong_query(q["truth_sql"], set()))
        assert is_correct(TRUTH[q["question_id"]], rows, q["decimals"], q["is_ordered"]), q["question_id"]


def test_no_dev_question_is_weak():
    assert weak_questions("dev") == {}


def test_weak_heldout_questions_are_listed():
    listed = json.loads((ROOT / "questions" / "weak.json").read_text())
    assert sorted(weak_questions("heldout")) == listed
    assert not {q["question_id"] for q in bank.usable(BANK)} & set(listed)


@pytest.mark.parametrize("old, sql", [
    ("the UTC day of 14 March also has 9 orders", "SELECT COUNT(*) FROM orders o WHERE o.order_date = '2026-03-14'")])
def test_the_check_sees_a_weakness_of_the_pilot(old, sql):
    truth = run(CON, "shop", sql)
    assert run(CON, "shop", mistakes.wrong_query(sql, {"utc_days"})) == truth == [(9,)], old


def test_labels_name_every_trap():
    """If ignoring a fact changes an answer, the template must name the fact. Two exceptions: a
    question that names a status, or that asks for refunds, is not about codes or net revenue."""
    missing = set()
    for q in BANK:
        for mistake, (trap, _) in mistakes.MISTAKES.items():
            if trap in (None, "refund_date") or trap in q["traps"].split(","):
                continue
            if mistake == "all_statuses" and mistakes.SETTLED not in q["truth_sql"]:
                continue
            if mistake == "codes_unread" and not re.search(
                    r"(channel|payment_method|segment|reason) = '", q["truth_sql"]):
                continue
            if mistake == "refunds_ignored" and not re.search(r"- (SUM\()?COALESCE\(r\.amount", q["truth_sql"]):
                continue
            rows = run(CON, "shop", mistakes.wrong_query(q["truth_sql"], {mistake}))
            if not is_correct(TRUTH[q["question_id"]], rows, q["decimals"], q["is_ordered"]):
                missing.add((q["template_id"], trap))
    assert missing == set()
