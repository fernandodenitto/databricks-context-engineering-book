"""Experiment 7: every job has one answer that its records prove, the arms differ only as they should, runs resume."""

import json
import re
import sys
from datetime import date, timedelta

import local_shop  # noqa: F401  (puts the folders on the path)
import pytest
from fake_tables import ROOT, FakeSpark, run_notebook

CHAPTER = ROOT / "chapters" / "14-several-agents-long-tasks"
sys.path.insert(0, str(CHAPTER))

import ch14_analysis as analysis  # noqa: E402
import ch14_design as design  # noqa: E402
import handoff_examples  # noqa: E402
import restock_jobs  # noqa: E402
import team_arms  # noqa: E402
from ctxlab import handoff, team_experiment  # noqa: E402
from ctxlab.agent import Agent, ScriptedModel, ToolError  # noqa: E402
from ctxlab.long_task import Plan  # noqa: E402
from ctxlab.models import ModelUnavailable  # noqa: E402

NOTEBOOK = CHAPTER / "14-several-agents-long-tasks.py"
JOBS = [restock_jobs.make_job(n, level) for level in restock_jobs.LEVELS for n in design.PILOT_JOBS + design.FULL_JOBS]


# ------------------------------------------------------------------------------- the truth, from the texts alone
def solve(texts, label, quantity, ordered, needed):
    """Apply the written rules to the written records."""
    sellers = []
    for sid, price, days in re.findall(r"(S\d\d) \w+: \$([\d.]+) a unit, (\d+) days", texts[f"offers {label}"]):
        t = texts[f"supplier {sid}"]
        case, largest = int(re.search(r"cases of (\d+)", t)[1]), int(re.search(r"order (\d+) units", t)[1])
        start, end = map(date.fromisoformat, re.findall(r"\d{4}-\d\d-\d\d", t))
        arrival = ordered + timedelta(days=int(days))
        if largest >= quantity and arrival <= needed and not start <= ordered <= end:
            sellers.append((float(price), sid, case, arrival, re.search(r"Ships with (\w+)", t)[1]))
    (price, sid, case, arrival, carrier), second = sorted(sellers)[:2]
    units = next(u for u in range(quantity, quantity + case) if u % case == 0)
    houses = [(int(fee), town) for town, room, fee, by in re.findall(
        r"(\w+): room for (\d+) units, fee \$(\d+), served by (.+)", texts[f"warehouses {label}"])
        if int(room) >= units and carrier in by]
    return {"supplier": sid, "units": units, "arrival": arrival, "price": round(units * price, 2),
            "second": second[1], "warehouse": min(houses)[1]}


def test_the_records_prove_every_answer():
    for job in JOBS:
        for order in job["orders"].values():
            assert solve(job["texts"], order["label"], order["quantity"], order["ordered"],
                         order["needed"]) == order["truth"], job["task_id"]


def test_the_truth_is_never_ambiguous():
    for job in JOBS:
        for order in job["orders"].values():
            assert len({s["price"] for s in order["sellers"]}) == len(order["sellers"])
            cheapest = min(order["sellers"], key=lambda s: s["price"])
            assert cheapest["id"] != order["truth"]["supplier"]         # reading the offers alone is not enough


def test_the_two_orders_share_no_supplier():
    for job in JOBS:
        a, b = ({s["id"] for s in o["sellers"]} | {s["name"] for s in o["sellers"]} for o in job["orders"].values())
        assert not a & b


def test_same_number_same_job():
    assert restock_jobs.make_job(7)["texts"] == restock_jobs.make_job(7)["texts"]
    assert not set(design.PILOT_JOBS) & set(design.FULL_JOBS)


def test_only_the_dependent_text_leaves_the_supplier_open():
    for job in JOBS:
        assert job["orders"]["separable"]["truth"]["supplier"] in job["stage_2"]["separable"]
        assert job["orders"]["dependent"]["truth"]["supplier"] not in job["stage_2"]["dependent"]
        assert not re.search(r"S\d\d ", job["stage_1"])


# ------------------------------------------------------------------------------- the arms
def first_messages(job):
    return Agent(design.PaperBuyer(job), restock_jobs.INSTRUCTIONS, job["tools"]).run(job["stage_1"]).messages


def test_the_arms_differ_only_in_what_is_handed_over():
    job = JOBS[0]
    messages = first_messages(job)
    starts = {arm: team_arms.second_start(arm, messages, job, "dependent", "THE NOTE" if arm in team_arms.WRITERS else None)
              for arm in team_arms.ARMS["dependent"]}
    assert starts["one_agent"][0] == messages[1:]
    assert all(starts[a][0] == [] for a in ("task_only", "summary", "notes"))
    assert starts["summary"] == starts["notes"]                         # same frame, another text
    for history, question in starts.values():
        assert job["stage_2"]["dependent"] in question
    bare = starts["task_only"][1]
    assert job["stage_1"] in bare and "read the same records" in bare
    assert "S21" not in bare and "THE NOTE" not in bare


