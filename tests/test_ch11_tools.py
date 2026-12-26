"""Experiment of Chapter 11: every request has one right tool, the arms differ only as they should, runs resume."""

import json
import re
import sys
import types

import local_shop  # noqa: F401  (puts the folders on the path)
import pytest
from fake_tables import ROOT, FakeSpark, run_notebook

CHAPTER = ROOT / "chapters" / "11-tools-mcp-and-skills"
sys.path.insert(0, str(CHAPTER))

import ch11_design  # noqa: E402
import loading_cost  # noqa: E402
import tool_arms  # noqa: E402
import tool_catalog as catalog  # noqa: E402
import tool_requests  # noqa: E402
from ctxlab import skills, tool_experiment, tool_overlap  # noqa: E402
from ctxlab.agent import Agent, ScriptedModel, ToolError  # noqa: E402
from ctxlab.models import Model, ModelUnavailable  # noqa: E402

NOTEBOOK = CHAPTER / "11-tools-mcp-and-skills.py"
ALL = [*catalog.TARGETS, *catalog.OTHER_NAMES]
REQUESTS = tool_requests.all_requests()
FOUND = {("distinct", "clear"): ["order_status", "order_items", "payslip", "fuel_log", "tax_form"]}


def returns(key):
    """The part of a clear description that says what the tool returns, without what it leaves out."""
    return catalog.spec(key)["function"]["description"].split(". ")[0].lower()


# ---------------------------------------------------------------------- the tools and the requests
def test_sixty_tools_with_unique_names():
    assert len(ALL) == len(set(ALL)) == 60 and len(catalog.TARGETS) == 20
    for names in ("distinct", "similar"):
        assert len({catalog.name_of(k, names) for k in ALL}) == 60


def test_every_request_has_exactly_one_right_tool():
    for r in REQUESTS:
        assert [k for k in ALL if r["fact"] in returns(k)] == [r["key"]], r["question_id"]
        assert r["argument"].lower() in r["text"].lower()


def test_no_request_uses_the_word_of_a_siblings_hint():
    """In the overlapping texts, "Has it been shipped?" would fit a sibling that promises "shipping"."""
    hint = {k: re.search(r"such as (?:its |the )?([a-z ]+),", row[4])[1] for k, row in catalog.TARGETS.items()}
    for r in REQUESTS:
        for sibling in set(catalog.FAMILIES[r["family"]]) - {r["key"]}:
            stem = max(hint[sibling].split(), key=len)[:5]
            assert not re.search(rf"\b{stem}", r["text"].lower()), (r["question_id"], sibling)


def test_seven_requests_per_tool_and_no_overlap_of_the_stages():
    assert {k: sum(r["key"] == k for r in REQUESTS) for k in catalog.TARGETS} == dict.fromkeys(catalog.TARGETS, 7)
    assert len({r["text"] for r in REQUESTS}) == 140
    pilot, full = tool_requests.for_stage("pilot"), tool_requests.for_stage("full")
    assert (len(pilot), len(full)) == (20, 120)
    for start in range(0, 120, 20):                         # an early end leaves the same number per tool
        assert {r["key"] for r in full[start:start + 20]} == set(catalog.TARGETS)


def test_overlapping_texts_keep_one_hint_and_the_length():
    for family in catalog.FAMILIES.values():
        words = {k: set(tool_overlap.words(catalog.TARGETS[k][4])) for k in family}
        for key in family:
            assert words[key] - set.union(*(words[k] for k in family if k != key)), key
            assert 0.85 < len(catalog.TARGETS[key][4]) / len(catalog.TARGETS[key][3]) < 1.15
        assert len({catalog.TARGETS[k][1] for k in family}) == 1                    # the same argument


# -------------------------------------------------------------------------------------- the arms
def test_the_arms():
    for request in REQUESTS:
        task = tool_arms.make_task(request, FOUND)
        names = {a: [t["function"]["name"] for t in x["tools"]] for a, x in task["arms"].items()}
        assert {a: len(n) for a, n in names.items()} == {
            "clear_5": 5, "clear_20": 20, "clear_60": 60, "clear_30": 30, "overlap_20": 20, "few_clear": 5}
        for arm, x in task["arms"].items():
            if not arm.startswith("few"):
                assert {x["right"], *x["siblings"]} <= set(names[arm]) and len(x["siblings"]) == 3
        shorter = set(names["clear_5"])
        assert [n for n in names["clear_60"] if n in shorter] == names["clear_5"]    # the same order
        assert set(names["clear_20"]) < set(names["clear_30"]) < set(names["clear_60"])


def test_search_takes_the_closest():
    vectors = {tool_arms.searchable(k, "distinct", "clear"): [0.0, 1.0] for k in ALL}
    request = REQUESTS[0]
    vectors[request["text"]] = [1.0, 0.0]
    vectors[tool_arms.searchable("fuel_log", "distinct", "clear")] = [1.0, 0.0]
    best = tool_arms.search(vectors, lambda text: text, request, "distinct", "clear")
    assert best[0] == "fuel_log" and len(best) == 5


