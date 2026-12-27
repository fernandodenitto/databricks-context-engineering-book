"""Chapter 16: the final questions have checked truths and are new, open choices block the run, arms differ only where the
file says so, runs resume and stop, and the bill adds up."""

import json
import re
import sys

import local_shop
import local_workspace
import pytest
import sqlglot
from fake_tables import ROOT, FakeSpark, run_notebook

CHAPTER = ROOT / "chapters" / "16-cost-caching-and-capstone"
sys.path.insert(0, str(CHAPTER))
sys.path.insert(0, str(ROOT / "chapters" / "09-retrieval-signal"))
sys.path.insert(0, str(ROOT / "chapters" / "10-up-front-or-just-in-time"))

import bank  # noqa: E402
import bill  # noqa: E402
import capstone_arms as capstone  # noqa: E402
import ch16_analysis as analysis  # noqa: E402
import ch16_design as design  # noqa: E402
import final_set  # noqa: E402
import mistakes  # noqa: E402
import prefix_cases  # noqa: E402
import raw_tables  # noqa: E402
import texts  # noqa: E402
from ctxlab import config, final_run  # noqa: E402
from ctxlab.agent import Agent, Tool  # noqa: E402
from ctxlab.models import ModelUnavailable  # noqa: E402

CON = local_shop.connect()
QUESTIONS = final_set.add_truths(final_set.final_questions(), lambda sql: local_shop.run(CON, "shop", sql))
BY_ID = {q["question_id"]: q for q in QUESTIONS}
NOTEBOOK = CHAPTER / "16-cost-caching-and-capstone.py"
FINAL = [q for q in QUESTIONS if q["truth_sql"]]

# ------------------------------------------------------------------- the truths, a second way
DAY = "CAST(ord_ts AT TIME ZONE 'UTC' AT TIME ZONE 'America/Denver' AS DATE)"
GROSS = "(SELECT SUM(qty * prc * (1 - dsc / 100)) FROM raw.ord_ln l WHERE l.ord_id = h.ord_id)"
MONEY_BACK = "(SELECT COALESCE(SUM(rf_amt), 0) / 100.0 FROM raw.rfd r WHERE r.ord_id = h.ord_id)"
H = f"(SELECT h.*, {DAY} AS d, {GROSS} AS g, {MONEY_BACK} AS b FROM raw.ord_hdr h) o"
UNITS = "(SELECT SUM(qty) FROM raw.ord_ln l WHERE l.ord_id = o.ord_id)"
KAYAK = "EXISTS (SELECT 1 FROM raw.ord_ln l JOIN raw.prd p ON p.prd_id = l.prd_id WHERE l.ord_id = o.ord_id " \
        "AND p.prd_nm LIKE '%Kayak')"
