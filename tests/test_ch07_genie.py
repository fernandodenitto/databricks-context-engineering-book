"""Chapter 7: the steps of the agent, its SQL, and the notebook with a fake Genie. No workspace."""

import json
import re
import sys
import types

import pytest
from local_shop import ROOT, run
from local_workspace import LocalSpark, Rows, run_notebook

FOLDER = ROOT / "chapters" / "07-curating-genie-agents"
sys.path.insert(0, str(FOLDER))

import bank  # noqa: E402
import business_facts  # noqa: E402
import curation  # noqa: E402
import genie_client  # noqa: E402
import raw_tables  # noqa: E402
import shop  # noqa: E402
from ctxlab import measuring  # noqa: E402
from ctxlab.scoring import is_correct  # noqa: E402

NOTEBOOK = FOLDER / "07-curating-genie-agents.py"
BARE, DOCUMENTED = "lakeshore_context.bare", "lakeshore_context.documented"
BANK = bank.build_bank()
DEV = [q for q in bank.usable(BANK) if q["split"] == "dev" and q["truth_sql"]]
BENCHMARKS = [curation.benchmark(n, q, "lakeshore_context.shop", shop.SCHEMAS)
              for n, q in enumerate(bank.pick(DEV, 42))]
SPACES = {s: curation.build_space(s, BARE, DOCUMENTED, BENCHMARKS) for s in curation.RUNS}
SPARK = LocalSpark()


def on_raw(sql):
    """Run SQL written for the raw tables on the local copy.

    from_utc_timestamp reads a time without a zone as UTC. DuckDB has no such function, and the
    translation would turn the clock the wrong way, so the test spells it out after translating."""
    sql = re.sub(r"from_utc_timestamp\(([\w.]+), 'America/Denver'\)", r"denver(\1)", sql)
    return run(SPARK.con, "raw", sql.replace("lakeshore_context.documented.", "raw."))


SPARK.con.execute("CREATE MACRO raw.denver(t) AS t AT TIME ZONE 'UTC' AT TIME ZONE 'America/Denver'")


# ---------------------------------------------------------------------------- the steps
def test_every_step_follows_the_documented_rules():
    for step, space in SPACES.items():
        assert curation.problems(space) == [], step
        assert json.loads(curation.serialize(space)) == space


def test_a_step_adds_one_kind_of_context():
    parts = {s: curation.count_parts(x) for s, x in SPACES.items()}
    changed = lambda a, b: {k for k in parts[a] if parts[a][k] != parts[b][k]}      # noqa: E731
    assert changed("names", "data") == {"tables", "hidden_columns"}
    assert changed("data", "metadata") == set()                 # the same entries, the documented tables
    assert changed("metadata", "expressions") == {"snippets", "join_specs"}
    assert changed("expressions", "examples") == {"examples"}
    assert changed("examples", "text") == {"text"}
    assert SPACES["text"] == SPACES[curation.REPEAT]
    assert changed("metadata", curation.VIEWS) == {"metric_views"}
    for name in ("names", "data"):
        assert DOCUMENTED not in json.dumps(SPACES[name])
    assert BARE not in json.dumps(SPACES["metadata"])


def test_the_decoy_is_only_in_the_first_step():
    assert [s for s, x in SPACES.items() if "sales_export" in json.dumps(x)] == ["names"]


def test_names_exist():
    columns = {t: {c.split(" ")[0] for c in s.split(", ")} for t, s in raw_tables.SCHEMAS.items()}
    assert curation.EVERYTHING == sorted(columns)
    assert set(curation.METRIC_VIEWS) == set(business_facts.METRIC_VIEWS)
    for source in (curation.HIDDEN, curation.MATCHED):
        for table, names in source.items():
            assert set(names) <= columns[table]
    texts = [e["sql"] for e in curation.FILTERS + curation.FIELDS + curation.MEASURES]
    for table, column in re.findall(r"\b([a-z_]+)\.([a-z_]+)\b", " ".join(texts)):
        assert column in columns[table]


