"""Experiment 3: labels, chunkers and metrics, checked by hand, and the notebook with fake vectors."""

import json
import math
import re
import sys
import zlib

import local_shop  # noqa: F401  (puts the folders on the path)
import pytest
from fake_tables import ROOT, FakeSpark, run_notebook

sys.path.insert(0, str(ROOT / "chapters" / "08-chunks"))

import chunk_arms  # noqa: E402
import long_documents  # noqa: E402
import retrieval  # noqa: E402
import texts  # noqa: E402
from ctxlab import chunk_experiment as ce  # noqa: E402
from ctxlab.models import ModelUnavailable  # noqa: E402

NOTEBOOK = ROOT / "chapters" / "08-chunks" / "08-chunks.py"
DOCUMENTS = long_documents.long_document_rows()
CONTENT = {d["doc_id"]: d["content"] for d in DOCUMENTS}
QUERIES = retrieval.build_queries(DOCUMENTS)
CHUNKS = chunk_arms.make_arms(DOCUMENTS)


# ---------------------------------------------------------------------------- documents and labels
def test_same_seed_same_documents():
    assert long_documents.long_document_rows() == DOCUMENTS
    assert long_documents.long_document_rows(seed=1) != DOCUMENTS


def test_short_documents_cannot_answer_the_question():
    """Why this experiment has its own documents."""
    assert max(len(d["content"].split()) for d in texts.document_rows()) < chunk_arms.SIZE
    assert all(len(d["content"].split()) > 2 * chunk_arms.SIZE for d in DOCUMENTS)


def test_shapes():
    assert len(DOCUMENTS) == 40 and len({d["title"] for d in DOCUMENTS}) == 40
    for d in DOCUMENTS:
        sections = re.split(r"^## ", d["content"], flags=re.MULTILINE)[1:]
        assert bool(sections) == (d["family"] != "notes")
        if d["family"] == "handbook":
            assert all(len(s.split()) > chunk_arms.SIZE for s in sections)
        assert len(d["facts"]) == 8 and "{" not in d["content"] and ".." not in d["content"]


def test_facts_are_whole_sentences_of_one_kind():
    for d in DOCUMENTS:
        for fact in d["facts"]:
            text = d["content"][fact["start"]:fact["end"]]
            assert (text[0].isupper() or text[0].isdigit()) and text[-1] == "." and text == text.strip() and d["content"].count(text) == 1
            starts = [re.escape(re.split(r"\{", w)[0]) for w in long_documents.FACTS[d["family"]][fact["kind"]][1]]
            assert re.match("|".join(starts), text)


def test_queries():
    assert len({q["query_id"] for q in QUERIES}) == len({q["question"] for q in QUERIES}) == len(QUERIES) == 352
    assert sum(q["split"] == "pilot" for q in QUERIES) == 60
    assert len({q["kind"] for q in QUERIES}) == 32
    for q in QUERIES:
        assert "{" not in q["question"] and len({doc for doc, _, _ in q["labels"]}) == len(q["labels"])


# -------------------------------------------------------------------------------------- chunkers
def test_no_arm_loses_a_word():
    for arm, chunks in CHUNKS.items():
        for doc_id, text in CONTENT.items():
            covered = set()
            for c in chunks:
                if c["doc_id"] == doc_id:
                    covered.update(range(c["start"], c["end"]))
            assert all(text[i].isspace() for i in set(range(len(text))) - covered), (arm, doc_id)


def test_sizes():
    line = {c["arm"]: c for c in chunk_arms.cost(CHUNKS)}
    assert all(c["max_words"] <= chunk_arms.SIZE for c in line.values())
    assert abs(line["fixed_matched"]["mean_words"] - line["headings"]["mean_words"]) <= 10


def test_fixed_and_overlap():
    text = " ".join(f"w{i}" for i in range(10))
    assert [text[a:b] for a, b in ce.fixed(text, 4)] == ["w0 w1 w2 w3", "w4 w5 w6 w7", "w8 w9"]
    assert [text[a:b] for a, b in ce.fixed(text, 4, 1)] == ["w0 w1 w2 w3", "w3 w4 w5 w6", "w6 w7 w8 w9"]


def test_structure():
    text = "# T\n\nintro here\n\n## A\n\none two\n\nthree four\n\n## B\n\nfive six seven eight nine ten eleven\n"
    assert [text[a:b] for a, b in ce.headings(text, 8)] == [
        "# T\n\nintro here", "## A\n\none two\n\nthree four", "## B", "five six seven eight nine ten eleven"]
    assert [text[a:b] for a, b in ce.paragraphs(text, 6)] == [
        "# T\n\nintro here\n\n## A", "one two\n\nthree four\n\n## B", "five six seven eight nine ten", "eleven"]


