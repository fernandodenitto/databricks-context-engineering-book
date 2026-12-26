"""The agent, its tools and the search, with models that play back a script. No workspace needed."""

import json
import re
import types

import local_shop
import pytest
import raw_tables
import sqlglot
import texts
from ctxlab import agent as agents, anatomy, config, models, search, tools
from ctxlab.agent import Agent, ScriptedModel, Tool

BARE = "lakeshore_context.bare"
echo = Tool("echo", "Say it back.", tools.text_parameter("text", "Any text"), lambda text: f"heard {text}")


# ---------------------------------------------------------------------- a small fake of Spark
class Row(tuple):
    """A tuple whose fields also have names, like a Spark row."""

    def __new__(cls, names, values):
        row = super().__new__(cls, values)
        row.__dict__.update(zip(names, values))
        return row


def type_name(kind):
    """The name that DESCRIBE ... AS JSON gives a type: no precision, and TIMESTAMP is timestamp_ltz."""
    return "timestamp_ltz" if kind == "TIMESTAMP" else kind.split("(")[0].lower()


class Frame:
    def __init__(self, rows, spark=None):
        self.rows, self.spark, self.write = rows, spark, self

    def limit(self, n):
        return Frame(self.rows[:n])

    def collect(self):
        return self.rows

    def mode(self, how):
        assert how == "append"
        return self

    def saveAsTable(self, table):
        self.spark.vectors += [Row(("chunk_id", "text_hash", "model", "embedding"), r) for r in self.rows]


class FakeSpark:
    """The bare tables in DuckDB, and the two queries of ctxlab.search answered in Python."""

    def __init__(self, con=None, chunks=()):
        self.con, self.chunks, self.vectors = con, list(chunks), []

    def createDataFrame(self, rows, schema):
        return Frame(rows, self)

    def sql(self, text):
        described = re.match(r"DESCRIBE TABLE EXTENDED \S+\.(\w+) AS JSON", text)
        if text.startswith(("USE ", "CREATE TABLE IF NOT EXISTS")):
            return Frame([])
        if described:
            columns = [c.split(" ", 1) for c in raw_tables.SCHEMAS[described[1]].split(", ")]
            return Frame([(json.dumps({"table_name": described[1], "columns": [
                {"name": n, "type": {"name": type_name(t)}} for n, t in columns]}),)])
        if "SELECT chunk_id, chunk_text" in text:
            return Frame([Row(("chunk_id", "chunk_text"), (c["chunk_id"], c["chunk_text"])) for c in self.chunks])
        if "chunk_embeddings" in text:
            return Frame(self.search_query(text))
        return Frame(self.run(text))

    def run(self, text):
        """DuckDB reads "at time zone" on a plain timestamp the other way round: say UTC first."""
        self.con.execute("SET search_path = 'raw'")
        there = sqlglot.transpile(text, read="databricks", write="duckdb")[0]
        return self.con.execute(there.replace("AT TIME ZONE 'America/Denver'",
                                              "AT TIME ZONE 'UTC' AT TIME ZONE 'America/Denver'")).fetchall()

    def search_query(self, text):
        stored = {(v.chunk_id, v.text_hash): v for v in self.vectors}
        keys = [(c["chunk_id"], f"hash of {c['chunk_text']}") for c in self.chunks]
        if "IS NULL" in text:
            return [Row(("chunk_id", "text_hash", "chunk_text"), (*k, c["chunk_text"]))
                    for k, c in zip(keys, self.chunks) if k not in stored]
        return [Row(("chunk_id", "chunk_text", "embedding"),
                    (k[0], c["chunk_text"], stored[k].embedding if k in stored else None))
                for k, c in zip(keys, self.chunks)]


@pytest.fixture(scope="module")
def spark():
    return FakeSpark(local_shop.connect())


@pytest.fixture(scope="module")
def shop_tools(spark):
    found = [{"chunk_id": "D01-01", "text": "Return window: 30 days.", "score": 0.9}]
    return {t.name: t for t in tools.make_tools(spark, BARE, lambda query: found)}


# ----------------------------------------------------------------------------------- the loop
def test_a_tool_and_then_an_answer():
    model = ScriptedModel(("echo", '{"text": "hi"}'), "It said hi.")
    result = Agent(model, "Be brief.", [echo]).run("Say hi")
    assert (result.answer, result.stopped, len(result.steps)) == ("It said hi.", "answered", 2)
    assert [m["role"] for m in result.messages] == ["system", "user", "assistant", "tool", "assistant"]
    request, answer = result.messages[2:4]
    assert request["tool_calls"][0]["id"] == answer["tool_call_id"]
    assert answer["content"] == "heard hi"
    assert model.seen[1] == result.messages[:4]            # the second call holds the whole exchange
    assert result.steps[0].calls[0]["arguments"] == '{"text": "hi"}'
    assert "echo" in result.report()


