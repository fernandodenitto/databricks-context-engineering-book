"""Experiment of Chapter 5: the labels can be read from the text, the prompts differ only as they should, runs resume."""

import json
import re
import sys
import types
from collections import Counter

import local_shop  # noqa: F401  (puts the folders on the path)
import pytest
from fake_tables import ROOT, FakeSpark, run_notebook

CHAPTER = ROOT / "chapters" / "05-instructions-and-examples"
sys.path.insert(0, str(CHAPTER))

import ch05_design  # noqa: E402
import choose_examples  # noqa: E402
import prompt_parts  # noqa: E402
import triage_optimizer  # noqa: E402
import triage_prompts  # noqa: E402
import triage_report  # noqa: E402
import triage_tickets  # noqa: E402
from ctxlab import labels, text_experiment  # noqa: E402
from ctxlab.models import ModelUnavailable  # noqa: E402

NOTEBOOK, OPTIMIZE = CHAPTER / "05-instructions-and-examples.py", CHAPTER / "05-optimize-prompt.py"
PARTS = ("train", "check", "pilot", "full")

# A second way to the topics: words that only one topic uses. Never sees how a ticket was made.
CLUES = {
    "shipping_delay": r"never came|Tracking|tracking number|still waiting for|nothing reached my door|delivery date|"
                      r"should have been here|no scan|express delivery|depot|sorting center|moved back|will come today",
    "damaged_item": r"crack|torn|bent on|a hole|broken|fell off|dent|crushed|rip in|scratched|burn mark|water damage",
    "refund_status": r"money|refund|paid me back|paid back|wait for the credit|my returned",
    "wrong_item": r"got something else|another product|somebody else's order|on my invoice|in blue and received|"
                  r"just a different article|did not order what you sent|a different model|something I do not need|"
                  r"mixed up|completely different thing|not the one I chose|contents say otherwise",
    "sizing": r"usual size|size up|too loose|match your chart|size I always|larger one|much wider|two sizes|"
              r"size for children|that narrow|smaller one|too long",
    "product_question": r"weight of|heavy rain|How do I clean|Which material|two-week trip|below zero|repair kit|"
                        r"How small|new version|recycled|store the|beginner|spare parts",
}


def topics_in(body):
    """The topics of a ticket, from its opening sentences: what comes after a turn starts a new topic."""
    turn = "|".join(re.escape(t) for t in triage_tickets.TURNS)
    body = body.split(". ", 1)[1]                                        # without the greeting
    return [{t for t, clue in CLUES.items() if re.search(clue, part)} for part in re.split(turn, body)]


@pytest.mark.parametrize("part", PARTS)
def test_the_text_alone_gives_the_label(part):
    for row in triage_tickets.tickets(part):
        found = topics_in(row["body"])
        assert all(len(f) == 1 for f in found), (row, found)
        found = [f.pop() for f in found]
        assert set(found) == set(row["topics"].split("+"))
        assert len(found) == (2 if row["kind"] == "borderline" else 1)
        assert row["label"] == min(found, key=triage_tickets.ORDER.index)


def test_numbers_printed_in_the_book():
    full = triage_tickets.tickets("full")
    assert Counter(r["kind"] for r in full) == {"borderline": 120, "clear": 60}
    border = [r for r in full if r["kind"] == "borderline"]
    assert Counter(r["label"] for r in border) == {
        "shipping_delay": 40, "damaged_item": 32, "refund_status": 24, "wrong_item": 16, "sizing": 8}
    assert set(Counter(r["topics"] for r in border).values()) == {8}
    told_first = sum(topics_in(r["body"])[0] == {r["label"]} for r in border)
    assert told_first == 60                               # answering with the first topic gives one half
    assert [len(triage_tickets.tickets(p)) for p in PARTS] == [42, 21, 42, 180]


def test_parts_share_no_ticket_and_held_out_shares_no_sentence():
    bodies = [r["body"] for p in PARTS for r in triage_tickets.tickets(p)]
    assert len(bodies) == len(set(bodies))
    said = lambda words: {s for group in words.values() for part in group for s in part}              # noqa: E731
    assert not said(triage_tickets.DEV) & said(triage_tickets.HELD_OUT)
    assert triage_tickets.tickets("full") == triage_tickets.tickets("full")