@pytest.mark.parametrize("damage, message", [
    (lambda s: s["data_sources"]["tables"].reverse(), "tables are not sorted"),
    (lambda s: s["instructions"]["example_question_sqls"].append(s["instructions"]["example_question_sqls"][0]),
     "share an id"),
    (lambda s: s["data_sources"]["tables"].extend(s["data_sources"]["tables"] * 7), "more than 50 tables"),
    (lambda s: s["config"]["sample_questions"][0].update(id="ABC"), "hexadecimal"),
])
def test_broken_configurations_are_refused(damage, message):
    space = json.loads(json.dumps(SPACES["text"]))
    damage(space)
    with pytest.raises(ValueError, match=message):
        curation.serialize(space)


# ---------------------------------------------------------------------------- the SQL
def filled(entry):
    sql = curation.example(0, entry, DOCUMENTED)["sql"][0]
    for name, _, _, value in entry.get("parameters", []):
        sql = sql.replace(f":{name}", f"DATE '{value}'")
    return sql


@pytest.mark.parametrize("entry", curation.EXAMPLES, ids=lambda e: e["question"][:20])
def test_example_queries_return_rows(entry):
    assert on_raw(filled(entry))


def test_the_net_revenue_example_agrees_with_the_clean_tables():
    clean = run(SPARK.con, "shop", """SELECT c.state, SUM(o.gross_amount - COALESCE(r.amount, 0)) FROM orders o
        JOIN customers c USING (customer_id) LEFT JOIN refunds r USING (order_id) WHERE o.status = 'settled'
        AND o.order_date BETWEEN '2026-04-01' AND '2026-04-30' GROUP BY 1""")
    assert is_correct(clean, on_raw(filled(curation.EXAMPLES[0])), 2, False)


def test_expressions_agree_with_the_clean_tables():
    sql = {e["display_name"]: e["sql"] for e in curation.FILTERS + curation.FIELDS + curation.MEASURES}
    lines = "ord_ln JOIN ord_hdr ON ord_ln.ord_id = ord_hdr.ord_id"
    got = on_raw(f"SELECT {sql['gross revenue']}, {sql['discount given']} FROM {lines} "
                 f"WHERE {sql['settled orders']} AND {sql['order day']} = '2026-05-09'")
    want = run(SPARK.con, "shop", """SELECT SUM(l.line_amount), SUM(l.quantity * l.unit_price * l.discount_pct / 100)
        FROM order_lines l JOIN orders o USING (order_id)
        WHERE o.status = 'settled' AND o.order_date = '2026-05-09'""")
    assert is_correct(want, got, 2, False)
    got = on_raw(f"SELECT {sql['refunded dollars']} FROM rfd WHERE {sql['refund day']} = '2026-05-09'")
    assert is_correct(run(SPARK.con, "shop", "SELECT SUM(amount) FROM refunds WHERE refund_date = '2026-05-09'"),
                      got, 2, False)
    got = on_raw(f"SELECT COUNT(*) FROM cst WHERE {sql['sign-up day']} >= '2026-03-01'")
    assert got == run(SPARK.con, "shop", "SELECT COUNT(*) FROM customers WHERE signup_date >= '2026-03-01'")


def test_net_revenue_as_a_plain_expression_would_be_wrong():
    """Why there is no such measure: joined to the lines, a refund counts once per line."""
    naive = on_raw("""SELECT SUM(l.qty * l.prc * (1 - l.dsc / 100)) - SUM(COALESCE(r.rf_amt, 0)) / 100
        FROM ord_ln l JOIN ord_hdr h USING (ord_id) LEFT JOIN rfd r USING (ord_id) WHERE h.sts = 'S'""")[0][0]
    right = run(SPARK.con, "shop", """SELECT SUM(o.gross_amount - COALESCE(r.amount, 0)) FROM orders o
        LEFT JOIN refunds r USING (order_id) WHERE o.status = 'settled'""")[0][0]
    assert float(naive) < float(right) - 1000


