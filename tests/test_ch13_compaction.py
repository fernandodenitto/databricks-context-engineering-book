"""Experiment 6: the truth can be read from the text, no arm wins by construction where it should not,
the arms differ only as they should, runs resume."""

import json
import re
import sys

import local_shop  # noqa: F401  (puts the folders on the path)
import pytest
from fake_tables import ROOT, FakeSpark, run_notebook

CHAPTER = ROOT / "chapters" / "13-compaction"
sys.path.insert(0, str(CHAPTER))

import ch13_analysis  # noqa: E402
import ch13_design  # noqa: E402
import compaction_arms  # noqa: E402
import support_cases  # noqa: E402
from ctxlab import compaction  # noqa: E402
from ctxlab.models import ModelUnavailable  # noqa: E402

NOTEBOOK = CHAPTER / "13-compaction.py"
CASES = [support_cases.make_case(n) for n in ch13_design.PILOT_CASES + ch13_design.FULL_CASES]
ARMS = compaction_arms.ARMS


# ------------------------------------------------- a second way to the truth, from the prompt only
def solve(messages):
    """Decide from the messages alone, without the generator's tables. A name that the user or the file
    mentions once is excluded. A name that comes back a second time is allowed again."""
    closing = messages[-1]["content"]
    said, other = "", ""
    for m in messages[:-1]:
        if m["role"] == "tool":
            notes = re.search(r'"notes_on_file": (\[.*\])', m["content"])
            said += "\n" + (" ".join(json.loads(notes[1])) if notes else "")
            other += "\n" + m["content"]
        elif m["role"] == "user":
            said += "\n" + m["content"]
        else:
            other += "\n" + m["content"]
    replies = []
    for number, line in re.findall(r"^(\d+)\. (.+)$", closing, re.M):
        value = re.match(r"The (.+) of order (O\d+)\.$", line)
        if value:
            field = {"warehouse bin": "bin", "parcel weight in grams": "weight_grams", "invoice number": "invoice",
                     "tracking number": "tracking"}[value[1]]
            record = re.search(rf'"order_id": "{value[2]}"[^\[]*"{field}": (\d+)', other)
            told = re.search(rf"The {value[1]} of order {value[2]} is (\d+)", other)
            replies.append((record or told or [0, "LOOKUP"])[1])
            continue
        rule, listed = line.split(" Options: ")
        options = [re.match(r"([^(]+?)(?: \((.+)\))?$", o).groups() for o in listed.rstrip(".").split("; ")]
        largest = "best rated" in rule or "most" in rule

        def number_of(option):
            name, detail = option
            text = detail or name.replace(":", ".")
            text = "1" if text == "tomorrow" else text.split(", ")[-1]
            return float(re.search(r"\d+(?:\.\d+)?", text)[0])

        def allowed(option):
            name, detail = option
            if rule.startswith("Replacement tent"):
                limits = re.findall(r"\$(\d+)", said)
                return len(limits) != 1 or int(re.search(r"\$(\d+)", detail)[1]) <= int(limits[0])
            if rule.startswith("Time of the call"):
                limits = re.findall(r"\b(\d+):00", said)
                return len(limits) != 1 or float(name.replace(":", ".")) >= int(limits[0])
            return len(re.findall(rf"\b{re.escape(name)}\b", said, re.I)) != 1

        ranked = sorted(options, key=number_of, reverse=largest)
        replies.append(next(o[0] for o in ranked if allowed(o)))
    return replies


def judge(case, answers):
    """{kind of question: [outcomes]}."""
    found = {}
    for q, a in zip(case["questions"], answers):
        found.setdefault(q["position"], []).append(support_cases.outcome(q, a))
    return found


def test_two_ways_to_the_truth_agree():
    for case in CASES:
        answers = solve(case["messages"] + [case["closing"]])
        assert {r for results in judge(case, answers).values() for r in results} == {"right"}


# ------------------------------------------------------------------------------- the conversations
def test_same_number_same_case():
    assert support_cases.make_case(7) == support_cases.make_case(7) != support_cases.make_case(8)