def test_the_writers_see_the_work_and_no_answer_of_ours():
    job = JOBS[0]
    messages = first_messages(job)
    asked = {arm: team_arms.note_request(arm, messages, job, "dependent")[0]["content"] for arm in team_arms.WRITERS}
    assert team_arms.note_request("task_only", messages, job, "dependent") is None
    for text in asked.values():
        assert "At most 100 words" in text and job["stage_2"]["dependent"] in text
        assert job["orders"]["dependent"]["truth"]["warehouse"] not in text        # belongs to stage 2, never read yet
    assert asked["summary"].split("</next_task>")[0] == asked["notes"].split("</next_task>")[0]


def test_answers_are_read_and_judged():
    assert restock_jobs.first_supplier("Because.\n1 = S07 Hollis") == "S07"
    assert restock_jobs.first_supplier("no idea") is None
    assert restock_jobs.is_right("S07", "S07 Hollis") and not restock_jobs.is_right("S07", "S07 or S08")
    assert restock_jobs.is_right(10357.2, "$10,357.20") and restock_jobs.is_right("Pueblo", "pueblo")


# ------------------------------------------------------------------------------- the runner
class FakeModel(design.PaperBuyer):
    """The careful buyer for every job. It stops after `limit` calls, like a workspace out of quota."""

    calls, limit = 0, None
    wrong_supplier = False

    def __init__(self, name="fake", **_):
        super().__init__(JOBS[0])
        self.name = name

    def ask(self, messages, **options):
        cls = type(self)
        if cls.limit is not None and cls.calls >= cls.limit:
            raise ModelUnavailable("daily limit")
        cls.calls += 1
        text = "\n".join(str(m["content"]) for m in messages)
        self.job = next(j for j in JOBS if j["stage_1"] in text)
        reply = super().ask(messages, **options)
        if cls.wrong_supplier and "not attached" in text and "chooses" in text and not reply["tool_calls"]:
            reply["text"] = re.sub(r"1 = S\d\d", "1 = S99", reply["text"]).replace("2 = ", "2 = 9")
        return reply


@pytest.fixture
def fake():
    FakeModel.calls, FakeModel.limit, FakeModel.wrong_supplier = 0, None, False
    return FakeModel


def make_runner(spark, model, **options):
    return team_experiment.Runner(spark, "lab.team_runs", "ch14-test", model, restock_jobs.INSTRUCTIONS, team_arms.ARMS,
                                  team_arms.note_request, team_arms.second_start, **{"max_steps": 12, **options})


def lab():
    spark = FakeSpark()
    spark.sql("CREATE SCHEMA lab")
    return spark


def test_one_first_stage_for_all_arms_and_resume(fake, capsys):
    spark, jobs = lab(), JOBS[:2]
    fake.limit = 11
    first = make_runner(spark, fake())
    assert first.run(jobs) > 0 and "Stopped" in capsys.readouterr().out
    saved = spark.sql("SELECT SUM(prompt_tokens + completion_tokens) FROM lab.team_runs").collect()[0][0]
    assert saved == first.spent                                         # the broken run is in the count
    fake.limit = None
    second = make_runner(spark, fake())
    second.run(jobs)
    rows = team_experiment.read(spark, "lab.team_runs", "ch14-test")
    assert len(rows) == 2 * 9 and sum(r["leg"] == "first" for r in rows) == 2
    before = fake.calls
    assert make_runner(spark, fake()).run(jobs) == 0 and fake.calls == before
    assert len(second.finished(jobs)) == 12


def test_a_changed_text_asks_again(fake, monkeypatch):
    spark, jobs = lab(), JOBS[:1]
    make_runner(spark, fake()).run(jobs)
    monkeypatch.setattr(team_arms, "WORDS", 120)
    runner = make_runner(spark, fake())
    assert len(runner.finished(jobs)) == 4                              # the two arms with a note are gone
    assert runner.run(jobs) == 4                                        # two notes, and the runs that read them


def test_the_budget_stops_before_a_leg(fake, capsys):
    runner = make_runner(lab(), fake(), token_budget=40_000)
    runner.run(JOBS[:3])
    assert "could pass" in capsys.readouterr().out and runner.spent <= 40_000


