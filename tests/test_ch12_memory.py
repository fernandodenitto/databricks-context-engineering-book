"""Experiment of Chapter 12: answers follow from the notes, arms differ only in notes, runs resume. And the store."""

import csv
import json
import re
import sys
import zlib
from datetime import date
from types import SimpleNamespace

import local_shop  # noqa: F401  (puts the folders on the path)
import pytest
from fake_tables import ROOT, FakeSpark, run_notebook

CHAPTER = ROOT / "chapters" / "12-memory"
sys.path.insert(0, str(CHAPTER))

import customer_memories as cm  # noqa: E402
import memory_arms  # noqa: E402
import search_without_a_model  # noqa: E402
import sqlglot  # noqa: E402
from ctxlab.agent import Agent, ScriptedModel, ToolError  # noqa: E402
from ctxlab.memory_store import MemoryStore, TaskState, as_element, extract, memory_tools  # noqa: E402
from ctxlab.models import ModelUnavailable  # noqa: E402

CUSTOMERS = [cm.make_customer(n) for n in range(1, 7)]
VECTORS = memory_arms.word_vectors(memory_arms.texts_to_embed(CUSTOMERS))
TOPICS = {q["question_id"]: [memory_arms.right_topic(q)] for c in CUSTOMERS for q in c["questions"]}


class Spark(FakeSpark):
    """FakeSpark with parameters: spark.sql(text, args={...})."""

    def sql(self, text, args=None):
        if args is None:
            return super().sql(text)
        statement = sqlglot.transpile(text, read="databricks", write="duckdb")[0]
        used = {k: v for k, v in args.items() if re.search(rf"\${k}\b", statement)}
        done = self.con.execute(statement, used)
        return self._rows([c[0] for c in done.description or []], done.fetchall())


# ------------------------------------------- a second way to the answer, from the notes only
def as_pattern(sentence):
    return re.compile(re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>.+?)", re.escape(sentence)) + "$")


def find(sentence, lines, **known):
    """The values of a sentence form in the notes, the newest note first."""
    found = []
    for day, text in lines:
        match = as_pattern(sentence).match(text)
        if match and all(match[k] == v for k, v in known.items()):
            found.append((day, match.groupdict()))
    return [values for _, values in sorted(found, key=lambda f: f[0], reverse=True)]


def solve(prompt):
    """Answer a prompt with patterns. Never sees the stored answer, nor which notes are needed."""
    lines = re.findall(r"^- \[(.{10})\] (.+)$", prompt[0]["content"], re.MULTILINE)
    question = prompt[1]["content"].removeprefix("1. ")
    for _, _, first, later, _, _, asks in cm.FACTS.values():
        if question == asks:
            versions = [(day, m["v"]) for form in (first, later) for day, text in lines
                        if (m := as_pattern(form).match(text))]
            return max(versions)[1] if versions else "not known"
    for _, _, sentence, _, product, detail in cm.EVENTS.values():
        for asks, wanted in ((product, "p"), (detail, "d")):
            if match := as_pattern(asks).match(question):
                return next((v[wanted] for v in find(sentence, lines, m=match["m"])), "not known")
    for sentence, _, asks in cm.TRIP.values():
        if match := as_pattern(asks).match(question):
            for trip in find("Bought the {p} for the trip to {place}.", lines, p=match["p"]):
                return next((v["v"] for v in find(sentence, lines, place=trip["place"])), "not known")
            return "not known"
    raise AssertionError(question)


@pytest.mark.parametrize("level", cm.LEVELS)
def test_all_notes_together_give_every_answer(level):
    for number in [*memory_arms.PILOT, *memory_arms.FULL]:
        customer = cm.make_customer(number, level)
        for q in customer["questions"]:
            answer = solve(memory_arms.prompt(q, customer["memories"]))
            assert memory_arms.outcome(q, answer) == "right", (q["question"], answer)
            needed = [m for m in customer["memories"] if m["memory_id"] in q["needs"]]
            assert memory_arms.outcome(q, solve(memory_arms.prompt(q, needed))) == "right"
            without = [m for m in customer["memories"] if m["memory_id"] not in q["needs"]]
            if q["needs"]:
                assert memory_arms.outcome(q, solve(memory_arms.prompt(q, without))) != "right"


