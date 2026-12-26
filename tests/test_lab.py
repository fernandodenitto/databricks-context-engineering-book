"""The toolbox: guard, scorer, statistics, retries, resume. No workspace needed."""

import json
import types

import local_shop  # noqa: F401  (puts the folders on the path)
import pytest

from ctxlab import experiment, models, scoring, sql, stats


# ------------------------------------------------------------------------------- SQL guard
@pytest.mark.parametrize("good", [
    "SELECT 1", "with a as (select 1) select * from a", "SELECT replace(x, 'drop table', '') FROM t",
    "SELECT 1 -- delete this later", "SELECT `update` FROM t"])
def test_reads_pass(good):
    assert sql.check_read_only(good) == good


@pytest.mark.parametrize("bad", [
    "DROP TABLE t", "SELECT 1; DROP TABLE t", "WITH a AS (SELECT 1) INSERT INTO t SELECT * FROM a",
    "SELECT ai_query('m', 'x')", "SELECT secret('a', 'b')", "SELECT * FROM system.billing.usage",
    "", "SELECT * FROM read_files('/Volumes/x')"])
def test_everything_else_is_blocked(bad):
    with pytest.raises(sql.NotAllowed):
        sql.check_read_only(bad)


def test_extract_sql():
    assert sql.extract_sql("Here:\n```sql\nSELECT 1;\n```") == "SELECT 1"
    assert sql.extract_sql("SELECT 1 ;") == "SELECT 1"
    assert sql.extract_sql("CANNOT_ANSWER: no cost column") is None


def test_uses_table():
    assert sql.uses_table("SELECT * FROM Sales_Export", "sales_export")
    assert not sql.uses_table("SELECT 'sales_export'", "sales_export")
    assert not sql.uses_table(None, "sales_export")


# ---------------------------------------------------------------------------------- scorer
@pytest.mark.parametrize("truth, rows, options, expected", [
    ([(5,)], [(5,)], {}, True),
    ([(5,)], [(5.0,)], {}, True),
    ([(5,)], [("5",)], {}, True),
    ([(5,)], [(6,)], {}, False),
    ([(5,)], [], {}, False),
    ([(5,)], [(None,)], {}, False),
    ([(100.10,)], [(100.104,)], {}, True),
    ([(100.10,)], [(100.12,)], {}, False),
    ([(12.5,)], [(12.4637,)], {"decimals": 1}, True),
    ([(12.5,)], [(0.125,)], {"decimals": 1}, False),
    ([("Tent",)], [("tent", 42)], {}, True),
    ([("web", 1.0), ("phone", 2.0)], [("P", 2), ("W", 1)], {}, True),
    ([("web", 1.0), ("phone", 2.0)], [("P", 1), ("W", 2)], {}, False),
    ([("a",), ("b",)], [("b",), ("a",)], {}, True),
    ([("a",), ("b",)], [("b",), ("a",)], {"ordered": True}, False),
    ([("a",), ("b",)], [("a",), ("b",), ("c",)], {}, False),
])
def test_is_correct(truth, rows, options, expected):
    assert scoring.is_correct(truth, rows, **options) is expected


# ------------------------------------------------------------------------------ statistics
def test_mcnemar():
    assert stats.mcnemar_exact(0, 0) == 1.0
    assert stats.mcnemar_exact(5, 5) == 1.0
    assert stats.mcnemar_exact(0, 6) == pytest.approx(0.03125)      # 2 / 2**6
    assert stats.mcnemar_exact(6, 0) == stats.mcnemar_exact(0, 6)


def test_pairs_needed_matches_the_published_table():
    assert stats.pairs_needed(0.30, 0.10) == 234
    assert stats.pairs_needed(0.20, 0.15) == 68
    assert stats.pairs_needed(0.05, 0.10) is None