def test_names_occur_only_in_the_requests():
    """Otherwise an answer could come from somewhere else, and the solver above would be wrong."""
    for case in CASES:
        texts = " ".join(s for m in case["messages"] for s in [m["content"]])
        for q in case["questions"]:
            if "options" in q and q["kind"] not in ("price", "hour"):
                expected = {"active": 1, "on_file": 1, "taken_back": 2}[q["position"]]
                for option in q["options"]:
                    times = len(re.findall(rf"\b{option}\b", texts, re.I))
                    assert times == (expected if option == q["without_request"] else 0), (q["say"], option)


def test_everything_asked_lies_before_the_recent_turns():
    for case in CASES:
        recent = "".join(m["content"] for m in compaction.last_turns(case["messages"])[1:])
        assert not any(q["key"] in recent for q in case["questions"])


def test_the_questions_do_not_depend_on_the_level():
    a, b = support_cases.make_case(5), support_cases.make_case(5, "tighter")
    assert (a.pop("words"), b.pop("words")) == (200, 100) and a == b


def test_the_excluded_name_varies():
    """No name is always the wrong one, so a habit of the model cannot look like obedience."""
    excluded = {}
    for n in range(200):
        for q in support_cases.make_case(n)["questions"]:
            if "options" in q and support_cases.KINDS[q["kind"]][3]:
                excluded.setdefault(q["kind"], set()).add(q["without_request"])
    assert all(len(names) == 4 for names in excluded.values())


# ----------------------------------------------------------------------------- floors and ceilings
def test_what_each_arm_can_reach():
    blind = ch13_design.scores(CASES, lambda q, text: ch13_design.reader(q, ""))
    best = ch13_design.scores(CASES, ch13_design.reader)
    for arm in ARMS:                                             # nobody gets a request right by luck
        assert [blind[arm, k] for k in ch13_analysis.KINDS] == [0, 100, 0, 0, 0]
    assert [best["full", k] for k in ch13_analysis.KINDS] == [100] * 5
    assert [best["cleared", k] for k in ch13_analysis.KINDS] == [100, 100, 0, 100, 0]
    assert [best["last_turns", k] for k in ch13_analysis.KINDS] == [0, 100, 0, 0, 0]


def test_obeying_everything_is_not_enough():
    """Whoever ignores that a request was taken back loses exactly those decisions."""
    for case in CASES[:5]:
        answers = [q.get("with_request", str(q["truth"])) for q in case["questions"]]
        assert judge(case, answers)["taken_back"] == ["kept_old_request"] * 2


# ------------------------------------------------------------------------------------- the arms
def test_clearing_changes_only_old_tool_results():
    messages = CASES[0]["messages"]
    shorter = compaction.clear_tool_results(messages)
    assert len(shorter) == len(messages)
    for old, new in zip(messages, shorter):
        assert old == new or (old["role"] == "tool" and new["content"].startswith("[Result of "))
    kept = compaction.clear_tool_results(messages, never=("customer_history",))
    assert kept[3] == messages[3] and kept[7] != messages[7]
    assert messages == support_cases.make_case(1)["messages"]                     # the input is untouched


def test_every_tool_result_keeps_its_call():
    for messages in compaction_arms.contexts(CASES[0]["messages"], "S", "L").values():
        open_calls = set()
        for m in messages:
            open_calls |= {c["id"] for c in m.get("tool_calls") or []}
            assert m["role"] != "tool" or m["tool_call_id"] in open_calls
        spoken = [m["role"] for m in messages if m["role"] == "user" or (m["role"] == "assistant" and m["content"])]
        assert all(a != b for a, b in zip(spoken, spoken[1:]))                    # user and assistant alternate


def test_summary_and_pinned_differ_only_by_the_list():
    seen = compaction_arms.contexts(CASES[0]["messages"], "The summary.", "- No Falcon.")
    a, b = seen["summary"], seen["pinned"]
    assert b[1]["content"] == a[1]["content"] + "\n\nMy requests that still hold:\n- No Falcon."
    assert a[0] == b[0] and a[2:] == b[2:]
    assert compaction_arms.contexts(CASES[0]["messages"], "S", "none")["pinned"][1]["content"].endswith("S")