def error_after(name, arguments, *kit):
    """The tool message that the model gets back, when the run goes on and ends well."""
    result = Agent(ScriptedModel((name, arguments), "Sorry."), "", kit or [echo]).run("?")
    assert result.stopped == "answered"
    assert result.steps[0].calls[0]["error"]
    json.loads(result.messages[2]["tool_calls"][0]["function"]["arguments"])     # always valid JSON
    return result.messages[3]["content"]


@pytest.mark.parametrize("arguments, words", [
    ('{"text": "hi"', "not valid JSON"), ('["hi"]', "as a JSON object"),
    ('{"words": "hi"}', "Missing: ['text']. Unknown: ['words']"), ("", "Missing: ['text']")])
def test_bad_arguments_go_back_to_the_model(arguments, words):
    assert words in error_after("echo", arguments)


def test_unknown_tool():
    assert "There is no tool ecco. The tools are echo." in error_after("ecco", "{}")


def test_a_tool_that_fails():
    def fail(text):
        raise ValueError("the table is gone")
    assert error_after("echo", '{"text": "hi"}', Tool("echo", "", echo.parameters, fail)) \
        == "ERROR: the table is gone"


def test_step_limit():
    result = Agent(ScriptedModel(*[("echo", '{"text": "hi"}')] * 9), "", [echo], max_steps=3).run("?")
    assert (result.stopped, len(result.steps), result.answer) == ("step_limit", 3, "")


def test_history_goes_before_the_question():
    model = ScriptedModel("One.", "Two.")
    agent = Agent(model, "Rules", [])
    agent.run("Second?", history=agent.run("First?").history)
    assert [m["content"] for m in model.seen[1]] == ["Rules", "First?", "One.", "Second?"]


def http_model(*messages, finish="stop", sent=None):
    """A real `Model` behind a fake server that gives these messages, one per call."""
    waiting = list(messages)

    def post(url, headers, json, timeout):
        if sent is not None:
            sent.append((url, json))
        body = {"choices": [{"message": waiting.pop(0), "finish_reason": finish}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 10}}
        return types.SimpleNamespace(status_code=200, json=lambda: body, headers={}, text="")
    return models.Model("m", client=CLIENT, post=post, sleep=lambda s: None)


CLIENT = types.SimpleNamespace(config=types.SimpleNamespace(host="https://example.com", authenticate=dict))
CALL = {"id": "c1", "type": "function", "function": {"name": "echo", "arguments": '{"text": "hi"}'}}


def test_reasoning_blocks_are_not_sent_back():
    thinking = {"type": "reasoning", "summary": [{"type": "summary_text", "text": "hmm"}]}
    sent = []
    model = http_model({"content": [thinking], "tool_calls": [CALL]},
                       {"content": [thinking, {"type": "text", "text": "Done."}]}, sent=sent)
    result = Agent(model, "", [echo], reasoning_effort="low").run("?")
    assert result.answer == "Done."
    assert "hmm" not in json.dumps(result.messages)
    assert sent[0][1]["tools"] == [echo.spec()] and sent[0][1]["reasoning_effort"] == "low"
    assert (result.prompt_tokens, result.completion_tokens) == (200, 20)


def test_no_tools_sends_no_tools_field():
    sent = []
    Agent(http_model({"content": "Hi"}, sent=sent), "", []).run("?")
    assert "tools" not in sent[0][1]


@pytest.mark.parametrize("content, finish, stopped", [
    ("Half an ans", "length", "cut_off"), (None, "stop", "empty"), ("All.", "stop", "answered")])
def test_why_it_stopped(content, finish, stopped):
    assert Agent(http_model({"content": content}, finish=finish), "", []).run("?").stopped == stopped


def test_two_requests_in_one_reply():
    second = {**CALL, "id": "c2"}
    result = Agent(http_model({"content": None, "tool_calls": [CALL, second]}, {"content": "Ok"}),
                   "", [echo]).run("?")
    assert [m.get("tool_call_id") for m in result.messages[3:5]] == ["c1", "c2"]


def test_no_quota_reaches_the_caller():
    class Empty(ScriptedModel):
        def ask(self, messages, **options):
            raise models.ModelUnavailable("daily limit")
    with pytest.raises(models.ModelUnavailable):
        Agent(Empty(), "", []).run("?")


