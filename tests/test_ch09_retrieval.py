"""Chapter 9: the numbers that the book prints, the diagnosis, and the notebook with fakes."""

import json
import re
import sys
import types
from collections import Counter

import pytest
from fake_tables import ROOT, FakeSpark, run_notebook

CHAPTER = ROOT / "chapters" / "09-retrieval-signal"
sys.path[:0] = [str(CHAPTER), str(ROOT / "shared"), str(ROOT / "datagen")]

import faults  # noqa: E402
import retrieval_log  # noqa: E402
import search_measures as measures  # noqa: E402
import texts  # noqa: E402
from ctxlab import ranking  # noqa: E402
from ctxlab.models import ModelUnavailable  # noqa: E402
from probes import holds, probes  # noqa: E402

CHUNKS = faults.all_chunks()
SEARCH = ranking.keyword_search(CHUNKS)
RETURNS = "What is the return window for most items?"


def ids(found, n):
    return [c["chunk_id"] for c in found[:n]]


# ------------------------------------------------------------------------------------- ranking
def test_every_label_is_in_the_source_and_every_other_question_has_none():
    for p in probes():
        assert any(holds(c, p) for c in CHUNKS) == (p["kind"] != "none"), p
    assert Counter(p["kind"] for p in probes()) == {"same": 13, "other": 12, "none": 12}


def test_the_old_policy_comes_first_as_printed():
    assert [(c["chunk_id"], c["score"]) for c in SEARCH(RETURNS)[:4]] == [
        ("D09-01", 9.626), ("D01-01", 8.031), ("D04-05", 5.376), ("D01-04", 4.379)]
    newest = sorted(SEARCH(RETURNS), key=lambda c: c["updated_date"], reverse=True)
    assert ids(newest, 3) == ["D07-00", "D06-00", "D07-01"]


def test_a_date_chooses_the_version():
    on = lambda day: ids([c for c in SEARCH(RETURNS) if ranking.valid_on(c, day)], 3)      # noqa: E731
    assert on("2025-06-30") == ["D09-01", "D09-00", "D09-02"]
    assert on("2026-06-30") == ["D01-01", "D04-05", "D01-04"]
    assert on("2026-01-05")[0] == "D01-01" and on("2026-01-04")[0] == "D09-01"      # no gap, no overlap


def test_removing_copies_can_keep_the_wrong_version():
    old, new = (next(c for c in CHUNKS if c["chunk_id"] == i) for i in ("D09-01", "D01-01"))
    assert round(ranking.likeness(old["text"], new["text"]), 2) == 0.48
    kept = ids(ranking.without_copies(SEARCH(RETURNS), 0.45), 9)
    assert "D09-01" in kept and "D01-01" not in kept


def test_fusion_as_in_the_worked_example():
    rank = lambda names: [{"chunk_id": n} for n in names]                                  # noqa: E731
    fused = ranking.fuse(rank("ABCD"), rank("CEAF"))
    assert [(c["chunk_id"], c["score"]) for c in fused] == [
        ("A", 0.03227), ("C", 0.03227), ("B", 0.01613), ("E", 0.01613), ("D", 0.01562), ("F", 0.01562)]


def test_recall_and_scores_as_printed():
    in_force = lambda q: [c for c in SEARCH(q) if ranking.valid_on(c, faults.TODAY)]       # noqa: E731
    assert measures.recall_at(in_force) == {"same": {1: 12, 3: 13, 5: 13, 10: 13},
                                            "other": {1: 3, 3: 7, 5: 8, 10: 9}}
    assert measures.recall_at(SEARCH)["same"][1] == 11
    assert measures.words_read(in_force) == {1: 55, 3: 149, 5: 248, 10: 435}
    with_answer, without = measures.top_scores(SEARCH)
    assert (with_answer[0], with_answer[-1], without[0], without[-1]) == (3.444, 17.018, 2.697, 12.861)
    assert ranking.best_threshold(with_answer, without) == (3.444, 29)


# -------------------------------------------------------------------------------------- faults
def table():
    return {name: Counter(s for *_, s in faults.evaluate(settings, CHUNKS)) for name, settings in faults.repairs()}


def test_the_table_of_repairs():
    printed = {"as delivered": (9, 7, 4, 1, 2, 2, 12, 0), "+ guides indexed": (12, 0, 4, 3, 4, 2, 12, 0),
               "+ only valid texts": (13, 0, 5, 3, 4, 0, 12, 0), "+ glossary": (14, 0, 3, 4, 4, 0, 12, 0),
               "+ 400 words in prompt": (15, 0, 3, 0, 7, 0, 12, 0),
               "+ refuse on missing words": (18, 0, 3, 0, 1, 0, 3, 12)}
    assert {name: tuple(n[s] for s in faults.STAGES) for name, n in table().items()} == printed


def test_the_refusals_as_printed():
    """12 are `refused wrongly`. Two more answerable questions are refused and already fail at the search."""
    last = faults.evaluate(faults.repairs()[-1][1], CHUNKS)
    refused = Counter(p["kind"] == "none" for p, log, _ in last if log["abstained"])
    assert refused == {True: 9, False: 14}


