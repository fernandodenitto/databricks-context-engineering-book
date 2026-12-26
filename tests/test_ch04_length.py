"""Experiment 1: the truth can be read from the text, the arms differ only as they should, runs resume."""

import json
import re
import sys
from datetime import date, datetime, timedelta

import local_shop  # noqa: F401  (puts the folders on the path)
import pytest
from fake_tables import ROOT, FakeSpark, run_notebook

sys.path.insert(0, str(ROOT / "chapters" / "04-budget-order-and-degradation"))

import ch04_design  # noqa: E402
import partner_terms  # noqa: E402
from ctxlab import text_experiment  # noqa: E402
from ctxlab.models import ModelUnavailable  # noqa: E402

NOTEBOOK = ROOT / "chapters" / "04-budget-order-and-degradation" / "04-budget-order-and-degradation.py"
TASKS = partner_terms.make_tasks([1, 101])
ARMS = list(TASKS[0]["prompts"])
DATE, PARTNER = r"\d{1,2} [A-Z][a-z]+ \d{4}", "|".join(re.escape(p) for p in partner_terms.PARTNERS)
CATEGORY = "|".join(partner_terms.CATEGORIES)


def to_date(text):
    return datetime.strptime(text, "%d %B %Y").date()


# ------------------------------------------------- a second way to the truth, from the prompt only
def solve(messages):
    """Read the notes and the questions of a prompt with patterns. Never sees how they were made."""
    notes, questions = messages[1]["content"].split("\n\nQUESTIONS\n")
    terms = {}
    for line in notes.splitlines()[1:]:
        if not re.search(r"goods may be returned|[Rr]eturn window|restocking fee|Restocking fee|elivery fee", line):
            continue
        value = re.search(r"\$(\d+)|(\d+) days", line)
        topic = "restocking fee" if "estocking" in line else "delivery fee" if "elivery fee" in line else "return window"
        key = (re.search(PARTNER, line)[0], re.search(CATEGORY, re.sub(PARTNER, "", line))[0], topic)
        terms.setdefault(key, []).append((to_date(re.search(DATE, line)[0]), int(value[1] or value[2])))

    def on(key, day):
        return max(t for t in terms[key] if t[0] <= day)[1]

    answers = []
    for line in questions.splitlines():
        partners, days = re.findall(PARTNER, line), [to_date(d) for d in re.findall(DATE, line)]
        category = re.search(CATEGORY, re.sub(PARTNER, "", line))[0]
        topic = next((t for t in partner_terms.TOPICS if t in line), None)
        keys = [(p, category, topic) for p in partners]
        if "How many notices" in line:
            answers.append(len(terms[keys[0]]))
        elif "last day" in line:
            answers.append(days[1] + timedelta(on(keys[0], days[0])))
        elif "add up" in line:
            answers.append(sum(on((partners[0], category, t), days[0]) for t in ("restocking fee", "delivery fee")))
        elif "differ" in line:
            answers.append(abs(on(keys[0], days[0]) - on(keys[1], days[0])))
        elif "lowest" in line:
            answers.append(min(keys, key=lambda k: on(k, days[0]))[0])
        else:
            answers.append(on(keys[0], days[0]))
    return answers


@pytest.mark.parametrize("level", partner_terms.LEVELS)
def test_every_arm_holds_the_whole_truth(level):
    """All pilot and full sheets, all arms: the prompt alone gives exactly the stored answers."""
    numbers = ch04_design.PILOT_SHEETS + (ch04_design.FULL_SHEETS if level == "standard" else [101])
    for task in partner_terms.make_tasks(numbers, level):
        truth = [q["truth"] for q in task["questions"]]
        for arm, messages in task["prompts"].items():
            assert solve(messages) == truth, (task["task_id"], arm)


def test_same_seed_same_text():
    assert partner_terms.make_tasks([1])[0]["prompts"] == TASKS[0]["prompts"]
    assert partner_terms.make_tasks([2])[0]["prompts"] != TASKS[0]["prompts"]