def test_no_example_is_a_question_of_the_bank():
    plain = lambda text: re.sub(r"\W+", " ", text.lower()).strip()                  # noqa: E731
    asked = {plain(q["question"]) for q in BANK}
    assert not asked & {plain(e["question"]) for e in curation.EXAMPLES}
    assert not asked & {plain(q) for q in curation.SAMPLE_QUESTIONS}


def test_benchmark_sql_has_full_names_and_still_gives_the_truth():
    questions = bank.pick(DEV, 42)
    assert {q["split"] for q in questions} == {"dev"}
    for q, b in zip(questions, BENCHMARKS):
        sql = b["answer"][0]["content"][0]
        for table in re.findall(r"\b(?:FROM|JOIN) ([a-z_][\w.]*)", sql):
            assert table.startswith("lakeshore_context.shop."), sql
        local = sql.replace("lakeshore_context.shop.", "shop.")
        assert run(SPARK.con, "raw", local) == run(SPARK.con, "shop", q["truth_sql"])


def test_what_the_benchmark_can_detect():
    """The numbers in HYPOTHESIS.md."""
    assert len({q["template_id"] for q in bank.pick(DEV, 42)}) == 21
    assert [measuring.smallest_difference(42, share) for share in (0.2, 0.3, 0.4, 0.5)] == [20, 24, 28, 32]


# ---------------------------------------------------------------------------- the notebook
def enum(value):
    return types.SimpleNamespace(value=value)


class FakeGenie:
    """Keeps one agent and answers a set number of its benchmark questions, more at each update."""

    def __init__(self, truths, drop=None):
        self.agents, self.runs, self.truths, self.drop, self.updates = {}, {}, truths, drop, 0

    def list_spaces(self, page_token=None):
        if page_token is None:                                    # an empty first page, then the agents
            return types.SimpleNamespace(spaces=None, next_page_token="more")
        return types.SimpleNamespace(next_page_token=None, spaces=[
            types.SimpleNamespace(space_id=i, title=a["title"]) for i, a in self.agents.items()])

    def create_space(self, warehouse_id, serialized_space, *, title, description):
        self.agents["agent-1"] = {"title": title, "space": json.loads(serialized_space)}
        return types.SimpleNamespace(space_id="agent-1")

    def update_space(self, space_id, *, serialized_space):
        self.updates += 1
        self.agents[space_id]["space"] = json.loads(serialized_space)

    def get_space(self, space_id, include_serialized_space=False):
        space = json.loads(json.dumps(self.agents[space_id]["space"]))
        if self.drop:
            space["instructions"].pop(self.drop, None)
        return types.SimpleNamespace(serialized_space=json.dumps(space))

    def genie_create_eval_run(self, space_id, *, benchmark_question_ids=None):
        run_id = f"run-{len(self.runs) + 1}"
        self.runs[run_id] = (benchmark_question_ids, 10 + 5 * len(self.runs))
        return types.SimpleNamespace(eval_run_id=run_id, eval_run_status=enum("RUNNING"))

    def genie_get_eval_run(self, space_id, run_id):
        return types.SimpleNamespace(eval_run_id=run_id, eval_run_status=enum("DONE"))

    def genie_list_eval_results(self, space_id, run_id, page_token=None):
        ids = self.runs[run_id][0]
        part = ids[:20] if page_token is None else ids[20:]
        return types.SimpleNamespace(next_page_token="2" if page_token is None else None, eval_results=[
            types.SimpleNamespace(result_id=i, benchmark_question_id=i, status=enum("DONE")) for i in part])

    def genie_get_eval_result_details(self, space_id, run_id, result_id):
        ids, right = self.runs[run_id]
        good = ids.index(result_id) < right
        sql = self.truths[result_id] if good else "SELECT -1"
        return types.SimpleNamespace(
            assessment=enum("GOOD" if good else "BAD"),
            assessment_reasons=None if good else [enum("SINGLE_CELL_DIFFERENCE")],
            actual_response=[types.SimpleNamespace(response="A sentence.", response_type=enum("TEXT")),
                             types.SimpleNamespace(response=sql, response_type=enum("SQL"))])