# ------------------------------------------------------------------------------- the analysis
def test_the_tables(fake):
    jobs = JOBS[:4]
    fake.wrong_supplier = True
    runner = make_runner(lab(), fake())
    runner.run(jobs)
    branches = analysis.complete(runner.finished(jobs))
    lines = {t["arm"]: t for t in analysis.per_arm(branches, jobs)}
    assert lines["dependent notes"]["right"] == 100 and lines["dependent notes"]["all_five"] == 4
    assert lines["dependent task_only"]["right"] == 80 and lines["dependent task_only"]["contradicts"] == 4
    assert lines["dependent notes"]["contradicts"] == 0 and lines["separable task_only"]["contradicts"] is None
    assert analysis.first_stage_right(branches, jobs) == (4, 4)
    assert analysis.tokens_per_job(branches) * 4 == pytest.approx(runner.spent, abs=4)
    pairs = {(p["A"], p["B"]): p for p in analysis.tests(analysis.points(branches, jobs))}
    assert pairs["dependent task_only", "dependent notes"]["difference"] == pytest.approx(0.2)
    assert pairs["separable one_agent", "separable task_only"]["close"]
    cheap = analysis.same_budget(analysis.points(branches, jobs), [100, 10**9])
    assert cheap[0]["dependent notes"] == 0 and cheap[1]["dependent notes"] == 100


def test_the_rule_of_the_pilot():
    def table(**right):
        arms = [f"{k} {a}" for k, v in team_arms.ARMS.items() for a in v]
        return [{"arm": a, "jobs": 4, "right": right.get(a.replace(" ", "_"), 90)} for a in arms]
    say = lambda t, first=4, level="standard", pays=30: analysis.advice(t, first, 4, level, pays)     # noqa: E731
    assert "Run stage 'full'" in say(table())
    assert "Repair" in say(table(dependent_one_agent=60)) and "Repair" in say(table(), first=3)
    assert "harder" in say(table(dependent_task_only=95))
    assert "No full run" in say(table(dependent_task_only=100), level="harder")
    assert "No full run" in say(table(), pays=12)
    assert "not complete" in say(table()[:3])


def test_the_notebook(fake, monkeypatch):
    spark = FakeSpark()
    out = json.loads(run_notebook(NOTEBOOK, spark, monkeypatch, fake))
    assert out["new_legs"] == 36 and "harder" in out["advice"]           # the fake never errs
    again = json.loads(run_notebook(NOTEBOOK, spark, monkeypatch, fake, max_legs="0"))
    assert again["new_legs"] == 0 and again["arms"] == out["arms"]
    empty = json.loads(run_notebook(NOTEBOOK, FakeSpark(), monkeypatch, fake, max_legs="0"))
    assert empty["arms"] == [] and empty["advice"] is None


def test_the_estimate_fits_the_cap():
    per_job = sum(t for t, _ in design.mean_cost(design.FULL_JOBS).values())
    assert per_job * 34 < 0.7 * design.TOKEN_BUDGET


# ------------------------------------------------------------------------------- the tools of the chapter
def test_a_sub_agent_sees_only_the_task():
    inner = ScriptedModel("Pueblo")
    tool = handoff.as_tool("book", "Books.", Agent(inner, "You book.", []))
    Agent(ScriptedModel(("book", '{"task": "Book it"}'), "ok"), "You lead.", [tool]).run("A long story")
    assert [m["content"] for m in inner.seen[0]] == ["You book.", "Book it"]
    with pytest.raises(ToolError):
        handoff.as_tool("book", "Books.", Agent(ScriptedModel(""), "", [])).function(task="x")


def test_the_shelf_keeps_what_the_report_leaves_out():
    shelf = handoff.Shelf()
    report = shelf.report("x" * 3000, "Fine.", {"units": 105})
    assert "x" * 10 not in report and "UNITS: 105" in report
    opened = shelf.tool().function(reference="result-1")
    assert opened.startswith("xxx") and "1000 more characters" in opened
    with pytest.raises(ToolError):
        shelf.tool().function(reference="nope")


def test_the_plan_survives_a_restart(tmp_path):
    plan = Plan(handoff_examples.STEPS, tmp_path / "p.json")
    assert plan.waves() == [["supplier", "photos"], ["units"], ["warehouse"], ["announce"]]
    plan.finish("supplier", "S21")
    assert Plan(handoff_examples.STEPS, tmp_path / "p.json").ready() == ["photos", "units"]
    with pytest.raises(ValueError):
        Plan({"a": {"task": "", "needs": ["b"]}, "b": {"task": "", "needs": ["a"]}}, tmp_path / "q.json")


def test_the_examples_run(capsys, tmp_path):
    handoff_examples.contradiction()
    handoff_examples.flood()
    handoff_examples.checkpoint(tmp_path)
    out = capsys.readouterr().out
    assert "S57 Quarry" in out and "not told: []" in out and "ready after the restart: ['photos', 'warehouse']" in out