def test_the_same_number_gives_the_same_customer():
    assert cm.make_customer(1) == CUSTOMERS[0] != cm.make_customer(2)
    assert not set(memory_arms.PILOT) & set(memory_arms.FULL)


def test_every_memory_was_said_in_its_conversation():
    for customer in CUSTOMERS:
        talk = {s["session_id"]: " ".join(m["content"] for m in s["messages"]) for s in customer["sessions"]}
        for m in customer["memories"]:
            values = [m.get(k) for k in ("value", "p", "d", "m", "place")]
            assert all(v in talk[m["source_session"]] for v in values if v and v in m["text"]), m["text"]


def test_four_kinds_of_trouble_are_planted():
    for customer in CUSTOMERS:
        memories = customer["memories"]
        assert len(memories) == 59 and sum(m["superseded_on"] is not None for m in memories) == 5
        assert sum(m["topic"] == "other_people" for m in memories) == 8
        assert [sum(m["topic"] == t for m in memories) for t in cm.EVENTS] == [4] * 4
        gap = next(q for q in customer["questions"] if q["kind"] == "not_known")
        assert not [m for m in memories if m["topic"] == gap["template"]]
        assert [q["kind"] for q in customer["questions"]].count("updated") == 2


# ------------------------------------------------------------------------------------- the arms
def test_arms_differ_only_in_the_notes():
    for task in memory_arms.tasks(CUSTOMERS, VECTORS, TOPICS):
        parts = {a: (m[0]["content"].split("## Memory\n"), m[1]) for a, m in task["prompts"].items()}
        assert len({(p[0][0], p[1]["content"]) for p in parts.values()}) == 1
        notes = {a: p[0][1].splitlines() for a, p in parts.items()}
        assert notes["none"] == ["(no memories)"]
        assert [len(notes[f"semantic_{k}"]) for k in (3, 10, 30)] == [3, 10, 30] and len(notes["current_10"]) == 10
        assert set(notes["semantic_3"]) <= set(notes["semantic_10"]) <= set(notes["semantic_30"])
        assert all(n == sorted(n, key=lambda line: line[:14]) for n in notes.values())


def test_current_and_structured_never_show_a_replaced_note():
    for customer in CUSTOMERS:
        for q in customer["questions"]:
            for arm in ("current_10", "structured"):
                chosen = memory_arms.choose(arm, q, customer["memories"], VECTORS, TOPICS)
                assert all(m["superseded_on"] is None for m in chosen)
            assert set(q["needs"]) <= {m["memory_id"] for m in chosen}         # structured, right topic


def test_no_outcome_can_be_seen_in_a_prompt():
    for task in memory_arms.tasks(CUSTOMERS, VECTORS, TOPICS):
        assert not re.search(r"superseded|replaced|stale", json.dumps(task["prompts"]))


QUESTION = {"vocabulary": ["small", "medium", "large", "extra large"], "truth": "large", "stale": ["small"]}


@pytest.mark.parametrize("answer, expected", [
    ("large", "right"), ("**Large**", "right"), ("small", "stale"), ("extra large", "other"), ("medium", "other"),
    ("large, before that small", "right"),
    ("small or large", "other"), ("not known", "declined"), ("Unknown", "declined"), (None, "missing"),
    ("blue", "other")])
def test_outcome(answer, expected):
    assert memory_arms.outcome(QUESTION, answer) == expected


@pytest.mark.parametrize("vocabulary, truth, stale, answer, expected", [
    (["narrow", "regular", "wide"], "regular", ["wide"], "regular (used to be wide)", "right"),
    (["narrow", "regular", "wide"], "regular", ["wide"], "not known (a friend needs wide)", "declined"),
    (["narrow", "regular", "wide"], "not known", [], "not known; the friend needs wide boots", "right"),
    (["narrow", "regular", "wide"], "not known", [], "wide", "other"),
    (["narrow", "regular", "wide"], "regular", ["wide"], "wide, not regular", "stale"),
    (["gluten free", "nut free"], "gluten free", [], "Gluten\u2011free", "right"),
    (["email", "phone", "text message"], "email", [], "E-mail", "right"),
    (["6", "7", "8", "9", "10", "11"], "8", ["10"], "8 since 2026-04-10", "right"),
    (["6", "7", "8", "9", "10", "11"], "8", ["10"], "ten", "stale"),
    (["two days", "one week", "ten days"], "two days", [], "2 days", "right"),
    (["left", "right"], "left", ["right"], "right", "stale"),
    (["100", "150"], "150", ["100"], "$150", "right"),
    (cm.MONTHS, "October", [], "October 2025", "right")])