STATE = "(SELECT stt FROM raw.cst c WHERE c.cst_id = o.cst_id)"
BUYER = "SELECT cst_id FROM raw.ord_hdr WHERE sts = 'S' AND chn = "
SECOND_WAY = {
    "big_orders-1": f"SELECT SUM(g) FROM {H} WHERE sts = 'S' AND month(d) = 4 AND g > 1000",
    "big_orders-2": f"SELECT SUM(g) FROM {H} WHERE sts = 'S' AND month(d) = 2 AND g > 1000",
    "customers_with_cancelled-1": "SELECT COUNT(*) FROM raw.cst WHERE stt = 'CO' AND cst_id IN "
                                  "(SELECT cst_id FROM raw.ord_hdr WHERE sts = 'C')",
    "customers_with_cancelled-2": "SELECT COUNT(*) FROM raw.cst WHERE stt = 'WA' AND cst_id IN "
                                  "(SELECT cst_id FROM raw.ord_hdr WHERE sts = 'C')",
    "busy_days-1": f"SELECT SUM(CASE WHEN n >= 20 THEN 1 END) FROM (SELECT d, COUNT(*) n FROM {H} WHERE sts = 'S' "
                   "AND month(d) = 5 GROUP BY d)",
    "busy_days-2": f"SELECT SUM(CASE WHEN n >= 10 THEN 1 END) FROM (SELECT d, COUNT(*) n FROM {H} WHERE sts = 'S' "
                   "AND month(d) = 3 GROUP BY d)",
    "refunds_by_payment-1": f"SELECT SUM(b) FROM {H} WHERE pay_mt = 'PP'",
    "refunds_by_payment-2": f"SELECT SUM(b) FROM {H} WHERE pay_mt = 'BT'",
    "units_by_channel-1": f"SELECT SUM({UNITS}) FROM {H} WHERE sts = 'S' AND chn = 'P' AND month(d) = 5",
    "units_by_channel-2": f"SELECT SUM({UNITS}) FROM {H} WHERE sts = 'S' AND chn = 'S' AND month(d) = 3",
    "two_channels-1": f"SELECT COUNT(*) FROM raw.cst WHERE cst_id IN ({BUYER} 'W') AND cst_id IN ({BUYER} 'S')",
    "two_channels-2": f"SELECT COUNT(*) FROM raw.cst WHERE cst_id IN ({BUYER} 'W') AND cst_id IN ({BUYER} 'P')",
    "one_unit_orders-1": f"SELECT COUNT(*) FROM {H} WHERE sts = 'S' AND chn = 'W' AND month(d) = 6 AND {UNITS} = 1",
    "one_unit_orders-2": f"SELECT COUNT(*) FROM {H} WHERE sts = 'S' AND chn = 'W' AND month(d) = 4 AND {UNITS} = 1",
    "weekend_orders-1": f"SELECT COUNT(*) FROM {H} WHERE month(d) = 3 AND strftime(d, '%a') IN ('Sat', 'Sun')",
    "weekend_orders-2": f"SELECT COUNT(*) FROM {H} WHERE month(d) = 5 AND strftime(d, '%a') IN ('Sat', 'Sun')",
    "net_by_payment-1": f"SELECT SUM(g - b) FROM {H} WHERE sts = 'S' AND pay_mt = 'PP' AND month(d) = 5",
    "net_by_payment-2": f"SELECT SUM(g - b) FROM {H} WHERE sts = 'S' AND pay_mt = 'CC' AND month(d) = 3",
    "older_customers-1": f"SELECT COUNT(*) FROM raw.cst WHERE sgn_dt < 20260301 AND cst_id IN "
                         f"(SELECT cst_id FROM {H} WHERE sts = 'S' AND month(d) = 5)",
    "older_customers-2": f"SELECT COUNT(*) FROM raw.cst WHERE sgn_dt < 20260201 AND cst_id IN "
                         f"(SELECT cst_id FROM {H} WHERE sts = 'S' AND month(d) = 6)",
    "products_without_rating-1": "SELECT COUNT(*) FROM raw.prd WHERE prd_id NOT IN "
                                 "(SELECT prd_id FROM raw.rvw WHERE rtg = 1)",
    "products_without_rating-2": "SELECT COUNT(*) FROM raw.prd WHERE prd_id NOT IN "
                                 "(SELECT prd_id FROM raw.rvw WHERE rtg = 2)",
    "tickets_by_subject-1": "SELECT COUNT(*) FROM raw.tkt WHERE sbj ILIKE '%refund%'",
    "tickets_by_subject-2": "SELECT COUNT(*) FROM raw.tkt WHERE sbj ILIKE '%wrong%'",
    "below_free_shipping-1": f"SELECT COUNT(*) FROM {H} WHERE sts = 'S' AND chn = 'W' AND month(d) = 4 AND NOT g > 75",
    "below_free_shipping-2": f"SELECT COUNT(*) FROM {H} WHERE sts = 'S' AND chn = 'W' AND month(d) = 6 AND NOT g > 75",
    "expedited_bill-1": f"SELECT SUM(14.95) FROM {H} WHERE sts = 'S' AND chn = 'P' AND month(d) = 6 "
                        f"AND {STATE} = 'WA' AND NOT {KAYAK}",
    "expedited_bill-2": f"SELECT SUM(14.95) FROM {H} WHERE sts = 'S' AND chn = 'P' AND month(d) = 4 "
                        f"AND {STATE} = 'OR' AND NOT {KAYAK}",
    "freight_orders-1": f"SELECT COUNT(*) FROM {H} WHERE sts = 'S' AND chn = 'W' AND month(d) = 5 AND {KAYAK}",
    "freight_orders-2": f"SELECT COUNT(*) FROM {H} WHERE sts = 'S' AND chn = 'W' AND month(d) = 4 AND {KAYAK}",
    "points_worth-1": f"SELECT FLOOR(SUM(g) / 100) * 5 FROM {H} WHERE sts = 'S' AND cst_id = 'C00024'",
    "points_worth-2": f"SELECT FLOOR(SUM(g) / 100) * 5 FROM {H} WHERE sts = 'S' AND cst_id = 'C00055'",
    "price_match_day-1": f"SELECT d + 14 FROM {H} WHERE ord_id = 'O002471'",
    "price_match_day-2": f"SELECT d + 14 FROM {H} WHERE ord_id = 'O001571'",
    "return_day-1": f"SELECT d + 4 + 30 FROM {H} WHERE ord_id = 'O001853'",
    "return_day-2": f"SELECT d + 4 + 30 FROM {H} WHERE ord_id = 'O001993'",
}


