"""The anatomy of a request: split, estimate, measure with a fake model. No workspace needed."""

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "shared"), str(ROOT / "chapters" / "01-what-the-model-sees")]

import support_request  # noqa: E402

from ctxlab import anatomy  # noqa: E402

MESSAGES, TOOLS = support_request.messages(), support_request.TOOLS


class FakeModel:
    """Counts words, adds 50 tokens to every request and 7 to every message, as a server might."""

    def __init__(self):
        self.calls = []

    def ask(self, messages, max_tokens, tools=None):
        self.calls.append((messages, max_tokens, tools))
        words = 0
        for m in messages:
            words += len((m.get("content") or "").split()) + 7
            for c in m.get("tool_calls") or []:
                words += len(f"{c['function']['name']} {c['function']['arguments']}".split())
        return {"prompt_tokens": 50 + words + (len(json.dumps(tools).split()) if tools else 0)}


def test_every_element_is_found():
    assert set(anatomy.split(MESSAGES, TOOLS)) == set(anatomy.ELEMENTS)


def test_each_text_lands_in_its_element():
    parts = anatomy.split(MESSAGES, TOOLS)
    assert parts["question"].startswith("The tent arrived on 5 June")
    assert "Only settled orders are sales" in parts["data description"]
    assert "phone desk" in parts["memory"] and "phone desk" not in parts["instructions"]
    assert "store credit only" in parts["retrieved text"]
    assert "Ridgeline 2P Tent" in parts["tool results"]
    assert "on the line about order O001977" in parts["history"]
    assert "order_status" in parts["history"], "the tool call the model wrote is sent back to it"


def test_no_text_is_lost():
    parts = " ".join(anatomy.split(MESSAGES).values()).split()
    sent = " ".join(m["content"] for m in MESSAGES).split()
    assert not set(sent) - set(parts)
    assert len(parts) >= len(sent)


def test_an_unknown_heading_returns_to_the_instructions():
    parts = dict.fromkeys(e for e, _ in anatomy.split_system("Be brief.\n## Memory\nLikes tea.\n## Style\nNo jokes."))
    assert list(parts) == ["instructions", "memory"]
    assert "No jokes." in anatomy.split([{"role": "system", "content": "## Memory\nTea.\n## Style\nNo jokes."}])[
        "instructions"]


def test_a_bare_question():
    assert anatomy.split([{"role": "user", "content": "Hello"}]) == {"question": "Hello"}


def test_blocks_of_a_reasoning_model_are_read_as_text():
    answer = {"role": "assistant", "content": [{"type": "reasoning", "summary": []}, {"type": "text", "text": "Yes"}]}
    assert anatomy.split([{"role": "user", "content": "a"}, answer, {"role": "user", "content": "b"}]) == {
        "history": "a\n\nYes", "question": "b"}


def test_estimate_is_characters_by_four():
    assert anatomy.estimate([{"role": "user", "content": "x" * 41}]) == {"question": 11}


def test_measure_finds_the_wrapping():
    model = FakeModel()
    counts = anatomy.measure(model, MESSAGES, TOOLS)
    parts = anatomy.split(MESSAGES, TOOLS)
    for element, text in parts.items():
        assert counts[element] == len(text.split()), element
    assert counts[anatomy.WRAPPING] == 50 + 7 * len(MESSAGES)
    assert sum(counts.values()) == model.ask(MESSAGES, 16, TOOLS)["prompt_tokens"]


def test_measure_is_cheap():
    model = FakeModel()
    anatomy.measure(model, MESSAGES, TOOLS)
    assert len(model.calls) == len(anatomy.ELEMENTS) + 2
    assert {max_tokens for _, max_tokens, _ in model.calls} == {16}
    sent = sum(model.ask(m, 16, t)["prompt_tokens"] for m, _, t in list(model.calls))
    assert sent < 4 * model.ask(MESSAGES, 16, TOOLS)["prompt_tokens"]


def test_measure_without_tools_sends_none():
    model = FakeModel()
    counts = anatomy.measure(model, [{"role": "user", "content": "Hello there"}])
    assert counts == {"question": 2, "wrapping": 57 + 0}
    assert all(tools is None for _, _, tools in model.calls)


def test_requests_of_run():
    requests = anatomy.requests_of_run(MESSAGES)
    assert [len(r) for r in requests] == [4, 6, 8]
    finished = [*MESSAGES, {"role": "assistant", "content": "Yes, for store credit."}]
    assert anatomy.requests_of_run(finished) == requests


@pytest.mark.parametrize("counts, last", [({"question": 1, "memory": 3}, "total")])
def test_table(counts, last):
    lines = anatomy.table(counts).splitlines()
    assert lines[0].split() == ["memory", "3", "75%"]
    assert lines[-1].split() == [last, "4"]


def test_the_numbers_printed_in_the_chapter():
    """Fails when a shared text changes. Then correct Chapter 1, Figures 1.1 and 1.3, and this test."""
    counts = anatomy.estimate(MESSAGES, TOOLS)
    assert counts["data description"] == 395 and counts["retrieved text"] == 260
    steps = [sum(anatomy.estimate(r, TOOLS).values()) for r in anatomy.requests_of_run(MESSAGES)]
    assert steps == [875, 948, 1220]