def test_the_form_of_an_answer_does_not_decide(vocabulary, truth, stale, answer, expected):
    assert memory_arms.outcome({"vocabulary": vocabulary, "truth": truth, "stale": stale}, answer) == expected


FOOD = {"template": "food", "vocabulary": cm.FACTS["food"][1], "truth": "gluten free", "stale": ["vegetarian"]}
SLEPT = {"template": "trip_lodging", "vocabulary": list(cm.LODGING), "truth": "tent", "stale": [], "place": "Otter Bay"}


@pytest.mark.parametrize("question, answer, expected", [
    (FOOD, "vegetarian, gluten free", "right"), (FOOD, "gluten free and vegetarian", "right"),
    (FOOD, "gluten free", "right"), (FOOD, "vegetarian", "stale"), (FOOD, "vegetarian or gluten free", "other"),
    (FOOD, "vegan, gluten free", "other"), (FOOD, "vegetarian, vegan, gluten free", "other"),
    ({**FOOD, "truth": "not known", "stale": []}, "gluten free", "other"),
    ({**FOOD, "template": "color"}, "vegetarian, gluten free", "other"),             # no other topic
    (SLEPT, "Otter Bay", "right"), (SLEPT, "at Otter Bay.", "right"), (SLEPT, "tent at Otter Bay", "right"),
    (SLEPT, "Moab", "other"), (SLEPT, "Otter Bay or Moab", "other"), (SLEPT, "cabin at Otter Bay", "other"),
    ({k: v for k, v in SLEPT.items() if k != "place"}, "Otter Bay", "other")])
def test_the_two_corrections_after_the_run(question, answer, expected):
    assert memory_arms.outcome(question, answer) == expected


def test_only_questions_about_lodging_accept_a_place():
    for number in memory_arms.FULL:
        customer = cm.make_customer(number)
        for q in customer["questions"]:
            assert ("place" in q) == (q["template"] == "trip_lodging")
            if "place" in q:
                bought = next(m for m in customer["memories"] if m["memory_id"] == q["needs"][0])
                assert q["place"] == bought["place"]


def scored(folder, stage):
    """The outcome of every saved reply, with the reader as it is now."""
    with open(folder / f"ch12-{stage}-standard.csv", newline="", encoding="utf-8") as file:
        rows = [{**r, "answer": r["answer"] or None, "prompt_tokens": int(r["prompt_tokens"]),
                 "completion_tokens": int(r["completion_tokens"])} for r in csv.DictReader(file)]
    return memory_arms.score(rows, [cm.make_customer(n) for n in getattr(memory_arms, stage.upper())])


@pytest.mark.parametrize("stage", ["pilot", "full"])
def test_the_published_tables_follow_from_the_saved_replies(stage):
    results = json.loads((CHAPTER / "results" / f"{stage}.json").read_text(encoding="utf-8"))
    assert memory_arms.outcomes(scored(CHAPTER / "results", stage)) == results["arms"]


def test_the_correction_moves_six_answers():
    first = json.loads((CHAPTER / "results" / "first-scoring" / "full.json").read_text(encoding="utf-8"))
    now = json.loads((CHAPTER / "results" / "full.json").read_text(encoding="utf-8"))
    moved = {a["arm"]: b["right"] - a["right"] for a, b in zip(first["arms"], now["arms"])}
    assert moved == {"current_10": 2, "semantic_10": 3, "semantic_3": 0, "semantic_30": 1, "structured": 0}


def test_every_value_reads_as_itself():
    lists = [f[1] for f in cm.FACTS.values()] + [e[1] for e in cm.EVENTS.values()]
    for values in [*lists, cm.PRODUCTS, cm.MONTHS, cm.COMPANIONS, cm.LODGING]:
        for value in values:
            for truth in values:
                got = memory_arms.outcome({"vocabulary": list(values), "truth": truth, "stale": []}, value.upper())
                assert got == ("right" if value == truth else "other"), (value, truth)