def test_no_quota_inside_a_tool_reaches_the_caller():
    def search(text):
        raise models.ModelUnavailable("daily limit")
    model = ScriptedModel(("echo", '{"text": "hi"}'), "Sorry.")
    with pytest.raises(models.ModelUnavailable):
        Agent(model, "", [Tool("echo", "", echo.parameters, search)]).run("?")


# ----------------------------------------------------------------------------------- the tools
def test_the_specs_stay_inside_the_documented_limits(shop_tools):
    assert list(shop_tools) == ["search_documents", "run_sql", "order_status", "customer_history"]
    for tool in shop_tools.values():
        json.dumps(tool.spec())
        assert len(tool.parameters["properties"]) == 1 and len(tool.description) < 200


def test_order_status_decodes_the_table(shop_tools):
    order = shop_tools["order_status"].function(order_id=" o002096 ")
    assert (order["status"], order["channel"], str(order["placed_on"])) == ("settled", "phone", "2026-06-05")
    assert float(order["total_dollars"]) == 311 and float(order["refunded_dollars"]) == 155.5
    assert "3 x " in order["items"]


def test_every_order_total_matches_the_clean_shop(spark):
    rows = spark.run(tools.ORDER_SQL.format(where="1 = 1"))
    clean = {o["order_id"]: o for o in local_shop.SHOP["orders"]}
    assert len(rows) == len(clean) == 3000
    for order_id, _, day, channel, status, total, _, _ in rows:
        order = clean[order_id]
        assert abs(float(total) - float(order["gross_amount"])) < 0.006
        assert (str(day), channel, status.replace(" ", "_")) == (str(order["order_date"]), order["channel"],
                                                                 order["status"])


def test_ids_are_checked_before_they_reach_a_query(shop_tools):
    for bad in ("O1", "O000001' OR '1'='1", "C00012"):
        with pytest.raises(agents.ToolError, match="looks like O000382"):
            shop_tools["order_status"].function(order_id=bad)
    assert shop_tools["order_status"].function(order_id="O999999") == "There is no order O999999."


def test_customer_history(shop_tools):
    history = shop_tools["customer_history"].function(customer_id="C00012")
    assert len(history["orders"]) == 12 and "email" not in history
    dates = [order["placed_on"] for order in history["orders"]]
    assert dates == sorted(dates, reverse=True)


def test_run_sql(shop_tools):
    run = shop_tools["run_sql"].function
    assert run(query="SELECT COUNT(*) FROM ord_hdr") == {"rows": [[3000]], "note": "All rows."}
    assert run(query="SELECT ord_id FROM ord_hdr")["note"] == "Only the first 100 rows."
    assert run(query="SELECT ord_id FROM ord_hdr LIMIT 100")["note"] == "All rows."
    assert run(query="SELECT COUNT(*) FROM ord_hdr;\n")["rows"] == [[3000]]
    for bad in ("DROP TABLE ord_hdr", "SELECT 1; DROP TABLE ord_hdr"):
        with pytest.raises(agents.ToolError, match="Send one SELECT"):
            run(query=bad)


@pytest.mark.parametrize("table", ["shop.orders", "lakeshore_context.`lab`.questions",
                                   "workspace.lakeshore_context_shop.orders"])
def test_run_sql_does_not_reach_the_solutions(shop_tools, table):
    with pytest.raises(agents.ToolError, match="only the tables in your instructions"):
        shop_tools["run_sql"].function(query=f"SELECT * FROM {table}")
    assert shop_tools["run_sql"].function(query="SELECT 'shop.x'")["rows"] == [["shop.x"]]


def test_the_search_tool_keeps_the_score_to_itself(shop_tools):
    assert shop_tools["search_documents"].function(query="returns") \
        == [{"chunk_id": "D01-01", "text": "Return window: 30 days."}]


def test_the_baseline_reads_tables_without_comments(spark):
    places = types.SimpleNamespace(name=lambda schema: f"lakeshore_context.{schema}")
    agent = tools.baseline_agent(spark, places, ScriptedModel("Hello."), search=lambda query: [])
    assert agent.instructions.count("TABLE ") == 8 and "--" not in agent.instructions
    assert agent.run("Hi").answer == "Hello."


