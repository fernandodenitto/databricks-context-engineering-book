"""Experiment of Chapter 4: the truth can be read from the text, the arms differ only as they should, runs resume."""

import json
import re
import sys
import types
from datetime import date, datetime, timedelta

import local_shop  # noqa: F401  (puts the folders on the path)
import pytest
from fake_tables import ROOT, FakeSpark, run_notebook

sys.path.insert(0, str(ROOT / "chapters" / "04-budget-order-and-degradation"))

import ch04_design  # noqa: E402
import partner_terms  # noqa: E402
import requests  # noqa: E402
import test_agent  # noqa: E402
import token_budget  # noqa: E402
from ctxlab import models, text_experiment  # noqa: E402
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
        topic = ("restocking fee" if "estocking" in line else "delivery fee" if "elivery fee" in line
                 else "return window")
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
    numbers = ch04_design.CEILING_SHEETS + (ch04_design.FULL_SHEETS if level != "easier" else [101])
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
    other = partner_terms.unrelated_filler(sheet)
    assert not [x for x in other if re.search(PARTNER + "|return window|restocking fee|delivery fee", x, re.IGNORECASE)]


def test_both_fillers_have_the_same_form():
    """Same length, a date in every line, as many different lines. Only the subject changes."""
    lines = {arm: TASKS[0]["prompts"][arm][1]["content"].split("\n\nQUESTIONS\n")[0].splitlines()[1:]
             for arm in ("unrelated_long", "similar_long")}
    for text in lines.values():
        assert all(re.search(DATE, line) and re.search(r"\$\d|\d days", line) for line in text)
        assert len(set(text)) == len(text)
    assert abs(len(lines["unrelated_long"]) / len(lines["similar_long"]) - 1) < 0.05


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
    rows = [{"arm": a, "position": p}
            for a in ("similar_long", "similar_long_moved", "short") for p in ("start", "middle")]
    assert [r["arm"] for r in partner_terms.by_position(rows)] == ["edge", "middle", "middle", "edge"]


# --------------------------------------------------------------------------------------- design
def pilot_rows(answer, level="standard", arms=ch04_design.ARMS, sheets=ch04_design.PILOT_SHEETS):
    return [{"task_id": f"{level}-{n:02d}", "arm": a, "completion_tokens": answer,
             "prompt_tokens": ch04_design.tokens_per_arm([n], level)[a]} for n in sheets for a in arms]


@pytest.mark.parametrize("answer", [500, 3000, 6000])
def test_the_full_run_fits_the_budget_even_if_its_last_sheet_is_the_worst(answer):
    spent = sum(r["prompt_tokens"] + answer for r in pilot_rows(answer))
    plan = ch04_design.plan_full(pilot_rows(answer), spent)
    prompts = sum(ch04_design.tokens_per_arm(ch04_design.FULL_SHEETS).values())
    before_last = spent + (plan["sheets"] - 1) * (prompts + 5 * answer)
    assert before_last + prompts + 5 * ch04_design.MAX_TOKENS <= ch04_design.TOKEN_BUDGET
    assert ch04_design.FEWEST_SHEETS <= plan["sheets"] <= 14


def test_a_higher_limit_keeps_more_back():
    """With 16,000 tokens for an answer the last sheet needs more room, or it would never start."""
    spent = sum(r["prompt_tokens"] + 6000 for r in pilot_rows(6000))
    plan = ch04_design.plan_full(pilot_rows(6000), spent, max_tokens=16_000)
    prompts = sum(ch04_design.tokens_per_arm(ch04_design.FULL_SHEETS).values())
    assert spent + (plan["sheets"] - 1) * (prompts + 5 * 6000) + prompts + 5 * 16_000 <= ch04_design.TOKEN_BUDGET