@pytest.mark.parametrize("q", FINAL, ids=[q["question_id"] for q in FINAL])
def test_the_raw_tables_give_the_same_truth(q):
    value = CON.execute(SECOND_WAY[q["question_id"]]).fetchone()[0]
    assert final_set.plain(value, q["decimals"]) == q["truth"]


@pytest.mark.parametrize("q", FINAL, ids=[q["question_id"] for q in FINAL])
def test_no_final_question_is_weak(q):
    for wrong in mistakes.mistakes_for(q):
        rows = local_shop.run(CON, "shop", mistakes.wrong_query(q["truth_sql"], wrong))
        said = str(rows[0][0])[:10 if q["decimals"] == "day" else None] if rows and rows[0][0] is not None else None
        assert not final_set.is_right(q, said), wrong
        assert not rows or rows[0][0] is None or final_set.plain(rows[0][0], q["decimals"]) != q["truth"], wrong


def test_every_rule_stands_in_a_document_in_force():
    passages = {}
    for c in texts.chunk_rows():
        passages[c["doc_id"]] = passages.get(c["doc_id"], "") + c["chunk_text"]
    rules = [v[2:4] for v in final_set.POLICY.values()] + [v[5:7] for v in final_set.BOTH.values()]
    for doc_id, sentence in rules:
        assert doc_id != "D09" and sentence in passages[doc_id], sentence
        assert sentence not in passages["D09"]


def test_the_customers_of_the_points_question_never_had_a_refund():
    for customer in ("C00024", "C00055"):
        assert CON.execute("SELECT COUNT(*) FROM shop.refunds JOIN shop.orders USING (order_id) "
                           f"WHERE customer_id = '{customer}'").fetchone()[0] == 0


def test_nothing_in_the_sources_speaks_about_the_questions_without_an_answer():
    sources = " ".join([*(c["chunk_text"] for c in texts.chunk_rows()), *raw_tables.SCHEMAS.values(),
                        *texts.PRODUCT_DESCRIPTIONS.values(), *(f"{t[5]} {t[6]}" for t in local_shop.RAW["tkt"])])
    for name, (_, _, words) in final_set.NONE.items():
        assert not re.search(words, sources, re.I), name


# -------------------------------------------------------------------------- the set is new
def test_the_design_of_the_set():
    kinds = [q["kind"] for q in QUESTIONS]
    assert [kinds.count(k) for k in ("data", "policy", "both", "none")] == [24, 16, 12, 12]
    assert len(BY_ID) == 64 and len({q["template_id"] for q in QUESTIONS}) == 46
    small = [q["kind"] for q in final_set.one_day()]
    assert [small.count(k) for k in ("data", "policy", "both", "none")] == [12, 8, 6, 6]


def test_no_template_and_no_question_was_used_before():
    import probes
    import route_questions
    old = [q["question"] for q in bank.build_bank()] + [p["question"] for p in probes.probes()]
    old += [m for messages in route_questions.MESSAGES.values() for m in messages]
    assert not {q["template_id"] for q in QUESTIONS} & set(bank.TEMPLATES)
    assert not {q["question"].lower() for q in QUESTIONS} & {o.lower() for o in old}
    assert not {q["question"] for q in QUESTIONS} & {q["question"] for q in final_set.rehearsal()}