def test_the_estimates_printed_in_chapter_2(spark):
    """Text and Figure 2.6 print these numbers: change them there when this fails."""
    places = types.SimpleNamespace(name=lambda schema: f"lakeshore_context.{schema}")
    script = ScriptedModel(("order_status", '{"order_id": "O002232"}'),
                           ("search_documents", '{"query": "warranty on tents"}'),
                           "Three Ridgeline 2P and three Ridgeline 4P tents. The warranty is 2 years.")
    by_words = search.word_search(FakeSpark(chunks=texts.chunk_rows()), "k")
    agent = tools.baseline_agent(spark, places, script, by_words)
    result = agent.run("What is in order O002232, and how long is its warranty?")
    specs = [tool.spec() for tool in agent.tools.values()]
    sizes = [anatomy.estimate(r, specs) for r in anatomy.requests_of_run(result.messages)]
    assert [sum(s.values()) for s in sizes] == [652, 717, 954]
    assert (sizes[0]["tool definitions"], sizes[0]["data description"], sizes[0]["instructions"],
            sizes[0]["question"]) == (343, 219, 76, 14)


# ---------------------------------------------------------------------------------- the search
class FakeEmbedder:
    """Counts a few words. Refuses to go on after `quota` calls."""

    name = "fake"

    def __init__(self, quota=99):
        self.quota, self.sizes = quota, []

    def embed(self, some):
        if len(self.sizes) == self.quota:
            raise models.ModelUnavailable("daily limit")
        self.sizes.append(len(some))
        return [[1.0 + t.lower().count(w) for w in ("return", "kayak", "warranty", "point")] for t in some]


def test_embed_in_small_batches_and_go_on_after_a_stop():
    chunks = texts.chunk_rows()
    spark, short = FakeSpark(chunks=chunks), FakeEmbedder(quota=2)
    with pytest.raises(models.ModelUnavailable):
        search.embed_chunks(spark, short, "k")
    assert len(spark.vectors) == 16                        # what was paid for is saved
    model = FakeEmbedder()
    assert search.embed_chunks(spark, model, "k") == len(chunks) - 16
    assert max(model.sizes) == 8
    assert search.embed_chunks(spark, model, "k") == 0


def test_search_returns_the_closest_first():
    chunks = [{"chunk_id": "a", "chunk_text": "kayak kayak"}, {"chunk_id": "b", "chunk_text": "warranty"}]
    spark, model = FakeSpark(chunks=chunks), FakeEmbedder()
    with pytest.raises(RuntimeError, match="00-setup"):
        search.python_search(spark, model, "k")
    search.embed_chunks(spark, model, "k")
    found = search.python_search(spark, model, "k", k=1)("which kayak")
    assert [f["chunk_id"] for f in found] == ["a"]


def test_word_search_needs_no_model():
    find = search.word_search(FakeSpark(chunks=texts.chunk_rows()), "k", k=1)
    assert find("warranty on tents")[0]["chunk_id"] == "D03-02"


def test_cosine_ignores_length():
    assert search.cosine([1, 0], [5, 0]) == 1
    assert search.cosine([1, 0], [0, 3]) == 0


def test_ai_search_has_the_same_shape():
    rows = types.SimpleNamespace(result=types.SimpleNamespace(data_array=[["D01-01", "text", 0.7]]))
    client = types.SimpleNamespace(vector_search_indexes=types.SimpleNamespace(query_index=lambda **k: rows))
    assert search.ai_search(client, "i")("q") == [{"chunk_id": "D01-01", "text": "text", "score": 0.7}]


def test_embed_keeps_the_order():
    def post(url, headers, json, timeout):
        assert url.endswith("/ai-gateway/mlflow/v1/embeddings") and json["model"] == config.EMBEDDING_SERVICE
        body = {"data": [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]}
        return types.SimpleNamespace(status_code=200, json=lambda: body, headers={}, text="")
    model = models.Model(config.EMBEDDING_SERVICE, client=CLIENT, post=post, sleep=lambda s: None)
    assert model.embed(["a", "b"]) == [[1.0], [2.0]]


# ----------------------------------------------------------------------------------- the trace
def test_the_trace_when_mlflow_is_installed(tmp_path, shop_tools):
    mlflow = pytest.importorskip("mlflow")
    mlflow.set_tracking_uri(f"file://{tmp_path}")
    mlflow.set_experiment("test")
    model = http_model({"content": None, "tool_calls": [{**CALL, "function": {
        "name": "search_documents", "arguments": '{"query": "returns"}'}}]}, {"content": "30 days."})
    Agent(model, "", list(shop_tools.values())).run("How long?")
    trace = mlflow.get_trace(mlflow.get_last_active_trace_id())
    assert [s.span_type for s in trace.data.spans] == ["AGENT", "CHAT_MODEL", "TOOL", "RETRIEVER", "CHAT_MODEL"]
    assert trace.info.token_usage == {"input_tokens": 200, "output_tokens": 20, "total_tokens": 220}