def test_without_headings_two_arms_are_the_same():
    notes = {d["doc_id"] for d in DOCUMENTS if d["family"] == "notes"}
    assert [c for c in CHUNKS["headings"] if c["doc_id"] in notes] == [
        c for c in CHUNKS["paragraphs"] if c["doc_id"] in notes]


# --------------------------------------------------------------------------------------- metrics
TEXT = {"d": "aaaa bbbb cccc dddd", "e": "eeee ffff"}


def piece(doc_id, start, end):
    return {"doc_id": doc_id, "start": start, "end": end, "words": len(TEXT[doc_id][start:end].split())}


def test_metrics_by_hand():
    label = [("d", 0, 9)]                                                     # "aaaa bbbb", 8 letters
    whole, left, right, other = piece("d", 0, 14), piece("d", 0, 4), piece("d", 5, 19), piece("e", 0, 9)
    assert ce.judge(label, [whole], TEXT) == {"ndcg": 1, "recall": 1, "whole": 1, "recall_budget": 1}
    second = ce.judge(label, [other, whole], TEXT)
    assert second["ndcg"] == pytest.approx(1 / math.log2(3)) and second["recall"] == 1
    broken = ce.judge(label, [left, right], TEXT)
    assert broken["ndcg"] == pytest.approx(0.5 + 0.5 / math.log2(3)) and broken["whole"] == 0
    assert ce.judge(label, [whole, whole], TEXT)["ndcg"] == 1                 # nothing for showing it twice
    assert ce.judge(label, [other, whole], TEXT, k=1)["recall"] == 0
    assert ce.judge(label, [other, whole], TEXT, budget=4)["recall_budget"] == 0


def test_two_documents():
    labels = [("d", 0, 4), ("e", 0, 4)]
    assert ce.judge(labels, [piece("d", 0, 4), piece("e", 0, 9)], TEXT)["ndcg"] == pytest.approx(1)
    assert ce.judge(labels, [piece("d", 0, 4)], TEXT)["recall"] == 0.5


def test_no_arm_can_pass_the_best_possible_score():
    for query in QUERIES[::17]:
        for chunks in CHUNKS.values():
            hits = [c for c in chunks if any(c["doc_id"] == d and c["start"] < b and a < c["end"]
                                             for d, a, b in query["labels"])]
            result = ce.judge(query["labels"], hits, CONTENT)
            assert result["ndcg"] <= 1 + 1e-9 and result["recall"] == 1


# ----------------------------------------------------------------- the notebook, with fake vectors
class FakeModel:
    """Counts words into 128 places. It stands in for an embedding model and proves nothing about one."""

    calls, limit = 0, None

    def __init__(self, name):
        self.name = name

    def embed(self, batch):
        assert len(batch) <= 8
        if FakeModel.limit is not None and FakeModel.calls >= FakeModel.limit:
            raise ModelUnavailable("the free daily limit is used up")
        FakeModel.calls += 1
        vectors = []
        for text in batch:
            vector = [0.0] * 128
            for word in re.findall(r"\w+", text.lower()):
                vector[zlib.crc32(word.encode()) % 128] += 1.0
            vectors.append(vector)
        return vectors


def test_the_notebook_stops_at_the_daily_limit_and_resumes(monkeypatch):
    spark = FakeSpark()
    FakeModel.calls, FakeModel.limit = 0, 30
    first = json.loads(run_notebook(NOTEBOOK, spark, monkeypatch, FakeModel))
    assert set(first) == {"missing"}
    FakeModel.limit = None
    out = json.loads(run_notebook(NOTEBOOK, spark, monkeypatch, FakeModel))
    assert out["missing"] == 0 and FakeModel.calls == math.ceil((first["missing"] + 240) / 8)
    assert {a["arm"]: a["queries"] for a in out["arms"]} == dict.fromkeys(CHUNKS, 60)
    assert len(out["pairs"]["ndcg"]) == 4 and all("p_holm" in p for p in out["pairs"]["ndcg"])
    calls = FakeModel.calls
    full = json.loads(run_notebook(NOTEBOOK, spark, monkeypatch, FakeModel, split="full", max_calls="0"))
    assert FakeModel.calls == calls and full["arms"][0]["queries"] == 292