def test_the_planted_questions():
    stages = {name: {p["question_id"]: (stage, log) for p, log, stage in faults.evaluate(settings, CHUNKS)}
              for name, settings in faults.repairs()}
    first, last = stages["as delivered"], stages["+ 400 words in prompt"]
    assert {q: first[q][0] for q in ("P08", "P19", "P20", "P01", "P25")} == {
        "P08": "not indexed", "P19": "not found", "P20": "found, not sent", "P01": "wrong version",
        "P25": "should have abstained"}
    assert {q: last[q][0] for q in ("P08", "P19", "P20", "P01", "P25")} == {
        "P08": "fine", "P19": "fine", "P20": "sent, not used", "P01": "fine", "P25": "should have abstained"}
    # right on the first day, wrong when the guides arrive, right again with a longer prompt
    assert [stages[name]["P37"][0] for name in list(stages)[:5]] == [
        "fine", "found, not sent", "found, not sent", "found, not sent", "fine"]


def test_an_answer_from_nowhere_is_refused_only_with_the_rule():
    answer, _ = faults.assistant({**faults.AS_DELIVERED, "refuse": True}, CHUNKS)
    assert answer("Do you offer gift wrapping?")["abstained"]


# ---------------------------------------------------------------------------------------- logs
def knowledge_tables(spark):
    spark.con.execute("CREATE SCHEMA IF NOT EXISTS lakeshore_context.knowledge")
    for name, rows in (("documents", texts.document_rows()), ("chunks", texts.chunk_rows())):
        columns = ", ".join(f"{c} STRING" for c in rows[0])
        spark.createDataFrame([tuple(r.values()) for r in rows], columns).write.mode("overwrite").saveAsTable(
            f"lakeshore_context.knowledge.{name}")
    return spark


def test_the_log_joined_with_the_catalog():
    spark = knowledge_tables(FakeSpark())
    rows = retrieval_log.rows_of(faults.evaluate(faults.AS_DELIVERED, CHUNKS), faults.TODAY)
    spark.con.execute("CREATE SCHEMA lakeshore_context.lab")
    spark.createDataFrame(rows, retrieval_log.COLUMNS).write.mode("append").saveAsTable("lakeshore_context.lab.log")
    names = {"log": "lakeshore_context.lab.log", "knowledge": "lakeshore_context.knowledge"}
    shown = [tuple(r) for r in spark.sql(retrieval_log.WHAT_WAS_SHOWN.format(**names)).collect()]
    assert shown == [("D09", "2025-01-06", "2026-01-05", 14, 2)]
    never = [r[0] for r in spark.sql(retrieval_log.NEVER_FOUND.format(**names)).collect()]
    assert never == ["D06", "D07", "D08"]


def test_chunk_ids_from_a_trace():
    span = types.SimpleNamespace(outputs=[{"id": "D01-01"}, types.SimpleNamespace(id="D09-01")])
    trace = types.SimpleNamespace(search_spans=lambda span_type: [span] if span_type == "RETRIEVER" else [])
    assert retrieval_log.found_in_trace(trace) == [["D01-01", "D09-01"]]


# ------------------------------------------------------------------------------------ notebook
class FakeModel:
    """Vectors from the letters of a text, and a judge that always says ENOUGH."""

    calls, limit = 0, None

    def __init__(self, name):
        self.name = name

    def _count(self):
        if FakeModel.limit is not None and FakeModel.calls >= FakeModel.limit:
            raise ModelUnavailable("the free daily limit is used up")
        FakeModel.calls += 1

    def embed(self, batch):
        self._count()
        return [[t.lower().count(c) + 0.1 for c in "abcdefghijklmnopqrstuvwxyz"] for t in batch]

    def ask(self, messages, **_):
        self._count()
        return {"text": "ENOUGH", "prompt_tokens": 300, "completion_tokens": 5}


@pytest.fixture
def spark():
    FakeModel.calls, FakeModel.limit = 0, None
    return knowledge_tables(FakeSpark())


def run(spark, monkeypatch, **widgets):
    return json.loads(run_notebook(CHAPTER / "09-retrieval-signal.py", spark, monkeypatch, FakeModel, **widgets))


def test_the_offline_notebook_calls_no_model(spark, monkeypatch):
    out = run(spark, monkeypatch)
    assert FakeModel.calls == 0 and [c["fine"] for c in out["counts"]] == [9, 12, 13, 14, 15, 18]


def test_the_notebook_stops_at_the_limit_and_resumes(spark, monkeypatch):
    FakeModel.limit = 20
    first = run(spark, monkeypatch, stage="judge")
    assert sum(first["report"]["judge"].values()) == 8                       # 12 calls for the vectors
    FakeModel.limit = None
    again = run(spark, monkeypatch, stage="judge")
    assert sum(again["report"]["judge"].values()) == 37 and FakeModel.calls == 20 + 29
    calls = FakeModel.calls
    run(spark, monkeypatch, stage="judge")
    assert FakeModel.calls == calls


def test_reading_a_verdict():
    assert measures.read_verdict("**Enough**") == "ENOUGH" and measures.read_verdict("MISSING.") == "MISSING"
    assert measures.read_verdict("ENOUGH or MISSING") is None and measures.read_verdict("yes") is None


def test_no_model_name_in_the_chapter():
    for path in CHAPTER.glob("*.py"):
        assert not re.search(r"system\.ai|databricks-gte", path.read_text(encoding="utf-8")), path