def test_a_reply_without_the_number_counts():
    row = {"answer": None, "reply": "**not known**", "status": "missing"}
    assert memory_arms.answer_of(row) == "not known"
    assert memory_arms.answer_of({**row, "reply": "It depends.\nMaybe."}) is None
    assert memory_arms.answer_of({**row, "status": "cut"}) is None


def test_answers_to_an_older_prompt_do_not_count():
    task = memory_arms.topic_tasks(CUSTOMERS[:1])[0]
    good = {"task_id": task["task_id"], "arm": "topics",
            "prompt_hash": memory_arms.text_experiment.hash_of(task["prompts"]["topics"])}
    assert memory_arms.of_these_prompts([good, {**good, "prompt_hash": "old"}], [task]) == [good]


def test_no_question_asks_for_a_gap_that_other_notes_hint_at():
    for level in cm.LEVELS:
        for number in [*memory_arms.PILOT, *memory_arms.FULL]:
            for q in cm.make_customer(number, level)["questions"]:
                assert q["kind"] != "not_known" or q["template"] not in cm.HINTED


def test_outcome_of_a_gap_and_of_a_number():
    assert memory_arms.outcome({**QUESTION, "truth": "not known", "stale": []}, "not known") == "right"
    tent = {"vocabulary": ["1", "2", "3"], "truth": "3", "stale": []}
    assert memory_arms.outcome(tent, "three people") == "right" and memory_arms.outcome(tent, "13") == "other"


def test_covered_and_reach():
    enough = memory_arms.covered(CUSTOMERS, VECTORS)
    for customer in CUSTOMERS:
        for q in customer["questions"]:
            if q["question_id"] in enough:
                ten = memory_arms.choose("semantic_10", q, customer["memories"], VECTORS, TOPICS)
                assert set(q["needs"]) <= {m["memory_id"] for m in ten}
    for line in memory_arms.reach(CUSTOMERS, VECTORS):
        assert line["all_1"] <= line["all_3"] <= line["all_10"] <= line["all_30"]


def test_the_demonstration_without_a_model(capsys):
    """The page of the book that shows this output depends on it."""
    search_without_a_model.first_hits(CUSTOMERS[0], 2, 4)
    lines = capsys.readouterr().out.splitlines()
    assert "(answer: evening)" in lines[0] and "replaced" in lines[1] and "morning" in lines[1]
    assert not any("evening" in line for line in lines[1:])
    search_without_a_model.thresholds(CUSTOMERS, VECTORS, (0.0, 1.1))
    lines = capsys.readouterr().out.splitlines()
    assert lines[1].split() == ["0.00", "30", "0"] and lines[2].split() == ["1.10", "0", "6"]


def test_the_plan_fits_the_budget():
    pilot, full = CUSTOMERS, [cm.make_customer(n) for n in memory_arms.FULL]
    sizes = memory_arms.estimate(full)
    questions = {"pilot": 6 * len(pilot), "full": 6 * len(full)}
    cost = sum((size + memory_arms.OUTPUT_TOKENS) * (questions["pilot"] + (arm != "none") * questions["full"])
               for arm, size in sizes.items())
    assert cost + questions["pilot"] * 2000 < memory_arms.TOKEN_BUDGET < 1_500_000


# ----------------------------------------------------------------------------- the notebook, faked
class FakeModel:
    """Embeds by counting words, names the right topic, answers with `solve`. Proves nothing about a model."""

    calls, limit = 0, None

    def __init__(self, name):
        self.name = name

    @classmethod
    def count(cls):
        if cls.limit is not None and cls.calls >= cls.limit:
            raise ModelUnavailable("the free daily limit is used up")
        cls.calls += 1

    def embed(self, batch):
        self.count()
        vectors = []
        for text in batch:
            vector = [0.0] * 256
            for word in re.findall(r"\w+", text.lower()):
                vector[zlib.crc32(word.encode()) % 256] += 1.0
            vectors.append(vector)
        return vectors

    def ask(self, messages, max_tokens):
        self.count()
        question = messages[1]["content"].removeprefix("1. ")
        if "## Memory" in messages[0]["content"]:
            answer = solve(messages)
        else:
            facts = [t for t, f in cm.FACTS.items() if f[6] == question]
            events = [t for t, e in cm.EVENTS.items() if any(as_pattern(asks).match(question) for asks in e[4:])]
            answer = (facts or events or ["trip"])[0]
        size = sum(len(m["content"]) for m in messages)
        return {"text": f"1 = {answer}", "finish_reason": "stop", "tool_calls": [], "prompt_tokens": size // 4,
                "completion_tokens": 50, "seconds": 1.0, "attempts": 1}