def test_arms_differ_only_in_filler_and_place():
    for task in TASKS:
        notes = {a: m[1]["content"].split("\n\nQUESTIONS\n") for a, m in task["prompts"].items()}
        assert len({n[1] for n in notes.values()}) == 1                     # the same questions, same order
        lines = {a: n[0].splitlines()[1:] for a, n in notes.items()}
        evidence = sorted(lines["short"])
        for arm in ARMS:
            assert not set(evidence) - set(lines[arm])
        assert sorted(lines["similar_long"]) != evidence
        sizes = {a: len(" ".join(x)) for a, x in lines.items()}
        assert abs(sizes["similar_long"] - sizes["similar_long_moved"]) < 400


def test_filler_never_speaks_about_an_asked_key():
    sheet = partner_terms.make_sheet(5)
    asked = {k for q in sheet["questions"] for k in q["keys"]}
    assert not asked & set(sheet["free_keys"])
    assert not [x for x in partner_terms.unrelated_filler(sheet) if re.search(PARTNER, x)]


def test_places():
    """Each question is once at an edge and once in the middle, and the notices really are there."""
    sheet = partner_terms.make_sheet(3)
    contexts = partner_terms.make_contexts(sheet)
    for arm in ("similar_long", "similar_long_moved"):
        messages, zones = contexts[arm]
        text = messages[1]["content"].split("\n\nQUESTIONS\n")[0]
        for question in sheet["questions"]:
            low, high = {"start": (0, .12), "middle": (.38, .62), "end": (.88, 1)}[zones[question["question_id"]]]
            assert all(low <= text.index(s) / len(text) <= high for s in question["evidence"])
    first, moved = contexts["similar_long"][1], contexts["similar_long_moved"][1]
    assert all((first[q] == "middle") != (moved[q] == "middle") for q in first)
    middle = [q["kind"] for q in sheet["questions"] if first[q["question_id"]] == "middle"]
    assert sorted(middle) == sorted(partner_terms.KINDS)


def test_by_position():
    rows = [{"arm": a, "position": p} for a in ("similar_long", "similar_long_moved", "short") for p in ("start", "middle")]
    assert [r["arm"] for r in partner_terms.by_position(rows)] == ["edge", "middle", "middle", "edge"]


def test_the_plan_fits_the_budget():
    cost = sum((t + ch04_design.OUTPUT_TOKENS) * len(sheets)
               for sheets in (ch04_design.PILOT_SHEETS, ch04_design.FULL_SHEETS)
               for t in ch04_design.tokens_per_arm(sheets).values())
    assert cost <= ch04_design.TOKEN_BUDGET


# ------------------------------------------------------------------------------- reading answers
def test_read_answers():
    reply = "Here:\n1 = 28\n**2** = 2026-03-01\n3: $12.50\n4. Birch & Pine\n12 = 7 days\n1 = 30"
    assert text_experiment.read_answers(reply) == {
        1: "30", 2: "2026-03-01", 3: "$12.50", 4: "Birch & Pine", 12: "7 days"}


@pytest.mark.parametrize("truth, answer, expected", [
    (28, "28", True), (28, "28 days", True), (28, "29", False), (28, "28 or 30", False), (28, None, False),
    (28, "unknown", False), (date(2026, 3, 1), "2026-03-01", True), (date(2026, 3, 1), "2026-03-02", False),
    (date(2026, 3, 1), "1 March", False), ("Birch & Pine", "birch & pine", True), ("Birch & Pine", "Birchwood", False)])
def test_is_right(truth, answer, expected):
    assert text_experiment.is_right(truth, answer) is expected


