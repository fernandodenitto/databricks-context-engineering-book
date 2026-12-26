"""Chapter 10: the data and the questions, the two arms, the runner, the router, and the notebook with fakes."""

import json
import re
import sys
from datetime import date

import pytest
from fake_tables import ROOT, FakeSpark, run_notebook

CHAPTER = ROOT / "chapters" / "10-up-front-or-just-in-time"
sys.path[:0] = [str(CHAPTER), str(ROOT / "shared"), str(ROOT / "datagen")]

import delivery_arms as arms_of  # noqa: E402
import delivery_cost as cost  # noqa: E402
import router  # noqa: E402
from ctxlab import delivery  # noqa: E402
from ctxlab.agent import ScriptedModel, ToolError  # noqa: E402
from ctxlab.models import ModelUnavailable  # noqa: E402

ROWS = arms_of.table_rows()
QUESTIONS = arms_of.questions(ROWS)
TRUTHS = {"D01": 69, "D04": 178, "D09": 702, "D11": 595, "D13": "Ridgeline 4P Tent", "D15": 1795, "D16": 1493}


# ---------------------------------------------------------------------------------- data and arms
def test_the_table_and_the_questions_as_printed():
    assert len(ROWS) == 120 and len(arms_of.as_csv(ROWS)) == 4734
    truths = {q["question_id"]: q["truth"] for q in QUESTIONS}
    assert {k: truths[k] for k in TRUTHS} == TRUTHS
    assert [q["kind"] for q in QUESTIONS] == ["lookup"] * 8 + ["several"] * 8


def test_the_best_seller_is_never_a_tie():
    for month in ("2026-04", "2026-06"):
        units = sorted((n for _, _, m, n in ROWS if m == month), reverse=True)
        assert units[0] > units[1]


def test_both_arms_describe_the_table_in_the_same_words():
    pasted, tool = arms_of.pasted_table(None, ROWS), arms_of.query_tool(None, None)
    assert pasted.instructions.startswith(tool.instructions)
    assert pasted.instructions[len(tool.instructions):] == "\n\nThe whole table:\n" + arms_of.as_csv(ROWS)
    assert pasted.options == tool.options


@pytest.fixture
def spark():
    fake = FakeSpark()
    fake.con.execute("CREATE SCHEMA lakeshore_context.lab")
    fake.createDataFrame(ROWS, arms_of.COLUMNS).write.mode("overwrite").saveAsTable(
        "lakeshore_context.lab.units_by_month")
    return fake


def test_the_tool_reads_one_table(monkeypatch):
    sent = []
    monkeypatch.setattr(arms_of, "run_read_only", lambda s, q, schema, max_rows: sent.append(q) or [(69,)])
    run_sql = arms_of.make_query(None, "c.lab")
    assert run_sql("SELECT units FROM units_by_month;") == {"rows": [[69]]}
    run_sql("WITH a AS (SELECT * FROM units_by_month) SELECT SUM(units) FROM a")
    run_sql("SELECT SUM(units) FROM Units_By_Month u WHERE month IN ('2026-04', '2026-05') GROUP BY category, month")
    for query in ("SELECT * FROM ch10_delivery", "SELECT 1 FROM units_by_month JOIN lab.answers ON true",
                  "SELECT * FROM units_by_month, ch10_delivery", "SELECT * FROM units_by_month AS u, lab.answers a"):
        with pytest.raises(ToolError):
            run_sql(query)
    assert len(sent) == 3


def test_the_daily_limit_in_a_query_is_no_failure_of_the_tool(monkeypatch):
    def refuse(*_, **__):
        raise RuntimeError("HTTP 400: you have hit your free daily limit")
    monkeypatch.setattr(arms_of, "run_read_only", refuse)
    with pytest.raises(ModelUnavailable):
        arms_of.make_query(None, "c.lab")("SELECT units FROM units_by_month")