@pytest.fixture
def spark():
    FakeModel.calls, FakeModel.limit = 0, None
    return Spark()


def test_the_experiment_stops_at_the_daily_limit_and_resumes(spark, monkeypatch):
    notebook, out = CHAPTER / "12-memory.py", {}
    for limit, reason in ((20, "topic"), (50, "vector")):                 # 36 topics, then the vectors
        FakeModel.limit = limit
        out = json.loads(run_notebook(notebook, spark, monkeypatch, FakeModel))
        assert reason in out["unfinished"]
    FakeModel.limit = 200
    out = json.loads(run_notebook(notebook, spark, monkeypatch, FakeModel))
    assert 0 < out["answers"] < 216 and out["advice"] is None
    FakeModel.limit = None
    out = json.loads(run_notebook(notebook, spark, monkeypatch, FakeModel))
    assert out["answers"] == 216
    calls = FakeModel.calls
    out = json.loads(run_notebook(notebook, spark, monkeypatch, FakeModel, max_calls="0"))
    assert out["new_calls"] == 0 and FakeModel.calls == calls and out["answers"] == 216
    arms = {a["arm"]: a for a in out["arms"]}
    assert arms["structured"]["right"] == 36 and arms["none"]["right"] == 6                  # only the gaps
    assert arms["current_10"]["stale"] == arms["structured"]["stale"] == 0
    assert [p["test"][0] for p in out["pairs"]] == ["1", "2", "3", "4"]
    assert all("p_holm" in p for p in out["pairs"])
    assert "harder" in out["advice"]                                    # the fake loses nothing with 30 notes


def test_an_empty_table_is_no_error(spark, monkeypatch):
    out = json.loads(run_notebook(CHAPTER / "12-memory.py", spark, monkeypatch, FakeModel, max_calls="0"))
    assert "36 questions" in out["unfinished"]


def test_the_store_notebook(spark, monkeypatch, capsys):
    assert run_notebook(CHAPTER / "12-memory-store.py", spark, monkeypatch, FakeModel) == "done"
    printed = capsys.readouterr().out
    assert "2026-01-12 to 2026-04-03" in printed and "K0902 sees 0 memories" in printed
    assert printed.count("looking for orders") == 1 and "Can be replaced today: O001358" in printed
    assert FakeModel.calls == 0


# -------------------------------------------------------------------------------------- the store
@pytest.fixture
def store(spark):
    return MemoryStore(spark, "lakeshore_context.main.memories", "K0001")


def test_a_new_fact_replaces_the_old_one_and_keeps_it(store):
    store.remember("boot_size", "Wears 43.", "s1", date(2026, 1, 1))
    store.remember("boot_size", "Wears 44.", "s2", date(2026, 4, 1))
    assert [m["text"] for m in store.current()] == ["Wears 44."]
    assert [(m["text"], m["superseded_on"]) for m in store.history("boot_size")] == [
        ("Wears 43.", date(2026, 4, 1)), ("Wears 44.", None)]
    store.remember("trip", "Moab.", "s1", date(2026, 1, 1))
    store.remember("trip", "Glacier Lake.", "s2", date(2026, 2, 1))
    assert len(store.current("trip")) == 2                                # trips do not replace each other


def test_a_store_sees_one_customer_only(spark, store):
    other = MemoryStore(spark, store.table, "K0002")
    store.remember("boot_size", "Wears 43.", "s1")
    other.remember("boot_size", "Wears 38.", "s1")
    assert [m["text"] for m in store.current()] == ["Wears 43."]
    assert store.forget("boot_size") == 1
    assert [m["text"] for m in other.current()] == ["Wears 38."]
    other.forget_customer()
    assert other.current() == []
    with pytest.raises(ValueError):
        MemoryStore(spark, store.table, "K0001' OR '1' = '1")


def test_text_is_data_never_sql(store):
    text = "Likes O'Neill'); DROP TABLE memories; --"
    store.remember("trip", text, "s1")
    assert store.current("trip")[0]["text"] == text