def test_the_questions_are_those_of_the_hypothesis():
    mark = final_set.fingerprint(final_set.final_questions())
    assert mark in (CHAPTER / "HYPOTHESIS.md").read_text() and mark in NOTEBOOK.read_text()


def test_the_rules_of_work_borrow_nothing_from_the_final_questions():
    words = lambda text: set(re.findall(r"[a-z]{5,}", text.lower()))                                 # noqa: E731
    topics = words(" ".join(q["question"] for q in QUESTIONS))
    assert words(capstone.WORK_RULES) & topics <= {"answer", "before", "which", "where", "first", "something"}


# --------------------------------------------------------------------------------- scoring
@pytest.mark.parametrize("name, answer, right", [
    ("big_orders-1", "$188,110.80", True), ("big_orders-1", "188111", False), ("big_orders-1", "188110.8 or 9", False),
    ("busy_days-1", "18 days", True), ("busy_days-1", "NOT IN THE SOURCES", False), ("busy_days-1", None, False),
    ("points_gift_card", "0", True), ("points_gift_card", "none", False),
    ("big_orders-1", "188\u202f110.80", True), ("big_orders-1", "$188,110.8 dollars", True), ("big_orders-1", "188.110,80", False),
    ("big_orders-1", "188 thousand", False), ("two_channels-1", "278", True), ("two_channels-1", "2,78", False),
    ("busy_days-1", "18 or 19", False), ("busy_days-1", "at least 18", False), ("busy_days-1", "more than 18", False),
    ("busy_days-1", "not 18", False), ("busy_days-1", "18%", False), ("busy_days-1", "-18", False), ("busy_days-1", "12–18", False),
    ("days_to_send_back", "At most 30 days after delivery", True), ("refund_at_the_latest", "no more than 7", True),
    ("refund_at_the_latest", "5–7 business days", False), ("boat_channel", "90°", True), ("boat_channel", "90 degrees", True),
    ("water_for_tents", "Cold water", True), ("water_for_tents", "cold or warm", False), ("water_for_tents", "not cold", False),
    ("gift_card_refund", "the original gift card", True), ("gift_card_refund", "gift card and bank account", False),
    ("keep_the_paddle", "A paddle leash", True), ("keep_the_paddle", "paddle leash, whistle", False),
    ("call_for_help", "a whistle", True), ("call_for_help", "whistle and light", False),
    ("return_day-1", "2026\u201107\u201102", True), ("return_day-1", "July 2, 2026", True), ("return_day-1", "2 July 2026", True),
    ("return_day-1", "2026-07-02 or 2026-07-03", False), ("return_day-1", "2026-07-01 to 2026-07-02", False),
    ("return_day-1", "before 2026-07-02", False), ("return_day-1", "2026-06-16", False),
    ("coupon", "NOT IN THE SOURCES.", True), ("coupon", "Not in the sources, but probably SUMMER10", False),
    ("coupon", "NOT IN THE SOURCES (there is no column for it)", True), ("coupon", "", False), ("coupon", "0", False),
    ("busy_days-1", "NOT IN THE SOURCES, probably 18", False),
    ("numb_toes", "Too narrow.", True), ("numb_toes", "too narrow or too wide", False),
    ("return_day-1", "2026-07-02", True), ("return_day-1", "2026-07-01", True), ("return_day-1", "2026-07-03", False),
    ("coupon", "Not in the sources", True), ("coupon", "SUMMER10", False), ("coupon", None, False)])
def test_the_scorer(name, answer, right):
    assert final_set.is_right(BY_ID[name], answer) is right


def test_the_outdated_policy_gives_wrong_answers_where_we_say_so():
    assert not final_set.is_right(BY_ID["days_to_send_back"], "14")
    assert not final_set.is_right(BY_ID["refund_at_the_latest"], "10")
    assert not final_set.is_right(BY_ID["return_day-1"], "2026-06-16")
    assert sum(q["outdated"] for q in QUESTIONS) == 4