# ------------------------------------------------------------------------------------- scoring
def test_reading_an_answer():
    assert delivery.final_answer("The sum is 12.\n**ANSWER: 1,493**") == "1,493"
    assert delivery.final_answer("1493") is None
    assert delivery.is_right(1493, "1,493") and not delivery.is_right(1493, "1493 or 1494")
    assert delivery.is_right(1795, delivery.final_answer("ANSWER: 1\u202f795"))
    assert not delivery.is_right(1795, delivery.final_answer("ANSWER: 1 1795"))
    assert delivery.is_right("Ridgeline 4P Tent", delivery.final_answer("ANSWER: Ridgeline\u00a04P Tent"))
    assert delivery.is_right("Ridgeline 4P Tent", "ridgeline 4p tent") and not delivery.is_right(69, None)


# --------------------------------------------------------------------------------- the notebook
class FakeModel:
    """Adds rows badly when the table is pasted. With the tool it asks once and copies the result."""

    calls, limit = 0, None

    def __init__(self, name):
        self.name = name

    def ask(self, messages, tools=None, **_):
        if FakeModel.limit is not None and FakeModel.calls >= FakeModel.limit:
            raise ModelUnavailable("the free daily limit is used up")
        FakeModel.calls += 1
        reply = {"text": "", "tool_calls": [], "finish_reason": "stop", "seconds": 1.0, "attempts": 1,
                 "prompt_tokens": sum(len(m["content"] or "") for m in messages) // 4, "completion_tokens": 50}
        if messages[0]["content"] == router.ROUTER:
            return {**reply, "text": "documents"}
        asked = next(m["content"] for m in messages if m["role"] == "user")
        truth = next(q for q in QUESTIONS if q["question"] == asked)
        if tools and messages[-1]["role"] == "user":
            return {**reply, "tool_calls": [{"id": "c1", "type": "function", "function": {
                "name": "run_sql", "arguments": '{"query": "SELECT units FROM units_by_month"}'}}]}
        wrong = not tools and truth["kind"] == "several"
        return {**reply, "text": f"ANSWER: {0 if wrong else truth['truth']}"}


def run(spark, monkeypatch, **widgets):
    return json.loads(run_notebook(CHAPTER / "10-up-front-or-just-in-time.py", spark, monkeypatch, FakeModel, **widgets))


@pytest.fixture
def fake(monkeypatch):
    FakeModel.calls, FakeModel.limit = 0, None
    monkeypatch.setattr(arms_of, "run_read_only", lambda *_, **__: [(1,)])
    return FakeSpark()


def test_offline_calls_no_model(fake, monkeypatch):
    assert run(fake, monkeypatch) == {} and FakeModel.calls == 0


def test_the_run_stops_in_the_middle_of_a_question_and_resumes(fake, monkeypatch):
    FakeModel.limit = 20
    first = run(fake, monkeypatch, stage="delivery")
    assert first["p"] is None and first["pairs"] < 16
    FakeModel.limit = None
    second = run(fake, monkeypatch, stage="delivery")
    assert second["pairs"] == 16 and second["tool used fewer tokens"] == 16
    assert second["right only with the tool"] == 8 and second["right only when pasted"] == 0
    calls = FakeModel.calls
    assert run(fake, monkeypatch, stage="delivery")["new"] == 0 and FakeModel.calls == calls


def test_a_broken_run_still_counts_its_tokens(spark):
    class Once:
        name, asked = "once", 0

        def ask(self, messages, **_):
            self.asked += 1
            if self.asked > 1:
                raise ModelUnavailable("limit")
            return {"text": "", "prompt_tokens": 100, "completion_tokens": 10, "seconds": 0.1, "finish_reason": "x",
                    "tool_calls": [{"id": "1", "function": {"name": "run_sql", "arguments": "{}"}}]}
    arms = {"query_tool": lambda m: arms_of.query_tool(m, lambda query: "x")}
    delivery.run(spark, "lakeshore_context.lab.t", "n", QUESTIONS[:1], Once(), arms, 100, 10_000)
    assert [tuple(r) for r in spark.sql("SELECT status, prompt_tokens FROM lakeshore_context.lab.t").collect()] == [
        ("broken off", 100)]


def test_the_budget_stops_before_a_question(spark, capsys):
    arms = {"pasted_table": lambda m: arms_of.pasted_table(m, ROWS)}
    model = ScriptedModel()
    assert delivery.run(spark, "lakeshore_context.lab.t", "n", QUESTIONS, model, arms, 2000, 3000) == 0
    assert "could pass 3,000" in capsys.readouterr().out and not model.seen


def test_the_router_stage(fake, monkeypatch):
    FakeModel.limit = 30
    assert run(fake, monkeypatch, stage="router")["routed"] == 30
    FakeModel.limit = None
    out = run(fake, monkeypatch, stage="router")
    assert out["routed"] == 48 and out["dev"] == [6, 24] and out["test"] == [6, 24]


# ------------------------------------------------------------------------------ router and cost
def test_the_rules_as_printed():
    assert router.check(router.route_by_rules, "dev")[:2] == (24, 24)
    right, asked, wrong = router.check(router.route_by_rules, "test")
    assert (right, asked) == (19, 24) and wrong == {
        ("clarify", "outside"): 2, ("data", "outside"): 1, ("documents", "clarify"): 1, ("documents", "outside"): 1}


def test_what_code_resolves():
    today = date(2026, 3, 15)
    assert router.resolve("Refunds of c00012 last month?", today) == {
        "ids": ["C00012"], "period": (date(2026, 2, 1), date(2026, 2, 28))}
    assert router.resolve("Sales this year", today)["period"] == (date(2026, 1, 1), today)
    assert router.resolve("Do you ship?", today) == {"ids": []}


def test_an_unreadable_route_becomes_a_question():
    class Says(ScriptedModel):
        pass
    assert router.route_by_model(Says("I think data or documents"), "x")[:2] == ("clarify", False)
    assert router.route_by_model(Says(""), "x")[:2] == ("clarify", False)
    assert router.route_by_model(Says("Data"), "x")[:2] == ("data", True)


def test_an_unreadable_route_is_never_right(fake, monkeypatch):
    monkeypatch.setattr(router, "route_by_model", lambda model, message: ("clarify", False, 10))
    out = run(fake, monkeypatch, stage="router")
    assert out["unreadable"] == 48 and out["dev"] == [0, 24] and out["test"] == [0, 24]


def test_the_cost_table_as_printed():
    assert [cost.pasted(120, q) for q in (1, 5, 20)] == [1340, 7300, 38200]
    assert [cost.fetched(q) for q in (1, 5, 20)] == [500, 5300, 63200]


def test_the_sizes_of_the_elements_as_printed():
    import business_facts
    import raw_tables
    import texts
    from ctxlab import notebook, tools

    def table(name, comments):
        about, notes = business_facts.COMMENTS[name]
        columns = [dict(zip(("name", "type"), c.split(" "))) for c in raw_tables.SCHEMAS[name].split(", ")]
        return notebook.table_as_text({"name": name, "comment": about, "columns": [
            {**c, "comment": notes.get(c["name"])} for c in columns]}, comments)

    tokens = lambda *parts: sum(len(p) for p in parts) // 4                                # noqa: E731
    documents = texts.document_rows()
    orders = raw_tables.make_raw_tables(arms_of.shop.generate_shop())["ord_hdr"]
    assert [tokens(tools.INSTRUCTIONS), tokens(*(table(t, False) for t in tools.TABLES)),
            tokens(*(table(t, True) for t in tools.TABLES)), tokens("\n".join(d["title"] for d in documents)),
            tokens(*(d["content"] for d in documents)),
            tokens(*(",".join(map(str, r)) for r in orders))] == [75, 205, 676, 51, 3331, 30750]


def test_no_model_name_in_the_chapter():
    for path in CHAPTER.glob("*.py"):
        assert not re.search(r"system\.ai|databricks-gte", path.read_text(encoding="utf-8")), path