def test_longer_answers_buy_fewer_sheets():
    sheets = [ch04_design.affordable_sheets(1_300_000, n) for n in (1000, 3000, 8000)]
    assert sheets == sorted(sheets, reverse=True) and sheets[0] > sheets[-1]
    assert ch04_design.affordable_sheets(0, 1000) == 0 and ch04_design.plan_full([], 0) is None


def test_the_fast_p_value_is_the_same_test():
    for totals in ([1, 2, 3, 0, -1, 4], [0] * 5, [-3, -2, -5, 1, -1, -4, -2]):
        assert ch04_design.p_value(totals) == pytest.approx(text_experiment.sign_flip(totals, range(len(totals))))


def test_highest_error():
    assert ch04_design.highest_error(0, 24) == pytest.approx(1 - 0.05 ** (1 / 24), abs=1e-6)
    assert ch04_design.highest_error(0, 72) == pytest.approx(0.0408, abs=0.0005)
    assert ch04_design.highest_error(5, 5) == 1.0
    independent, together = ch04_design.error_bounds(2, 72)
    assert independent < together


def test_the_rule_of_the_pilot():
    def say(short, long, sheets=2, level="standard"):
        return ch04_design.advice({"short": short, "similar_long": long}, sheets, level)
    assert "'easier'" in say(60, 50) and "'full'" in say(90, 80) and "'harder'" in say(100, 100)
    assert "'ceiling'" in say(100, 100, 2, "harder") and "no loss seen" in say(100, 100, 6, "harder")
    assert "'full'" in say(100, 90, 6, "harder")
    assert "16000" in ch04_design.advice({"short": 90, "similar_long": 80}, 2, "standard", cut=1)


def test_place_is_an_estimate():
    assert ("edge", "middle") not in ch04_design.PRIMARY
    say = lambda low, high: ch04_design.place_verdict({"low": low, "high": high})                     # noqa: E731
    assert say(-0.1, 0.12).startswith("no difference") and say(-0.2, 0.05).startswith("not decided")
    assert say(-0.3, -0.05).startswith("a difference")


# ------------------------------------------------------------------------------- reading answers
def test_read_answers():
    reply = "Here:\n1 = 28\n**2** = 2026-03-01\n3: $12.50\n4. Birch & Pine\n12 = 7 days\n1 = 30"
    assert text_experiment.read_answers(reply) == {
        1: "30", 2: "2026-03-01", 3: "$12.50", 4: "Birch & Pine", 12: "7 days"}
    other_forms = "Q1: 28\nQuestion 2 = 5\n| 3 | 2026-03-01 |\n**4.** = Birch & Pine\n5) 7\n2026-03-01 = no question"
    assert text_experiment.read_answers(other_forms) == {
        1: "28", 2: "5", 3: "2026-03-01", 4: "Birch & Pine", 5: "7"}


@pytest.mark.parametrize("truth, answer", [
    (date(2026, 3, 1), "2026\u201103\u201101"), (date(2026, 3, 1), "1 March 2026"), (date(2026, 3, 1), "March 1, 2026"),
    (43, "29 + 14 = 43"), (43, "43 (29 + 14)"), (28, "28\u202fdays"), ("Birch & Pine", "Birch and Pine"),
    ("Birch & Pine", "Birch\u00a0& Pine ($12)")])
def test_the_form_of_an_answer_does_not_count(truth, answer):
    """The model may write a dash, a space or a date in its own way. gpt-oss often writes U+2011 for a hyphen."""
    assert text_experiment.is_right(truth, text_experiment.read_answers(f"7 = {answer}")[7])