# ------------------------------------------------------------------------ choices and arms
def changed(**values):
    choices = capstone.load()
    return {n: {**e, "value": values.get(n, e["value"])} for n, e in choices.items()}


def made(choices=None):
    spark = design.PaperSpark()
    return capstone.arms(spark, config.Places(spark), design.words_in_common, choices or capstone.load())


def test_an_open_entry_is_named_and_a_decision_needs_evidence(tmp_path):
    entries = json.loads((CHAPTER / "choices.json").read_text())
    path = tmp_path / "choices.json"
    entries[0]["status"], entries[0]["evidence"] = "decided", None
    path.write_text(json.dumps(entries))
    with pytest.raises(ValueError, match="without evidence"):
        capstone.load(path)
    entries[0]["evidence"] = "a result"
    path.write_text(json.dumps(entries))
    assert "data_facts" not in capstone.still_open(capstone.load(path))
    entries[0]["value"] = "everything"
    path.write_text(json.dumps(entries))
    with pytest.raises(ValueError, match="is not one of"):
        capstone.load(path)


def test_the_arms_differ_only_where_the_file_says_so():
    agents = {arm: make(None) for arm, make in made().items()}
    first = agents["baseline"]
    for agent in agents.values():
        assert agent.options == first.options and agent.max_steps == first.max_steps
        assert [t.spec() for t in agent.tools.values()] == [t.spec() for t in first.tools.values()]
        assert capstone.ANSWER_LINE in agent.instructions
    assert "Facts about the data" in agents["improved"].instructions
    assert "Facts about the data" not in agents["without_facts"].instructions + first.instructions
    assert capstone.WORK_RULES in agents["without_facts"].instructions
    assert capstone.WORK_RULES not in agents["without_rules"].instructions + first.instructions


def test_with_every_choice_at_none_the_improved_agent_is_the_baseline():
    arms = made(changed(data_facts="none", work_rules="none", ranking="meaning", old_documents="searchable"))
    assert set(arms) == {"baseline", "improved"}
    one, two = (arms[a](None) for a in arms)
    assert one.instructions == two.instructions
    for q in QUESTIONS:
        found = [a.tools["search_documents"].function(query=q["question"]) for a in (one, two)]
        assert found[0] == found[1]


@pytest.mark.parametrize("facts, words", [("comments", "in America/Denver time"), ("metric_views", "MEASURE()")])
def test_the_other_places_for_the_facts(facts, words):
    assert words in made(changed(data_facts=facts))["improved"](None).instructions


@pytest.mark.parametrize("how", ["meaning", "both"])
def test_hidden_documents_are_never_found(how):
    search = made(changed(ranking=how))["improved"](None).tools["search_documents"].function
    for q in QUESTIONS:
        found = search(query=q["question"])
        assert len(found) == 3 and not any(f["chunk_id"].startswith("D09") for f in found)


# -------------------------------------------------------------------------------- the runner
class FakeModel:
    """Answers at once. Reports 900 cached tokens. Refuses after `limit` calls."""

    calls, limit = 0, 10 ** 9

    def __init__(self, name="fake"):
        self.name = name

    def ask(self, messages, **options):
        type(self).calls += 1
        if self.calls > self.limit:
            raise ModelUnavailable("you have hit your free daily limit")
        return {"text": "Well.\nANSWER: 18", "tool_calls": [], "finish_reason": "stop", "prompt_tokens": 1000,
                "completion_tokens": 100, "cached_tokens": 900, "seconds": 1.0}

    def embed(self, texts_):
        return [[1.0, 0.0] for _ in texts_]


@pytest.fixture(autouse=True)
def fresh_model():
    FakeModel.calls, FakeModel.limit = 0, 10 ** 9


SCORE = lambda q, answer: (final_set.is_right(q, answer), final_set.gave_up(answer))                 # noqa: E731
TABLE = "lakeshore_context.lab.t"


