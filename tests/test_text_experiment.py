"""The shared runner: which saved rows count as answers, and how they are found again."""

import json

import local_shop  # noqa: F401  (puts the folders on the path)
import pytest
import sqlglot
from fake_tables import FakeSpark

from ctxlab import text_experiment

TABLE = "lakeshore_context.main.answers"
TASKS = [{"task_id": "t1", "questions": [{"question_id": "q1", "kind": "k", "position": "-", "truth": 5}],
          "prompts": {"a": [{"role": "user", "content": "A?"}], "b": [{"role": "user", "content": "B?"}]}}]
TRICKY = ["the shop's policies", "a \\ in the middle", "ends with \\", "\\' both", 'say "hi"\n and\ttab', "100\\% \\_", "''"]


class Model:
    def ask(self, messages, max_tokens, **options):
        return {"text": "1 = 5", "finish_reason": "stop", "tool_calls": [], "seconds": 1.0, "attempts": 1,
                "prompt_tokens": 10, "completion_tokens": 5}


def databricks_reads(literal):
    """What a string literal means, by the rules of the Databricks page on the STRING type."""
    named, found, body = {"0": "\0", "b": "\b", "n": "\n", "r": "\r", "t": "\t", "Z": "\x1a", "%": "\\%", "_": "\\_"}, "", literal[1:-1]
    i = 0
    while i < len(body):
        assert body[i] != "'", "the string ends too early"
        if body[i] == "\\":
            i += 1
            found += named.get(body[i], body[i])
        else:
            found += body[i]
        i += 1
    return found


@pytest.mark.parametrize("text", TRICKY + [json.dumps({"description": t}) for t in TRICKY])
def test_a_quoted_text_comes_back_unchanged(text):
    literal = text_experiment.quoted(text)
    assert literal[0] == literal[-1] == "'" and databricks_reads(literal) == text
    parsed = sqlglot.parse_one(f"SELECT {literal}", read="databricks").expressions[0]
    assert parsed.is_string


@pytest.mark.parametrize("text", TRICKY)
def test_answers_are_found_again_whatever_the_options_contain(text):
    spark, options = FakeSpark(), {"tools": [{"description": text}], "tool_choice": "none"}
    run = lambda **more: text_experiment.run(spark, TABLE, "x", TASKS, {"m": Model()}, ["a", "b"], max_tokens=100, **more)   # noqa: E731
    assert run(options=options) == 2 and run(options=options) == 0
    assert len(text_experiment.read(spark, TABLE, "x", 100, options)) == 2
    assert text_experiment.read(spark, TABLE, "x", 100) == [] == text_experiment.read(spark, TABLE, "x", 99, options)


def test_a_timeout_is_no_answer():
    row = lambda arm, status="answered", task="t1": {"model": "m", "task_id": task, "arm": arm, "status": status}    # noqa: E731
    lost = [row("a"), row("b", "timeout")]
    assert text_experiment.complete_tasks(lost, ["a", "b"]) == []
    whole = [row("a"), row("b", "timeout"), row("b", "missing"), row("a", task="t2")]
    assert text_experiment.complete_tasks(whole, ["a", "b"]) == [whole[0], whole[2]]
    assert text_experiment.complete_tasks([], ["a"]) == []