def test_tools_have_no_customer_argument(store):
    tools = {t.name: t for t in memory_tools(store, "s1")}
    assert "customer" not in json.dumps([t.parameters for t in tools.values()])
    tools["remember"].function(topic="glove_size", text="Wears glove size 8.")
    assert tools["recall"].function(topic="glove_size")[0]["text"] == "Wears glove size 8."
    assert tools["forget"].function(topic="glove_size") == "Deleted 1 memories about glove_size."
    assert tools["recall"].function(topic="glove_size") == "Nothing about glove_size."
    with pytest.raises(ToolError):
        tools["remember"].function(topic="password", text="x")


def test_a_wrong_topic_goes_back_to_the_model(store):
    model = ScriptedModel(("remember", '{"topic": "mood", "text": "Happy."}'), "Sorry.")
    result = Agent(model, "x", memory_tools(store, "s1")).run("I am happy")
    assert "There is no topic mood" in result.steps[0].calls[0]["error"] and store.current() == []


def test_a_task_resumes_and_knows_its_own_steps_only(spark):
    table, ran = "lakeshore_context.main.state", []
    steps = {"a": lambda r: ran.append("a") or 1, "b": lambda r: ran.append("b") or r["a"] + 1}
    TaskState(spark, table, "t1").run({"a": steps["a"]})
    assert TaskState(spark, table, "t1").run(steps) == {"a": 1, "b": 2} and ran == ["a", "b"]
    assert TaskState(spark, table, "t2").done() == {}


def test_as_element():
    assert as_element([]) == "## Memory\n(no memories)"
    assert as_element([{"saved_on": date(2026, 1, 2), "text": "A."}]) == "## Memory\n- [2026-01-02] A."


def test_extract_drops_what_does_not_fit():
    reply = ('Here: [{"topic": "sport", "text": " Climbs. "}, {"topic": "mood", "text": "Happy."}, '
             '{"topic": "sport"}, "x"]')
    talk = [{"role": "user", "content": "I climb."}]
    assert extract(ScriptedModel(reply), talk, ["sport"]) == [{"topic": "sport", "text": "Climbs."}]
    assert extract(ScriptedModel("nothing"), talk, ["sport"]) == []
    assert extract(ScriptedModel("[broken]"), talk, ["sport"]) == []


# ------------------------------------------------------------------------- the managed stores, faked
def test_the_managed_notebook_isolates_and_cleans_up(monkeypatch, capsys):
    """Fakes with the methods of databricks-agentbricks 0.14.0. They prove the flow of the notebook only."""
    deleted = []

    def session(actor_id, session_id, **_):
        kept = []
        sessions[session_id] = SimpleNamespace(
            actor_id=actor_id, append_items=lambda items: kept.extend(SimpleNamespace(data=i) for i in items),
            list_items=lambda order_by=None: iter(kept))
        return sessions[session_id]

    def put(actor_id, path, content, description):
        memories.append((actor_id, SimpleNamespace(path=path, content=content)))

    def search(actor_id, query, limit):
        return [SimpleNamespace(score=1.0, memory=m) for a, m in memories if a == actor_id]

    sessions, memories = {}, []
    client = SimpleNamespace(
        session_stores=SimpleNamespace(create=lambda name: SimpleNamespace(
            add=session, get=sessions.__getitem__, delete=lambda: deleted.append(name))),
        memory_stores=SimpleNamespace(create=lambda name: SimpleNamespace(
            put=put, search=search, delete=lambda: deleted.append(name))))
    monkeypatch.setitem(sys.modules, "databricks.sdk", SimpleNamespace(WorkspaceClient=lambda: None))
    monkeypatch.setitem(sys.modules, "databricks_agentkit", SimpleNamespace(AgentKitClient=lambda _: client))
    path = CHAPTER / "12-managed-memory.py"
    space = {"dbutils": SimpleNamespace(library=SimpleNamespace(restartPython=lambda: None)), "__name__": "notebook"}
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), space)
    printed = capsys.readouterr().out
    assert "messages in this conversation: 0" in printed and "Takes boot size 44" in printed
    assert deleted == ["lakeshore-sessions", "lakeshore-memory"]
    with pytest.raises(PermissionError):
        space["reopen"]("K0900-monday", "K0901")