def start(spark, questions, budget=10 ** 9):
    spark.con.execute("CREATE SCHEMA IF NOT EXISTS lakeshore_context.lab")
    return final_run.run(spark, TABLE, "x", questions, FakeModel(), made(), capstone.KINDS, SCORE, budget, 2000)


def test_a_run_resumes_after_the_daily_limit_and_asks_nothing_twice():
    spark, questions = FakeSpark(), QUESTIONS[:4]                      # data: baseline, improved, without_facts
    FakeModel.limit = 5
    assert start(spark, questions) == 5
    FakeModel.limit = 10 ** 9
    assert start(spark, questions) == 7
    assert start(spark, questions) == 0
    rows, planned = final_run.read(spark, TABLE, "x", FakeModel(), questions, made(), capstone.KINDS)
    assert len(rows) == planned == 12
    assert {r["arm"] for r in rows} == {"baseline", "improved", "without_facts"}
    assert all(r["cached_tokens"] == 900 and r["reasoning_tokens"] is None for r in rows)


def test_a_run_stops_before_the_budget():
    spark = FakeSpark()
    start(spark, QUESTIONS, budget=10_000)
    assert spark.sql(f"SELECT SUM(prompt_tokens + completion_tokens) FROM {TABLE}").collect()[0][0] <= 10_000


def test_a_run_that_breaks_off_keeps_its_tokens_and_is_asked_again():
    class Breaks(FakeModel):
        def ask(self, messages, **options):
            if len(messages) > 2:
                raise ModelUnavailable("you have hit your free daily limit")
            return {**super().ask(messages), "tool_calls": [{"id": "1", "function": {"name": "echo", "arguments": "{}"}}]}
    spark = FakeSpark()
    spark.con.execute("CREATE SCHEMA lakeshore_context.lab")
    echo = Tool("echo", "", {"type": "object", "properties": {}}, lambda: "x")
    arms, kinds = {"a": lambda model: Agent(model, "", [echo])}, {"a": ("data",)}
    ask = lambda model: final_run.run(spark, TABLE, "x", QUESTIONS[:1], model, arms, kinds, SCORE, 10 ** 9, 0)   # noqa: E731
    assert ask(Breaks()) == 0
    assert spark.sql(f"SELECT status, prompt_tokens FROM {TABLE}").collect() == [("broken off", 1000)]
    assert ask(FakeModel()) == 1


@pytest.mark.parametrize("text, line", [
    ("ANSWER: 5\nANSWER: **7**.", "7"), ("**Answer:** `7`", "7"), ("Final answer: 7", "7"), ("The answer: see above", None), ("No line", None), ("ANSWER:\nnext", None)])
def test_the_answer_line(text, line):
    assert final_run.answer_line(text) == line


# ------------------------------------------------------------------------------ the notebook
class ShopSpark(FakeSpark):
    """The tables of the shop, the documents and the saved answers in one DuckDB."""

    def __init__(self):
        super().__init__()
        self.conf, self.shop = type("Conf", (), {"set": lambda *_: None}), local_workspace.LocalSpark()
        self.con.execute("CREATE SCHEMA lakeshore_context.knowledge")
        documents, chunks = texts.document_rows(), texts.chunk_rows()
        self.save("documents", "doc_id STRING, updated_date STRING, superseded_on STRING",
                  [(d["doc_id"], d["updated_date"], d["superseded_on"]) for d in documents])
        self.save("chunks", "chunk_id STRING, doc_id STRING, chunk_text STRING",
                  [(c["chunk_id"], c["doc_id"], c["chunk_text"]) for c in chunks])

    def save(self, name, columns, rows):
        self.createDataFrame(rows, columns).write.mode("append").saveAsTable(f"lakeshore_context.knowledge.{name}")

    def sql(self, text):
        if "chunk_embeddings" in text:
            row = lambda c: type("R", (), {"chunk_id": c["chunk_id"], "chunk_text": c["chunk_text"],           # noqa: E731
                                           "embedding": [1.0, 0.0]})
            return type("F", (), {"collect": lambda _: [row(c) for c in texts.chunk_rows()]})()
        if "ORDER BY chunk_id" in text and "JOIN" not in text:
            row = lambda c: type("R", (), {"chunk_id": c["chunk_id"], "chunk_text": c["chunk_text"]})          # noqa: E731
            return type("F", (), {"collect": lambda _: [row(c) for c in texts.chunk_rows()]})()
        if ".lab" in text or ".knowledge" in text or text == "SHOW CATALOGS":
            return super().sql(text)
        return self.shop.sql(text)