def test_the_other_order_changes_labels_and_nothing_else():
    a, b = triage_tickets.tickets("full"), triage_tickets.tickets("full", triage_tickets.OTHER_ORDER)
    assert [r["body"] for r in a] == [r["body"] for r in b]
    changed = [x for x, y in zip(a, b) if x["label"] != y["label"]]
    assert len(changed) == 80 and all(r["kind"] == "borderline" for r in changed)     # ten pairs of fifteen


# --------------------------------------------------------------------------------- the prompts
def examples_in(prompt):
    return re.findall(r"^Ticket: (.+)\nLabel: (\w+)$", prompt, re.M)


@pytest.mark.parametrize("order", triage_tickets.ORDERS.values())
def test_arms(order):
    arms = triage_prompts.system_prompts(order)
    assert list(arms) == ["hand", "one_rule", "three_typical", "three_chosen", "twelve"]
    assert all(p.startswith(triage_prompts.HAND) for p in arms.values())
    listed = re.findall(r"^- (\w+):", triage_prompts.HAND, re.M)
    assert listed == sorted(order)                                       # does not give the rule away
    assert not re.search(r"two topics|more than one", triage_prompts.HAND)
    typical, chosen, twelve = (examples_in(arms[a]) for a in ("three_typical", "three_chosen", "twelve"))
    assert [e[1] for e in typical] == [e[1] for e in chosen]             # the same labels in the same order
    assert (len(typical), len(chosen), len(twelve)) == (3, 3, 12)
    assert set(Counter(e[1] for e in twelve).values()) == {2} and set(chosen) <= set(twelve)
    truth = {r["body"]: r for r in triage_tickets.tickets("train", order)}
    assert all(truth[body]["label"] == label for body, label in typical + chosen + twelve)
    assert {truth[b]["kind"] for b, _ in typical} == {"clear"}
    assert {truth[b]["kind"] for b, _ in chosen} == {"borderline"}


def test_winning_topic_is_not_always_told_first():
    twelve = examples_in(triage_prompts.system_prompts()["twelve"])
    first = [topics_in(b)[0] == {label} for b, label in twelve if len(topics_in(b)) == 2]
    assert len(first) == 9 and 4 <= sum(first) <= 5


def test_the_plan_fits_the_budget():
    full, pilot = ch05_design.tokens_per_arm("full"), ch05_design.tokens_per_arm("pilot")
    pilot.pop("optimized")
    assert 180 * sum(full.values()) + 42 * sum(pilot.values()) <= ch05_design.TOKEN_BUDGET
    assert ch05_design.OPTIMIZER_BUDGET < ch05_design.OPTIMIZER_LIMIT
    assert ch05_design.TOKEN_BUDGET + ch05_design.OPTIMIZER_LIMIT <= 1_500_000


# ------------------------------------------------------------------------------- reading labels
@pytest.mark.parametrize("reply, expected", [
    ("sizing", "sizing"), ("**Refund_status**\n", "refund_status"), ("The label is `wrong_item`.", "wrong_item"),
    ("sizing or wrong_item", None), ("", None), ("refund", None)])
def test_read_label(reply, expected):
    assert labels.read_label(reply, triage_prompts.LABELS) == expected


def test_a_reply_becomes_a_numbered_answer():
    model = types.SimpleNamespace(ask=lambda m, **o: {"text": "sizing", "completion_tokens": 5})
    reply = labels.LabelModel(model, triage_prompts.LABELS).ask([])
    assert reply["text"] == "sizing\n1 = sizing"
    assert text_experiment.read_answers(reply["text"]) == {1: "sizing"}


@pytest.mark.parametrize("text", ["1. shipping_delay\n2. sizing", "1 = sizing or wrong_item", "1: refund", ""])
def test_a_numbered_list_without_one_clear_label_is_missing(text):
    model = types.SimpleNamespace(ask=lambda m, **o: {"text": text, "completion_tokens": 5})
    reply = labels.LabelModel(model, triage_prompts.LABELS).ask([])
    task = {"questions": [{"question_id": "x", "truth": "shipping_delay"}]}
    row, = text_experiment.score(task, reply, 2000)
    assert (row["status"], row["is_correct"]) == ("missing", False) and text.split("\n")[0] in reply["text"]