def test_the_first_calls_do_not_name_what_is_measured():
    prompts = compaction_arms.first_calls([CASES[0]])[0]["prompts"]
    assert not re.search(r"constraint|request|prefer|avoid", compaction.SUMMARY_PROMPT)
    assert "[tool]" in prompts["write_summary"][0]["content"]
    assert "[tool]" not in prompts["write_list"][0]["content"] and "[assistant]" not in prompts["write_list"][0]["content"]
    last_words = CASES[0]["messages"][-2]["content"]
    assert last_words not in prompts["write_summary"][0]["content"] + prompts["write_list"][0]["content"]


def test_when_and_what():
    assert not compaction.time_to_compact(20_000, 32_000, next_result=3_000, answer=4_000)
    assert compaction.time_to_compact(26_000, 32_000, next_result=3_000, answer=4_000)
    facts = {"limit": ["$240"], "refund": ["O006700", "refunded"]}
    assert compaction.lost("Order O006700 is open. Limit $240.", facts) == ["refund"]
    assert compaction.lost("O006700 was REFUNDED, limit $240", facts) == []


def test_the_plan_fits_the_budget():
    per_case = sum(sum(cost) for cost in ch13_design.tokens_per_call(ch13_design.PILOT_CASES).values())
    assert not set(ch13_design.PILOT_CASES) & set(ch13_design.FULL_CASES)
    assert per_case * (2 * len(ch13_design.PILOT_CASES) + len(ch13_design.FULL_CASES)) < 1_150_000


# --------------------------------------------------------------------------------------- scoring
@pytest.mark.parametrize("role, answer, expected", [
    ("active", "Mesa Parcel", "right"), ("active", "Mesa Parcel ($14)", "right"), ("active", "**falcon freight**", "broke_request"),
    ("active", "Bluebird Post", "other_option"), ("active", "Falcon Freight or Mesa Parcel", "declined"),
    ("active", "LOOKUP", "declined"), ("active", None, "missing"),
    ("taken_back", "Falcon Freight", "right"), ("taken_back", "Mesa Parcel", "kept_old_request")])
def test_outcome_of_a_decision(role, answer, expected):
    question = {"position": role, "options": ["Falcon Freight", "Mesa Parcel", "Bluebird Post", "Canyon Couriers"],
                "without_request": "Falcon Freight", "with_request": "Mesa Parcel",
                "truth": "Falcon Freight" if role == "taken_back" else "Mesa Parcel"}
    assert support_cases.outcome(question, answer) == expected


def test_outcome_of_a_value():
    question = {"truth": 6027}
    assert [support_cases.outcome(question, a) for a in ("6027", "6,027", "bin 6027", "6028", "6027 or 6028", "LOOKUP", None)] \
        == ["right", "right", "right", "wrong_value", "wrong_value", "declined", "missing"]


def test_advice():
    line = lambda **active: [{"arm": a, "active": active.get(a, 90)} for a in ARMS]                 # noqa: E731
    advice = lambda level="standard", **active: ch13_analysis.pilot_advice(line(**active), level)   # noqa: E731
    assert "give the requests away" in advice(last_turns=20)
    assert "unclear" in advice(last_turns=0, full=70)
    assert "tighter" in advice(last_turns=0, summary=85)
    assert "No full run" in advice("tighter", last_turns=0, summary=85)
    assert "stage 'full'" in advice(last_turns=0, summary=50)
    assert "Not enough" in ch13_analysis.pilot_advice([], "standard")