def test_bootstraps():
    a, b = [0] * 50 + [1] * 50, [1] * 20 + [0] * 30 + [1] * 50
    centre, low, high = stats.paired_bootstrap(a, b)
    assert centre == pytest.approx(0.2) and low < 0.2 < high
    clusters = [i // 10 for i in range(100)]
    _, wide_low, wide_high = stats.cluster_bootstrap(a, b, clusters)
    assert wide_high - wide_low > high - low
    assert stats.design_effect(a, b, clusters) > 2
    assert stats.design_effect(a, a, clusters) == 1.0


# ----------------------------------------------------------------------------- model calls
def reply(status, body=None, headers=None):
    return types.SimpleNamespace(status_code=status, json=lambda: body, text=json.dumps(body),
                                 headers=headers or {})


OK = {"choices": [{"message": {"content": [{"type": "reasoning"}, {"type": "text", "text": "hi"}]}}],
      "usage": {"prompt_tokens": 7, "completion_tokens": 2}}
CLIENT = types.SimpleNamespace(config=types.SimpleNamespace(host="https://example.com",
                                                            authenticate=lambda: {}))


def fake_model(answers, waits):
    answers = iter(answers)
    return models.Model("m", CLIENT, retries=3, post=lambda *a, **k: next(answers), sleep=waits.append)


def test_retry_after_429():
    waits = []
    out = fake_model([reply(429, "slow", {"Retry-After": "9"}), reply(200, OK)], waits).ask([])
    assert (out["text"], out["prompt_tokens"], out["attempts"]) == ("hi", 7, 2)
    assert 9.0 in waits


def test_gives_up_and_says_so():
    with pytest.raises(models.ModelUnavailable):
        fake_model([reply(429, "slow")] * 3, []).ask([])
    with pytest.raises(ValueError):
        fake_model([reply(400, "bad")], []).ask([])


def test_daily_limit_is_a_stop_not_an_error():
    """The platform reports the daily quota as a 400, which would otherwise look like our mistake."""
    text = "Sorry, you have hit your free daily limit. Please come back again tomorrow."
    with pytest.raises(models.ModelUnavailable):
        fake_model([reply(400, text)], []).ask([])


# ------------------------------------------------------------------------------ experiment
def test_plan_keeps_pairs_together():
    calls = experiment.plan(["q1", "q2"], ["m"], ["a", "b", "c"], 2)
    assert len(calls) == 12 and len(set(calls)) == 12
    assert {c[2] for c in calls[:3]} == {"a", "b", "c"} and {c[0] for c in calls[:3]} == {"q1"}


def test_refusals():
    base = {"truth": [(1,)], "decimals": 2, "is_ordered": False}
    assert not experiment.score(None, base, "CANNOT_ANSWER", "a.b", "d")["is_correct"]
    assert experiment.score(None, {**base, "truth": None}, "CANNOT_ANSWER", "a.b", "d")["is_correct"]
    assert experiment.score(None, base, "DROP TABLE t", "a.b", "d")["status"] == "blocked"


@pytest.mark.parametrize("statement", [
    r"SELECT r'\', ai_query('m', 'x'), ' '",              # a raw string must not hide what follows
    r'SELECT R"\", ai_query("m", "x"), " "',
    "SELECT 1 -- note\r, ai_query('m', 'x')",             # a carriage return ends a comment too
    "SELECT $$ ' $$, ai_query(1), $$ ' $$",
    "SELECT * FROM IDENTIFIER('lab.answers')",
])
def test_nothing_hides_from_the_check(statement):
    with pytest.raises(sql.NotAllowed):
        sql.check_read_only(statement)


@pytest.mark.parametrize("statement", [
    r"SELECT count(*) FROM rvw WHERE txt RLIKE r'\bdrop\b'",
    "SELECT 'over', 'Peter''s update; drop' AS note FROM cst",
    r"SELECT 'it\'s a drop' FROM cst",
])
def test_words_inside_text_are_fine(statement):
    assert sql.check_read_only(statement) == statement