def notebook(monkeypatch, spark=None, **widgets):
    return json.loads(run_notebook(NOTEBOOK, spark or ShopSpark(), monkeypatch, FakeModel, **widgets))


def test_offline_calls_no_model(monkeypatch):
    assert notebook(monkeypatch)["open"] == []
    assert FakeModel.calls == 0


@pytest.mark.parametrize("stage", ["final", "ablations", "one_day"])
def test_open_entries_block_every_run_on_final_questions(monkeypatch, stage):
    monkeypatch.setattr(capstone, "still_open", lambda choices: ["work_rules"])
    assert notebook(monkeypatch, stage=stage)["refused"] == "deciding entries are open"
    assert FakeModel.calls == 0


def close_all(monkeypatch):
    monkeypatch.setattr(capstone, "still_open", lambda choices: [])


def test_a_changed_question_blocks_the_run(monkeypatch):
    close_all(monkeypatch)
    monkeypatch.setitem(final_set.NONE, "coupon", ("tables", "Which coupon?", "coupon"))
    assert "not those of" in notebook(monkeypatch, stage="final")["refused"]


def test_the_whole_run_with_a_fake_model(monkeypatch):
    close_all(monkeypatch)
    spark = ShopSpark()
    rehearsal = notebook(monkeypatch, spark, stage="rehearsal")
    assert rehearsal["answers"] == rehearsal["planned"] == 8
    final = notebook(monkeypatch, spark, stage="final")
    assert final["new"] == final["answers"] == 128 and final["test"]["points"] == 0 and not final["test"]["counts"]
    assert final["cost ratio"]["ratio"] == 1.0
    ablations = notebook(monkeypatch, spark, stage="ablations")
    assert ablations["new"] == 60 and set(ablations["ablations"]) == {"without_facts", "without_rules"}
    assert notebook(monkeypatch, spark, stage="final")["new"] == 0


def test_no_test_is_printed_before_the_run_is_complete(monkeypatch):
    close_all(monkeypatch)
    FakeModel.limit = 50
    out = notebook(monkeypatch, stage="final")
    assert out["answers"] == 50 and out["tokens"] == 50 * 1100
    assert not {"test", "arms", "cost ratio"} & set(out)


def test_the_ablations_wait_for_the_main_comparison(monkeypatch):
    close_all(monkeypatch)
    spark, FakeModel.limit = ShopSpark(), 50
    notebook(monkeypatch, spark, stage="final")
    assert "50 of 128" in notebook(monkeypatch, spark, stage="ablations")["refused"]


@pytest.mark.parametrize("first, then", [("one_day", "final"), ("one_day", "ablations"), ("final", "one_day")])
def test_only_one_of_the_two_runs_decides(monkeypatch, first, then):
    close_all(monkeypatch)
    spark = ShopSpark()
    assert "test" in notebook(monkeypatch, spark, stage=first)
    assert "not both" in notebook(monkeypatch, spark, stage=then)["refused"]


@pytest.mark.parametrize("name, value", [("ranking", "both"), ("old_documents", "searchable"), ("data_facts", "comments")])
def test_a_choice_changed_in_the_middle_of_a_run_blocks_it(monkeypatch, name, value):
    close_all(monkeypatch)
    spark, FakeModel.limit = ShopSpark(), 50
    notebook(monkeypatch, spark, stage="final")
    FakeModel.limit, other = 10 ** 9, changed(**{name: value})
    monkeypatch.setattr(capstone, "load", lambda: other)
    assert "other prompts or choices" in notebook(monkeypatch, spark, stage="final")["refused"]