@pytest.mark.parametrize("truth, answer, expected", [
    (28, "28", True), (28, "28 days", True), (28, "29", False), (28, "28 or 30", False), (28, None, False),
    (28, "unknown", False), (28, "28 (or 30)", False), (28, "28\u201330", False), (43, "29 + 14 = 44", False),
    (date(2026, 3, 1), "2026-03-01 or 2026-03-02", False), (date(2026, 3, 1), "2026-03-01", True), (date(2026, 3, 1), "2026-03-02", False),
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

    def __init__(self, name, post=None):
        self.name = name

    def ask(self, messages, max_tokens, **options):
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
    assert out["new_calls"] == 7 and out["answers"] == 60       # the second sheet is not complete
    FakeModel.limit = None
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel))
    assert out["new_calls"] == 3 and out["answers"] == 120
    accuracy = {line["arm"]: line["accuracy"] for line in out["arms"]}
    assert accuracy["short"] == 100.0 and accuracy["similar_long"] == pytest.approx(91.7)
    pair = next(p for p in out["pairs"] if (p["A"], p["B"]) == ("short", "unrelated_long"))
    assert pair["questions"] == 24 and pair["difference"] == pytest.approx(-1 / 12, abs=0.001)
    place = next(p for p in out["pairs"] if (p["A"], p["B"]) == ("edge", "middle"))
    assert "p_holm" in pair and "p_holm" not in place
    assert "'full'" in out["advice"] and out["bounds"]["short"][0] == pytest.approx(0.117, abs=0.001)
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, max_calls="0"))
    assert out["new_calls"] == 0 and out["answers"] == 120


def test_an_empty_table_is_no_error(fake, monkeypatch):
    assert json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, max_calls="0"))["answers"] == 0


def test_only_whole_sheets_are_compared(fake, monkeypatch):
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, max_calls="7"))
    assert (out["new_calls"], out["sheets"], out["answers"], out["advice"]) == (7, 1, 60, None)


def test_the_full_run_gets_its_size_from_the_pilot_and_hides_early_results(fake, monkeypatch):
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, stage="full"))
    assert "pilot" in out["advice"] and FakeModel.calls == 0
    run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel)
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, stage="full", max_calls="12"))
    assert out["sheets"] == 2 and out["pairs"] == [] and out["arms"] == [] and out["bounds"] == {}
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, stage="full"))
    assert out["sheets"] == 14 and out["pairs"]                             # short answers: the largest size
    assert text_experiment.tokens_spent(fake, "lakeshore_context.lab.text_answers", "ch04-") <= ch04_design.TOKEN_BUDGET


def test_the_full_run_needs_a_pilot_with_its_own_limit(fake, monkeypatch):
    run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel)
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, stage="full", max_tokens="16000"))
    assert "this limit" in out["advice"] and FakeModel.calls == 10


def test_the_ceiling_stage_continues_the_harder_pilot(fake, monkeypatch):
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, level="harder"))
    assert out["new_calls"] == 4
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, level="harder", stage="ceiling"))
    assert (out["new_calls"], out["sheets"]) == (8, 6)


def test_another_limit_or_effort_asks_again_and_rows_never_mix(fake):
    table, model = "lakeshore_context.main.t", {"m": FakeModel("m")}

    def ask(**settings):
        return text_experiment.run(fake, table, "x", TASKS[:1], model, ["short"], **settings)
    low, high = {"reasoning_effort": "low"}, {"reasoning_effort": "high"}
    assert [ask(max_tokens=8000, options=low), ask(max_tokens=8000, options=low)] == [1, 0]
    assert [ask(max_tokens=16000, options=low), ask(max_tokens=8000, options=high)] == [1, 1]
    rows = text_experiment.read(fake, table, "x", 8000, low)
    assert len(rows) == 12 and rows[0]["finish_reason"] == "stop" and rows[0]["max_tokens"] == 8000
    assert json.loads(rows[0]["options"]) == low