def test_the_plan_fits_the_budget():
    assert sum(pilot + full for _, _, pilot, full in ch11_design.cost()) <= ch11_design.TOKEN_BUDGET


# ------------------------------------------------------------------------------------- the score
def reply(*names, arguments='{"order_id": "o001358"}', finish="tool_calls"):
    return {"tool_calls": [{"function": {"name": n, "arguments": arguments}} for n in names],
            "finish_reason": finish}


@pytest.mark.parametrize("answer, outcome", [
    (reply("order_status"), "right"), (reply("order_items", "order_status"), "sibling"),
    (reply("fuel_log"), "other"), (reply("get_order"), "unknown"), (reply(finish="stop"), "none"),
    (reply(finish="length"), "cut")])
def test_score(answer, outcome):
    judged = tool_experiment.score(tool_arms.make_task(REQUESTS[0], FOUND), "clear_60", answer)
    assert judged["outcome"] == outcome and judged["is_correct"] == (outcome == "right")
    assert judged["argument_ok"] == bool(answer["tool_calls"])


def test_score_with_similar_names_and_bad_arguments():
    task = tool_arms.make_task(REQUESTS[0], FOUND)
    judged = tool_experiment.score(task, "overlap_20", reply("get_order", arguments="not json"))
    assert judged["outcome"] == "right" and not judged["argument_ok"]


def test_losses():
    rows = [{"arm": a, "question_id": q, "task_id": q, "is_correct": ok}
            for a, q, ok in (("a", 1, True), ("b", 1, False), ("c", 1, True), ("a", 2, True), ("b", 2, True))]
    found = tool_experiment.losses(rows, {"x": ("a", "b"), "y": ("a", "c")})
    assert [(r["arm"], r["question_id"], r["loss"]) for r in found] == [("x", 1, 1), ("y", 1, 0)]


# ------------------------------------------------------------------------------- overlap, skills
def test_overlap_is_found_only_where_it_is():
    clear, overlapping = ([catalog.spec(k, *look) for k in catalog.TARGETS]
                          for look in (("distinct", "clear"), ("similar", "overlapping")))
    assert tool_overlap.ToolIndex(clear).pairs(0.5) == []
    family = {catalog.name_of(k, "similar"): row[0] for k, row in catalog.TARGETS.items()}
    pairs = tool_overlap.ToolIndex(overlapping).pairs(0.5)
    assert len(pairs) > 20 and all(family[a] == family[b] for _, a, b, _ in pairs)


def test_word_search():
    index = tool_overlap.ToolIndex([catalog.spec(k) for k in ALL])
    assert index.search("tracking number of the parcel", 1) == ["order_delivery"]


def test_skills_load_on_demand():
    found = skills.read_skills(CHAPTER / "skills")
    tool = skills.load_skill_tool(found)
    assert [s.name for s in found] == ["kayak-freight-return", "warranty-claim"]
    assert all(s.name in skills.menu(found) and s.body not in skills.menu(found) for s in found)
    model = ScriptedModel(("load_skill", '{"name": "warranty-claim"}'), "Please send two photos.")
    result = Agent(model, skills.menu(found), [tool]).run("My tent pole broke.")
    assert result.messages[3]["content"] == found[1].body
    with pytest.raises(ToolError, match="kayak-freight-return"):
        tool.function("nothing")


@pytest.mark.parametrize("text", ["no front matter", "---\nname: Bad Name\ndescription: x\n---\nbody",
                                  "---\nname: good\ndescription: \n---\nbody"])
def test_bad_skills_are_refused(tmp_path, text):
    (tmp_path / "SKILL.md").write_text(text)
    with pytest.raises(ValueError):
        skills.read_skill(tmp_path / "SKILL.md")


def test_searching_pays_only_for_long_lists():
    assert loading_cost.searched(2) > loading_cost.all_loaded(5, 2)
    assert loading_cost.searched(2) < loading_cost.all_loaded(20, 2)


# ------------------------------------------------------------------- a run, from a notebook, faked
class FakeModel:
    """Knows the right tool. With similar names it always takes the first tool of the list."""

    calls, limit, most_tools, dropped = 0, None, 60, False

    def __init__(self, name):
        self.name = name

    def _count(self):
        if FakeModel.limit is not None and FakeModel.calls >= FakeModel.limit:
            raise ModelUnavailable("the free daily limit is used up")
        FakeModel.calls += 1

    def embed(self, texts):
        self._count()
        return [[float(len(t)), 1.0, float(sum(map(ord, t)) % 97)] for t in texts]

    def ask(self, messages, max_tokens, tools):
        if len(tools) > FakeModel.most_tools:
            raise ValueError("answered 400: too many tools")
        self._count()
        request = next(r for r in REQUESTS if r["text"] == messages[1]["content"])
        names = [t["function"]["name"] for t in tools]
        name = request["key"] if request["key"] in names else names[0]
        return {**reply(name, arguments=json.dumps({"x": request["argument"]})), "text": "", "seconds": 1.0,
                "prompt_tokens": len(json.dumps(tools[:20] if FakeModel.dropped else tools)) // 4, "completion_tokens": 50, "attempts": 1}


@pytest.fixture
def fake():
    FakeModel.calls, FakeModel.limit, FakeModel.most_tools, FakeModel.dropped = 0, None, 60, False
    return FakeSpark()


def run(fake, monkeypatch, **widgets):
    return json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, **widgets))