# ------------------------------------------------------------------ a model that follows its prompt
class FakeModel:
    """Finds the topics with patterns. It knows the rule only if the prompt states it, or if the examples
    show the pair. Otherwise it takes the topic that is told first."""

    calls, limit = 0, None

    def __init__(self, name):
        self.name = name

    def ask(self, messages, max_tokens):
        if FakeModel.limit is not None and FakeModel.calls >= FakeModel.limit:
            raise ModelUnavailable("the free daily limit is used up")
        FakeModel.calls += 1
        if len(messages) == 1:                                            # the call that rewrites a prompt
            return {"text": f"```\n{triage_prompts.system_prompts()['one_rule']}\n```", "prompt_tokens": 1000,
                    "completion_tokens": 500}
        system, body = messages[0]["content"], messages[1]["content"].removeprefix("Ticket: ")
        found = [f.copy().pop() for f in topics_in(body)]
        label, rule = found[0], re.search(r"in this list: (.+)\.", system)
        if rule:
            label = min(found, key=rule[1].split(", ").index)
        for example, given in examples_in(system):
            if len(found) == 2 and {t for f in topics_in(example) for t in f} == set(found):
                label = given
        size = sum(len(m["content"]) for m in messages)
        return {"text": label, "finish_reason": "stop", "tool_calls": [], "prompt_tokens": size // 4,
                "completion_tokens": 50, "seconds": 1.0, "attempts": 1}


@pytest.fixture
def fake():
    FakeModel.calls, FakeModel.limit = 0, None
    return FakeSpark()


def run(fake, monkeypatch, **widgets):
    return json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, log_runs="no", **widgets))


def test_the_pilot_stops_at_the_daily_limit_and_resumes(fake, monkeypatch):
    FakeModel.limit = 53
    out = run(fake, monkeypatch)
    assert out["new_calls"] == 53
    FakeModel.limit = None
    out = run(fake, monkeypatch)
    assert out["new_calls"] == 157 and out["answers"] == 210
    right = {(line["kind"], line["arm"]): line["accuracy"] for line in out["arms"]}
    assert right["borderline", "hand"] == 50.0 and right["borderline", "one_rule"] == 100.0
    assert right["borderline", "three_chosen"] == 60.0 and right["borderline", "twelve"] == 80.0
    assert {right["clear", a] for a in ("hand", "one_rule", "twelve")} == {100.0}
    assert out["advice"].startswith("There is room")
    assert run(fake, monkeypatch, max_calls="0")["new_calls"] == 0


def test_answers_to_an_older_prompt_do_not_count(fake, monkeypatch):
    run(fake, monkeypatch)
    monkeypatch.setattr(triage_prompts, "HAND", triage_prompts.HAND.replace("torn or stained", "torn, bent or stained"))
    out = run(fake, monkeypatch)
    assert out["new_calls"] == 210 and out["answers"] == 210              # 420 are in the table
    assert {line["answers"] for line in out["arms"]} == {30, 12}


def test_the_full_run_waits_for_the_optimizer(fake, monkeypatch):
    assert run(fake, monkeypatch, stage="full")["advice"].startswith("Run 05-optimize-prompt")
    rule = triage_prompts.system_prompts()["one_rule"]
    fake.sql("CREATE TABLE IF NOT EXISTS lakeshore_context.lab.ch05_prompts (order_name STRING, template STRING, "
             "version STRING, score_before DOUBLE, score_after DOUBLE, calls INT, tokens INT, saved_at TIMESTAMP)")
    fake.createDataFrame([("standard", rule + " ", "3", 0.5, 1.0, 1, 1, None)], "x STRING").write.mode(
        "append").saveAsTable("lakeshore_context.lab.ch05_prompts")
    out = run(fake, monkeypatch, stage="full")
    assert out["new_calls"] == 1080 and out["answers"] == 1080
    pairs = {(p["A"], p["B"]): p for p in out["pairs"]}
    assert pairs["hand", "one_rule"]["difference"] == 0.5 and pairs["hand", "one_rule"]["p_holm"] < 0.01
    assert pairs["hand", "one_rule"]["clusters"] == 15 and "p_holm" not in pairs["one_rule", "twelve"]
    assert all(line["lost"] == 0 and line["highest"] == 6.0 for line in out["broken"])
    shown = {(line["arm"], line["pairs"]): (line["hand"], line["right"]) for line in out["exposure"]}
    assert shown["twelve", "shown"] == (50.0, 100.0) and shown["twelve", "not shown"] == (50.0, 50.0)
    price = {line["arm"]: line for line in out["price"]}
    assert price["one_rule"]["points_gained"] == 50.0 and "points_per_100_tokens" not in price["hand"]