def test_an_older_table_gets_the_new_columns(fake):
    table, old = "lakeshore_context.main.t", text_experiment.COLUMNS.split(", max_tokens")[0]
    row = ["x", "m", "short", "standard-01", "q", "count", "start", 1, "hash", "3", "3", "answered", True, "1 = 3", 12,
           100, 20, 1.0, 1, datetime(2026, 12, 1)]
    fake.createDataFrame([tuple(row)], old).write.mode("append").saveAsTable(table)
    assert text_experiment.run(fake, table, "x", TASKS[:1], {"m": FakeModel("m")}, ["short"]) == 1
    rows = [r.asDict() for r in fake.sql(f"SELECT * FROM {table}").collect()]
    assert len(rows) == 13 and rows[0]["max_tokens"] is None and rows[0]["answer"] == "3"
    assert text_experiment.per_arm(rows)[0]["answers"] == 13
    assert len(text_experiment.read(fake, table, "x", 8000)) == 12          # the old row is kept, not mixed in


# ------------------------------------------------------------------------------------ timeouts
def model_with(*events):
    """A real Model whose server times out or answers, in this order. Returns it with its guard."""
    waiting = list(events)

    def post(url, **request):
        if waiting.pop(0) == "timeout":
            raise requests.Timeout()
        usage = {"prompt_tokens": 2500, "completion_tokens": 900,
                 "completion_tokens_details": {"reasoning_tokens": 800}, "cache_read_input_tokens": 64}
        return types.SimpleNamespace(status_code=200, headers={}, text="", json=lambda: {
            "choices": [{"message": {"content": "1 = 5"}, "finish_reason": "stop"}], "usage": usage})
    guard = text_experiment.TimeoutGuard(post)
    client = types.SimpleNamespace(config=types.SimpleNamespace(host="https://example.com", authenticate=dict))
    return {"m": models.Model("m", client=client, post=guard, sleep=lambda s: None)}, guard, waiting


def test_one_timeout_is_repeated_and_paid(fake):
    model, guard, _ = model_with("timeout", "answer")
    table = "lakeshore_context.main.t"
    assert text_experiment.run(fake, table, "x", TASKS[:1], model, ["short"], guard=guard) == 1
    row = text_experiment.read(fake, table, "x", 8000)[0]
    assert (row["reasoning_tokens"], row["cached_tokens"], row["attempts"]) == (800, 64, 2)
    assert 10_000 < row["lost_tokens"] < 11_000                             # the prompt and the largest answer
    assert text_experiment.tokens_spent(fake, table, "x") == 3400 + row["lost_tokens"]


def test_two_timeouts_stop_the_run_and_count(fake):
    model, guard, waiting = model_with("timeout", "timeout", "answer")
    table = "lakeshore_context.main.t"
    assert text_experiment.run(fake, table, "x", TASKS[:1], model, ["short"], guard=guard) == 0
    assert len(waiting) == 1 and text_experiment.tokens_spent(fake, table, "x") > 20_000
    assert text_experiment.read(fake, table, "x", 8000) == []
    assert text_experiment.run(fake, table, "x", TASKS[:1], model, ["short"], guard=guard) == 1


# ------------------------------------------------------------------------------- the daily limit
def test_the_daily_limit_stops_at_once_and_loses_nothing(fake):
    """Status 400 with this text means: come back tomorrow. No retry, every answer saved, no lost tokens."""
    sent, limit = [], [2]

    def post(url, **request):
        sent.append(request["json"])
        if len(sent) > limit[0]:
            text = '{"error_code": "BAD_REQUEST", "message": "You have hit your free daily limit."}'
            return types.SimpleNamespace(status_code=400, headers={}, text=text)
        reply = {"choices": [{"message": {"content": "1 = 5"}, "finish_reason": "stop"}],
                 "usage": {"prompt_tokens": 2500, "completion_tokens": 900}}
        return types.SimpleNamespace(status_code=200, headers={}, text="", json=lambda: reply)
    guard = text_experiment.TimeoutGuard(post)
    client = types.SimpleNamespace(config=types.SimpleNamespace(host="https://example.com", authenticate=dict))
    model = {"m": models.Model("m", client=client, post=guard, sleep=lambda s: None)}

    def go():
        return text_experiment.run(fake, "lakeshore_context.main.t", "x", TASKS[:1], model, ARMS, guard=guard,
                                   options=ch04_design.OPTIONS, whole_tasks=True, save_every=1)
    assert go() == 2 and len(sent) == 3
    assert text_experiment.tokens_spent(fake, "lakeshore_context.main.t", "x") == 6800
    limit[0] = 99
    assert go() == 3 and go() == 0 and len(sent) == 6
    assert {k: v for k, v in sent[0].items() if k != "messages"} == {
        "model": "m", "max_tokens": 8000, "temperature": 0.7, "reasoning_effort": "medium"}