def test_the_notebook_stops_at_the_daily_limit_and_resumes(fake, monkeypatch):
    FakeModel.limit = 40
    out = run(fake, monkeypatch)
    assert 0 < out["new_calls"] < 40 and out["answers"] == out["new_calls"] and out["advice"] is None
    FakeModel.limit = None
    again = run(fake, monkeypatch)
    assert out["new_calls"] + again["new_calls"] == 100 == again["answers"]
    right = {line["arm"]: line["right"] for line in again["arms"]}
    assert right["clear_5"] == right["clear_20"] == right["clear_60"] == 100.0 and right["overlap_20"] < 50
    assert again["advice"] == "Run stage 'full'."
    calls = FakeModel.calls
    assert run(fake, monkeypatch)["new_calls"] == 0 and FakeModel.calls == calls


def test_the_full_run_has_the_three_tests(fake, monkeypatch):
    out = run(fake, monkeypatch, stage="full", max_calls="2000")
    assert out["answers"] == 600 and out["largest"] == "clear_60"
    tested = {(p["A"], p["B"]): p for p in out["pairs"] if "p_holm" in p}
    assert set(tested) == {("clear_20", "overlap_20"), ("length", "overlap"), ("clear_60", "few_clear")}
    assert tested["length", "overlap"]["clusters"] == 20
    assert tested["length", "overlap"]["difference"] == pytest.approx(-tested["clear_20", "overlap_20"]["difference"])


def test_sixty_tools_refused(fake, monkeypatch):
    FakeModel.most_tools = 32
    out = run(fake, monkeypatch)
    assert out["largest"] == "clear_30" and out["answers"] == 100
    assert "clear_30" in {line["arm"] for line in out["arms"]}


def test_sixty_tools_accepted_but_dropped(fake, monkeypatch):
    FakeModel.dropped, FakeModel.limit = True, 60
    first = run(fake, monkeypatch)
    assert first["largest"] == "clear_60" and first["answers"] < 100
    FakeModel.limit = None
    out = run(fake, monkeypatch)                             # the arm changes, half-way through the pilot
    assert out["largest"] == "clear_30" and out["advice"]
    assert run(fake, monkeypatch)["new_calls"] == 0


def test_the_real_message_of_the_daily_limit_stops_and_keeps_the_answers(fake):
    """Free Edition answers 400, which is no refusal of the request."""
    good = {"choices": [{"message": {"content": "", "tool_calls": reply("order_status")["tool_calls"]},
                         "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 9, "completion_tokens": 9}}
    replies = [types.SimpleNamespace(status_code=200, headers={}, json=lambda: good)] * 3 + [
        types.SimpleNamespace(status_code=400, headers={}, text="you have hit your free daily limit")]
    client = types.SimpleNamespace(config=types.SimpleNamespace(host="", authenticate=dict))
    model = Model("m", client, post=lambda *_, **__: replies.pop(0), sleep=lambda _: None)
    tasks = [tool_arms.make_task(r) for r in REQUESTS[:10]]
    assert tool_experiment.run(fake, "lakeshore_context.main.t", "x", tasks, model, ["clear_5"]) == 3
    assert fake.sql("SELECT COUNT(*) FROM lakeshore_context.main.t").collect()[0][0] == 3 and not replies


def test_an_empty_table_is_no_error(fake, monkeypatch):
    out = run(fake, monkeypatch, max_calls="0")
    assert out["answers"] == 0 and FakeModel.calls == 0


def test_the_token_budget_stops_the_run(fake):
    tasks = [tool_arms.make_task(r) for r in REQUESTS[:10]]
    table = "lakeshore_context.main.t"
    new = tool_experiment.run(fake, table, "x", tasks, FakeModel("m"), ["clear_60"], token_budget=20_000)
    assert 0 < new < 10 and tool_experiment.tokens_spent(fake, table, "x") <= 20_000


def test_changed_texts_leave_no_old_answers(fake):
    tasks = [tool_arms.make_task(r) for r in REQUESTS[:2]]
    table = "lakeshore_context.main.t"
    tool_experiment.run(fake, table, "x", tasks, FakeModel("m"), ["clear_5"])
    rows = [r.asDict() for r in fake.sql(f"SELECT * FROM {table}").collect()]
    assert len(tool_experiment.current(rows, tasks)) == 2
    tasks[0]["arms"]["clear_5"]["tools"][0]["function"]["description"] += " New."
    assert len(tool_experiment.current(rows, tasks)) == 1