def test_one_part_left_out_at_a_time(fake, monkeypatch):
    parts = prompt_parts.by_hand()
    assert [prompt_parts.tokens(t) for t in parts.values()] == [35, 85, 9, 35, 145]              # printed in the book
    versions = prompt_parts.leave_one_out(parts)
    assert prompt_parts.tokens(versions["whole"]) == 311 and len(versions) == 6
    for name, text in parts.items():
        assert text in versions["whole"] and text not in versions[f"without {name}"]
    out = run(fake, monkeypatch, stage="parts")
    assert out["new_calls"] == 252 and out["advice"] is None
    price = {line["arm"]: line for line in out["price"]}
    assert price["whole"]["points_gained"] == 0 and price["without rule"]["points_gained"] < 0
    assert price["without examples"]["points_gained"] >= 0


def test_examples_under_a_budget():
    train = triage_tickets.tickets("train")
    seen = []
    for budget in (150, 300, 600):
        chosen = choose_examples.choose(train, budget, weight=lambda item: 2 if "+" in item else 1)
        cost = sum(map(choose_examples.cost, chosen))
        assert cost <= budget and len({t["ticket_id"] for t in chosen}) == len(chosen)
        seen.append((len(chosen), cost, len({t["label"] for t in chosen}), len({t["topics"] for t in chosen if "+" in t["topics"]})))
    assert seen == [(3, 125, 3, 3), (7, 286, 6, 6), (13, 590, 5, 13)]                            # printed in the book


def test_the_rule_after_the_pilot():
    table = lambda clear, border: [{"kind": "clear", "arm": "hand", "accuracy": clear},               # noqa: E731
                                   {"kind": "borderline", "arm": "hand", "accuracy": border}]
    assert "unclear" in triage_report.advice(table(80, 50))
    assert "no room" in triage_report.advice(table(95, 85))
    assert triage_report.advice([]) is None


# ---------------------------------------------------------------------------------- the optimizer
def test_the_meter_remembers_the_daily_limit(fake):
    meter = triage_optimizer.Meter(FakeModel("m"), token_budget=10_000, token_limit=20_000)
    ticket = triage_tickets.tickets("train")[0]
    assert meter.label(triage_prompts.HAND, ticket["body"]) in triage_prompts.LABELS and not meter.stop()
    FakeModel.limit = 1
    for _ in range(2):
        with pytest.raises(ModelUnavailable):
            meter.label(triage_prompts.HAND, ticket["body"])
    assert meter.stop() and "daily limit" in meter.problem


def test_the_meter_counts_rewrites_and_never_passes_its_limit(fake):
    meter = triage_optimizer.Meter(FakeModel("m"), token_budget=5_000, token_limit=12_000)
    assert "in this list" in meter.rewrite("Improve this.") and meter.tokens == 1_500 and meter.rewrites == 1
    with pytest.raises(ModelUnavailable):
        while True:
            meter.rewrite("Improve this.")
    assert 5_000 < meter.tokens <= 12_000 and "12,000" in meter.problem


def test_any_error_makes_the_result_invalid():
    def broken(messages, **options):
        raise ValueError("m answered 403: no permission")
    meter = triage_optimizer.Meter(types.SimpleNamespace(ask=broken), token_budget=5_000, token_limit=9_000)
    with pytest.raises(ValueError):
        meter.rewrite("Improve this.")
    assert meter.stop() and "403" in meter.problem