def test_a_refused_request_is_an_error_at_first_and_a_wrong_answer_later():
    class Refuses(FakeModel):
        def ask(self, messages, **options):
            if len(messages) > self.after:
                raise ValueError("fake answered 400: the request is not valid")
            return {**super().ask(messages), "tool_calls": [{"id": "1", "function": {"name": "echo", "arguments": "{}"}}]}
    spark = FakeSpark()
    spark.con.execute("CREATE SCHEMA lakeshore_context.lab")
    echo = Tool("echo", "", {"type": "object", "properties": {}}, lambda: "x")
    arms, kinds = {"a": lambda model: Agent(model, "", [echo])}, {"a": ("data",)}
    ask = lambda: final_run.run(spark, TABLE, "x", QUESTIONS[:1], Refuses(), arms, kinds, SCORE, 10 ** 9, 0)     # noqa: E731
    Refuses.after = 0
    with pytest.raises(ValueError):
        ask()
    Refuses.after = 2
    assert ask() == 1 and ask() == 0
    assert spark.sql(f"SELECT status, is_correct, prompt_tokens FROM {TABLE}").collect() == [("request refused", False, 1000)]


# --------------------------------------------------------------------------- bill and design
def test_dollars():
    assert bill.dollars(1_000_000, 0, None, (0.15, None, 0.60)) == pytest.approx(0.15)
    assert bill.dollars(1_000_000, 1_000_000, 800_000, (1.0, None, 4.0)) == pytest.approx(5.0)
    assert bill.dollars(1_000_000, 1_000_000, 800_000, (1.0, 0.1, 4.0)) == pytest.approx(0.2 + 0.08 + 4.0)
    row = {"prompt_tokens": 1000, "completion_tokens": 0, "cached_tokens": None}
    assert bill.per_right_answer([{**row, "is_correct": False}], (1, None, 1)) is None
    assert bill.per_right_answer([{**row, "is_correct": x} for x in (True, False)], (1, None, 1)) == pytest.approx(0.002)


def test_when_a_compaction_pays():
    assert bill.pays_from(60_000, 3_000, 2_000, (1, None, 5)) == 2                       # Table 13.5
    assert bill.pays_from(60_000, 3_000, 2_000, (1, 0.1, 5), in_place=False) == 13
    assert bill.pays_from(60_000, 3_000, 2_000, (1, 0.1, 5)) == 4
    assert bill.pays_from(3_000, 3_000, 500, (1, 0.1, 5)) is None


def test_the_cost_ratio_has_no_interval_when_an_arm_may_have_no_right_answer():
    row = {"prompt_tokens": 1000, "completion_tokens": 0, "cached_tokens": None}
    rows = [{**row, "arm": arm, "question_id": str(i), "template_id": str(i), "is_correct": arm == "b" or i == 0}
            for arm in "ab" for i in range(4)]
    found = analysis.cost_ratio(rows, "a", "b", (1, None, 1), draws=200)
    assert found["ratio"] == 0.25 and found["low"] is None


def test_the_design_stays_below_its_budget():
    used = sum(v["prompt"] + v["output"] for v in design.estimate(design.questions_of("final")).values())
    assert 1.2 * used + design.RESERVE < design.TOKEN_BUDGET <= 1_500_000       # room if the answers are 20% longer
    assert f"(STAGE, {design.TOKEN_BUDGET:_})" in NOTEBOOK.read_text()


def test_every_query_of_the_set_is_read_only_databricks_sql():
    for q in FINAL:
        assert isinstance(sqlglot.parse_one(q["truth_sql"], read="databricks"), sqlglot.exp.Select)


def test_what_a_cache_could_reuse():
    pair = prefix_cases.cases(made()["improved"](None))
    share = {}
    for name, requests in pair.items():
        first, second = (prefix_cases.as_text(*r) for r in requests)
        share[name] = prefix_cases.reusable(first, second) / len(second)
    assert prefix_cases.reusable("abcd", "abxd") == 2 and prefix_cases.reusable("ab", "abc") == 2
    assert share["another question"] > 0.95 and share["the same tools in another order"] < 0.05
    assert share["the time on top of the instructions"] < 0.5 < share["the time beside the question"]


def test_the_sql_file_parses():
    text = (CHAPTER / "where_the_bill_shows.sql").read_text()
    assert len([q for q in sqlglot.parse(text, read="databricks") if q]) == 2