class GenieSpark(LocalSpark):
    """LocalSpark, plus the table of this chapter."""

    def sql(self, text):
        if re.match(r"SELECT \* FROM \S+\.genie_answers", text):
            return Rows(self.saved)
        return super().sql(text)


def literal(rows):
    """A query that returns these rows, standing in for a right answer of Genie."""
    cell = lambda v: str(v) if isinstance(v, (int, float)) or re.fullmatch(r"-?[\d.]+", str(v)) else f"'{v}'"  # noqa: E731
    return " UNION ALL ".join("SELECT " + ", ".join(cell(v) for v in row) for row in rows)


@pytest.fixture
def workspace(monkeypatch):
    truths = {b["id"]: literal(run(SPARK.con, "shop", q["truth_sql"])) for b, q in zip(BENCHMARKS, bank.pick(DEV, 42))}
    fake = types.SimpleNamespace(genie=FakeGenie(truths), warehouses=types.SimpleNamespace(
        list=lambda: [types.SimpleNamespace(id="warehouse-1")]))
    sdk = types.ModuleType("databricks.sdk")
    sdk.WorkspaceClient = lambda: fake
    monkeypatch.setitem(sys.modules, "databricks", types.ModuleType("databricks"))
    monkeypatch.setitem(sys.modules, "databricks.sdk", sdk)
    monkeypatch.setattr(genie_client.time, "sleep", lambda _: None)
    return fake


def test_the_notebook_runs_two_steps_and_continues(workspace):
    spark = GenieSpark()
    names = run_notebook(spark, path=NOTEBOOK)
    out = json.loads(names["exit"])
    assert [s["step"] for s in out["steps"]] == ["names", "data"]
    assert [s["right"] for s in out["steps"]] == [10, 15] == [s["good"] for s in out["steps"]]
    assert (out["pairs"][0]["only_A"], out["pairs"][0]["only_B"]) == (0, 5)
    out = json.loads(run_notebook(spark, path=NOTEBOOK, max_runs=6)["exit"])
    assert [s["step"] for s in out["steps"]] == curation.RUNS and len(spark.saved) == 8 * 42
    assert len(workspace.genie.agents) == 1 and workspace.genie.updates == 7
    assert sum("p_holm" in p for p in out["pairs"]) == len(curation.TESTED) == 6
    assert len(workspace.genie.runs) == 8
    run_notebook(spark, path=NOTEBOOK)
    assert len(workspace.genie.runs) == 8                         # nothing left to ask


def test_zero_runs_ask_nothing(workspace):
    out = json.loads(run_notebook(GenieSpark(), path=NOTEBOOK, max_runs=0)["exit"])
    assert out == {"steps": [], "pairs": []} and not workspace.genie.agents


def test_a_dropped_setting_stops_the_step(workspace):
    workspace.genie.drop, spark = "sql_snippets", GenieSpark()
    with pytest.raises(RuntimeError, match="step expressions"):
        run_notebook(spark, path=NOTEBOOK, max_runs=8)
    assert {r["step"] for r in spark.saved} == {"names", "data", "metadata"}


def test_an_unfinished_run_is_not_saved(workspace):
    workspace.genie.genie_get_eval_run = lambda _, r: types.SimpleNamespace(
        eval_run_id=r, eval_run_status=enum("EVALUATION_TIMEOUT"))
    spark = GenieSpark()
    with pytest.raises(RuntimeError, match="nothing saved"):
        run_notebook(spark, path=NOTEBOOK)
    assert spark.saved == []