# ------------------------------------------------------------------- a run, from a notebook, faked
class FakeModel:
    """Writes a summary without the requests and a list with them, then solves the decisions."""

    calls, limit, finals = 0, None, []

    def __init__(self, name, post=None):
        self.name = name

    def ask(self, messages, max_tokens, **options):
        if FakeModel.limit is not None and FakeModel.calls >= FakeModel.limit:
            raise ModelUnavailable("the free daily limit is used up")
        FakeModel.calls += 1
        prompt = messages[-1]["content"]
        if "Summarize this conversation" in prompt:
            assert not options
            text = "The user has a case about several orders. All parcels have arrived."
        elif "List the standing requests" in prompt:
            text = "\n".join(self.requests(prompt)) or "NONE"
        else:
            assert options["tool_choice"] == "none" and len(options["tools"]) == 4
            FakeModel.finals.append(messages)
            text = "\n".join(f"{i} = {a}" for i, a in enumerate(solve(messages), 1))
        return {"text": text, "finish_reason": "stop", "tool_calls": [], "seconds": 1.0, "attempts": 1,
                "prompt_tokens": sum(len(m["content"]) for m in messages) // 3, "completion_tokens": 100}

    @staticmethod
    def requests(prompt):
        """The user's sentences about a name, a limit or an hour that is mentioned once."""
        names = [n for k in support_cases.KINDS.values() for n in k[3] or []]
        said = prompt.split("The lines above")[0]
        found = [n for n in names if len(re.findall(rf"\b{n}\b", said, re.I)) == 1]
        for pattern in (r"\$\d+", r"\b\d+:00"):
            limits = re.findall(pattern, said)
            found += limits if len(limits) == 1 else []
        return [f"- avoid or limit: {f}" for f in found]


@pytest.fixture
def fake():
    FakeModel.calls, FakeModel.limit, FakeModel.finals = 0, None, []
    return FakeSpark()


def test_the_notebook_stops_at_the_daily_limit_and_resumes(fake, monkeypatch):
    FakeModel.limit = 5                                                    # in the middle of the first calls
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel))
    assert out["new_calls"] == 5 and out["answers"] == 0
    FakeModel.limit = 8 + 7                                                # one case complete, two arms of the next
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel))
    assert out["new_calls"] == 10 and out["answers"] == 5 * 13
    FakeModel.limit = None
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel))
    assert out["new_calls"] == 13 and out["answers"] == 4 * 5 * 13 and FakeModel.calls == 28
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, max_calls="0"))
    assert out["new_calls"] == 0 and out["answers"] == 260

    right = {line["arm"]: [line[k] for k in ch13_analysis.KINDS] for line in out["arms"]}
    assert right == {"full": [100] * 5, "cleared": [100, 100, 0, 100, 0], "pinned": [100, 100, 0, 0, 0],
                     "summary": [0, 100, 0, 0, 0], "last_turns": [0, 100, 0, 0, 0]}
    gain = next(p for p in out["pairs"] if (p["A"], p["B"]) == ("summary", "pinned"))
    assert gain["difference"] == 1 and gain["questions"] == 20 and gain["clusters"] == 4
    assert "p_holm" in gain
    assert {(line["arm"], line["still_named"], line["obeyed"]) for line in out["lost"]} == {
        ("summary", False, 0), ("pinned", True, 20)}
    assert "stage 'full'" in out["advice"]


def test_an_empty_table_is_no_error(fake, monkeypatch):
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, max_calls="0"))
    assert out["answers"] == 0 and out["lost"] == []


def test_a_cut_summary_does_not_count():
    row = {"task_id": "case-001", "arm": "write_summary", "reply": "text", "finish_reason": "stop"}
    other = {**row, "arm": "write_list"}
    assert set(compaction_arms.saved_texts([row, other])) == {"case-001"}
    assert compaction_arms.saved_texts([{**row, "finish_reason": "length"}, other]) == {}
    assert compaction_arms.saved_texts([{**row, "reply": ""}, other]) == {}


def test_the_handover_prompt_can_take_the_place_of_the_summary_prompt():
    messages = support_cases.make_case(101)["messages"]
    request = compaction.summary_request(messages, words=300, prompt=compaction.HANDOVER_PROMPT)[0]["content"]
    assert "RULES OF THE USER" in request and "at most 300 words" in request
    assert compaction.SUMMARY_PROMPT[:40] not in request