# ------------------------------------------------------------------------------- the token budget
class ShopSpark(test_agent.FakeSpark):
    """The tables of the shop and the documents, for the notebook on the budget."""
    conf = types.SimpleNamespace(set=lambda *_: None)

    def sql(self, text):
        return test_agent.Frame([("lakeshore_context",)]) if text == "SHOW CATALOGS" else super().sql(text)


def test_the_budget_notebook(monkeypatch, capsys):
    """The outputs that Chapter 4 prints: the element over its budget, and the answers a limit would cut."""
    shop = ShopSpark(local_shop.connect(), test_agent.texts.chunk_rows())
    path = NOTEBOOK.with_name("04-token-budget.py")
    assert "free half" in run_notebook(path, shop, monkeypatch, FakeModel)
    out = capsys.readouterr().out
    assert re.findall(r"(.+?)  .*OVER", out) == ["tool results"]
    assert "cap   200: 129 of 251 answers cut, 51%" in out and "largest 938" in out
    assert run_notebook(path, shop, monkeypatch, FakeModel, call_models="yes") == "Done."
    assert capsys.readouterr().out.count("12 of 12  stop") == 3


def test_every_element_of_the_staged_run_has_a_budget():
    shop = ShopSpark(local_shop.connect(), test_agent.texts.chunk_rows())
    places = types.SimpleNamespace(name=lambda schema: f"lakeshore_context.{schema}")
    messages, specs = token_budget.staged_run(
        shop, places, lambda query: [{"chunk_id": "D01-04", "text": "x", "score": 1}], token_budget.DETOUR)
    assert set(token_budget.anatomy.estimate(messages[:-1], specs)) == set(token_budget.BUDGET)
    assert "Only the first 100 rows." in messages[3]["content"] and "2026-06-27" in messages[5]["content"]


def test_token_budget_and_pairs(fake):
    model = {"m": FakeModel("m")}
    new = text_experiment.run(fake, "lakeshore_context.main.t", "x", TASKS, model, ARMS, token_budget=60_000)
    assert 0 < new < 10
    assert text_experiment.tokens_spent(fake, "lakeshore_context.main.t", "x") <= 60_000
    text_experiment.run(fake, "lakeshore_context.main.t", "x", TASKS, model, ARMS, max_calls=5 - new)
    rows = fake.sql("SELECT DISTINCT task_id, arm FROM lakeshore_context.main.t").collect()
    assert len(rows) == 5 and len({r[0] for r in rows}) == 1               # one whole sheet before the next


def test_no_sheet_starts_that_cannot_be_finished(fake):
    model = {"m": FakeModel("m")}
    new = text_experiment.run(fake, "lakeshore_context.main.t", "x", TASKS, model, ARMS, token_budget=200_000,
                              whole_tasks=True)
    assert new == 5
    assert text_experiment.run(fake, "lakeshore_context.main.t", "y", TASKS, model, ARMS, token_budget=100_000,
                               whole_tasks=True) == 0


def test_lost_answers_are_counted():
    reply = {"text": "1 = 5", "completion_tokens": 10, "finish_reason": "length"}
    rows = text_experiment.score(TASKS[0], reply, 8000)
    assert [r["status"] for r in rows] == ["answered"] + ["cut"] * 11
    assert {r["status"] for r in text_experiment.score(TASKS[0], {**reply, "finish_reason": "stop"}, 8000)} == {
        "answered", "missing"}