# ----------------------------------------------------------------------------------- statistics
def test_sign_flip():
    assert text_experiment.sign_flip([1] * 6, range(6)) == pytest.approx(2 / 2 ** 6)
    assert text_experiment.sign_flip([0] * 6, range(6)) == 1.0
    assert text_experiment.sign_flip([1] * 60, [0] * 60) == 1.0            # one cluster proves nothing
    assert text_experiment.sign_flip([1] * 30, range(30)) < 0.001


def test_holm():
    table = [{"A": "a", "B": x, "p": p} for x, p in (("b", 0.01), ("c", 0.04), ("d", 0.03), ("e", 0.001))]
    text_experiment.holm(table, [("a", "b"), ("a", "c"), ("a", "d")])
    assert [round(t.get("p_holm", -1), 4) for t in table] == [0.03, 0.06, 0.06, -1]


# ------------------------------------------------------------------- a run, from a notebook, faked
class FakeModel:
    """Solves the prompt with patterns. Wrong on question 1 if the prompt is long. Counts its calls."""

    calls, limit = 0, None

    def __init__(self, name):
        self.name = name

    def ask(self, messages, max_tokens):
        if FakeModel.limit is not None and FakeModel.calls >= FakeModel.limit:
            raise ModelUnavailable("the free daily limit is used up")
        FakeModel.calls += 1
        answers, size = solve(messages), sum(len(m["content"]) for m in messages)
        if size > 50_000:
            answers[0] = "no idea"
        return {"text": "\n".join(f"{i} = {a}" for i, a in enumerate(answers, 1)), "finish_reason": "stop",
                "tool_calls": [], "prompt_tokens": size // 4, "completion_tokens": 100, "seconds": 1.0, "attempts": 1}


@pytest.fixture
def fake():
    FakeModel.calls, FakeModel.limit = 0, None
    return FakeSpark()


def test_the_notebook_stops_at_the_daily_limit_and_resumes(fake, monkeypatch):
    FakeModel.limit = 7
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel))
    assert out["new_calls"] == 7 and out["answers"] == 84
    FakeModel.limit = None
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel))
    assert out["new_calls"] == 3 and out["answers"] == 120
    accuracy = {line["arm"]: line["accuracy"] for line in out["arms"]}
    assert accuracy["short"] == 100.0 and accuracy["similar_long"] == pytest.approx(91.7)
    pair = next(p for p in out["pairs"] if (p["A"], p["B"]) == ("short", "unrelated_long"))
    assert pair["questions"] == 24 and pair["difference"] == pytest.approx(-1 / 12, abs=0.001)
    assert any((p["A"], p["B"]) == ("edge", "middle") for p in out["pairs"])
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, max_calls="0"))
    assert out["new_calls"] == 0 and out["answers"] == 120


def test_an_empty_table_is_no_error(fake, monkeypatch):
    assert json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, max_calls="0"))["answers"] == 0


def test_token_budget_and_pairs(fake):
    model = {"m": FakeModel("m")}
    new = text_experiment.run(fake, "lakeshore_context.main.t", "x", TASKS, model, ARMS, token_budget=60_000)
    assert 0 < new < 10
    assert text_experiment.tokens_spent(fake, "lakeshore_context.main.t", "x") <= 60_000
    text_experiment.run(fake, "lakeshore_context.main.t", "x", TASKS, model, ARMS, max_calls=5 - new)
    rows = fake.sql("SELECT DISTINCT task_id, arm FROM lakeshore_context.main.t").collect()
    assert len(rows) == 5 and len({r[0] for r in rows}) == 1               # one whole sheet before the next


def test_lost_answers_are_counted():
    reply = {"text": "1 = 5", "completion_tokens": 10, "finish_reason": "length"}
    rows = text_experiment.score(TASKS[0], reply, 8000)
    assert [r["status"] for r in rows] == ["answered"] + ["cut"] * 11
    assert {r["status"] for r in text_experiment.score(TASKS[0], {**reply, "finish_reason": "stop"}, 8000)} == {
        "answered", "missing"}