def test_verdict():
    assert triage_optimizer.verdict("sizing", "sizing") == (1.0, "Right.")
    assert "should be sizing, the reply gave wrong_item" in triage_optimizer.verdict("wrong_item", "sizing")[1]
    assert "no single label" in triage_optimizer.verdict("Failed to invoke", "sizing")[1]


def test_the_optimizer_never_sees_the_full_run():
    seen = {r["inputs"]["ticket"] for p in ("train", "check") for r in triage_optimizer.records(p, triage_tickets.ORDER)}
    assert not seen & {r["body"] for p in ("pilot", "full") for r in triage_tickets.tickets(p)}


class FakeMlflow(types.ModuleType):
    """Just enough of MLflow: a registry in a list, and an optimizer that tries two rewrites."""

    def __init__(self, answers_fail_after=None):
        super().__init__("mlflow")
        self.versions, self.fail = [], answers_fail_after
        self.set_registry_uri = lambda uri: None
        self.genai = types.SimpleNamespace(
            register_prompt=self.register, load_prompt=self.load, set_prompt_alias=lambda **_: None,
            optimize_prompts=self.optimize)

    def register(self, name, template, commit_message=None):
        number = len(self.versions) + 1
        self.versions.append(types.SimpleNamespace(version=number, template=template, uri=number, format=lambda: template))
        return self.versions[-1]

    def load(self, uri):
        return self.versions[uri - 1] if isinstance(uri, int) else self.versions[1]

    def optimize(self, predict_fn, train_data, prompt_uris, optimizer, scorers):
        def score():
            values = []
            for record in optimizer["gepa_kwargs"]["valset"]:
                try:
                    reply = predict_fn(**record["inputs"])
                except Exception as error:                                # what MLflow does
                    reply = f"Failed to invoke the predict_fn: {error}"
                values.append(scorers[0](reply, record["expectations"]).value)
            return sum(values) / len(values)
        before, original = score(), self.versions[0]
        after = 0.0
        if not any(stop(None) for stop in optimizer["gepa_kwargs"]["stop_callbacks"]):
            try:
                rule = optimizer["gepa_kwargs"]["reflection_strategy"]("Improve this.").strip("`\n")
            except Exception:                                             # what GEPA does
                rule = original.template
            self.versions[0] = types.SimpleNamespace(format=lambda: rule)
            after = score()
            self.versions[0] = original
        return types.SimpleNamespace(optimized_prompts=[self.register("p", triage_prompts.system_prompts()["one_rule"])],
                                     initial_eval_score=before, final_eval_score=after)


@pytest.mark.parametrize("limit, saved", [(None, True), (15, False), (21, False), (30, False)])
def test_the_optimizer_notebook(fake, monkeypatch, limit, saved):
    fake.sql("CREATE SCHEMA IF NOT EXISTS lakeshore_context.lab")
    mlflow, FakeModel.limit = FakeMlflow(), limit
    for name, content in {"mlflow": mlflow, "mlflow.entities": {"Feedback": types.SimpleNamespace},
                          "mlflow.genai": {}, "mlflow.genai.optimize": {"GepaPromptOptimizer": lambda **k: k},
                          "mlflow.genai.scorers": {"scorer": lambda f: f}, "gepa": {}, "gepa.proposer": {},
                          "gepa.proposer.reflective_mutation": {},
                          "gepa.proposer.reflective_mutation.reflection_lm": {"StatelessReflectionLM": lambda f: f},
                          }.items():
        if isinstance(content, dict):
            module = types.ModuleType(name)
            module.__dict__.update(content)
            content = module
        monkeypatch.setitem(sys.modules, name, content)
    out = json.loads(run_notebook(OPTIMIZE, fake, monkeypatch, FakeModel))
    assert out["saved"] is saved
    if saved:
        assert out["after"] == 1.0 and out["before"] < 1 and out["calls"] == 42 and out["rewrites"] == 1
        assert fake.sql("SELECT COUNT(*) FROM lakeshore_context.lab.ch05_prompts").collect()[0][0] == 1
    else:
        assert "daily limit" in out["problem"]
