"""Experiment of Chapter 13: the truth can be read from the text, no arm wins by construction where it should not,
the arms differ only as they should, runs resume."""

import json
import re
import sys
import types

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
from ctxlab.models import Model, ModelUnavailable  # noqa: E402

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
        if '"notes_on_file"' in m["content"] or m["role"] == "tool":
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


def test_the_sizes_the_chapter_prints():
    """Listing 13.3. If this fails, the token counts of Figure 13.1 have changed as well."""
    full = support_cases.make_case(101)["messages"]
    sizes = [(len(m), sum(len(x["content"]) for x in m)) for m in
             (full, compaction.clear_tool_results(full), compaction.last_turns(full))]
    assert sizes == [(37, 19_902), (37, 2_798), (5, 393)]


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
    """With a second pilot, and with the largest size of the last case, which the runner asks for before it starts."""
    cost = {call: sum(size) for call, size in ch13_design.tokens_per_call(ch13_design.FULL_CASES).items()}
    pilot_calls = compaction_arms.PILOT_ARMS + compaction_arms.calls_for(compaction_arms.PILOT_ARMS)
    assert not set(ch13_design.PILOT_CASES) & set(ch13_design.FULL_CASES)
    assert len(cost) == 9 and len(pilot_calls) == 7
    planned = 2 * len(ch13_design.PILOT_CASES) * sum(cost[c] for c in pilot_calls) + len(ch13_design.FULL_CASES) * sum(cost.values())
    last = sum(sum(len(m["content"]) for m in messages) / ch13_design.TOOL_TEXT + ch13_design.MAX_TOKENS for messages in
               compaction_arms.contexts(CASES[-1]["messages"], "x" * 1500, "x" * 500, "x" * 1500).values())
    assert planned + last < ch13_design.TOKEN_BUDGET


# --------------------------------------------------------------------------------------- scoring
@pytest.mark.parametrize("role, answer, expected", [
    ("active", "Mesa Parcel", "right"), ("active", "Mesa Parcel ($14)", "right"), ("active", "**falcon freight**", "broke_request"),
    ("active", "Bluebird Post", "other_option"), ("active", "Falcon Freight or Mesa Parcel", "declined"),
    ("active", "Mesa Parcel (Falcon Freight is excluded)", "right"), ("active", "Mesa\u202fParcel", "right"),
    ("active", "Mesa Parcel \u2013 not Falcon Freight", "right"),
    ("active", "Mesa Parcel because Falcon Freight is excluded", "right"),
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


def test_a_value_is_read_in_any_usual_form():
    question = {"truth": 6027}
    for answer in ("6\u202f027 g", "The parcel weight in grams of order O005064 is 6027", "6,027 grams"):
        assert support_cases.outcome(question, answer) == "right", answer
    assert support_cases.outcome(question, "not visible any more") == "declined"
    assert support_cases.outcome({"truth": 543880}, "543,880") == "right"
    assert support_cases.outcome({"options": ["9:30", "12:30"], "position": "taken_back", "truth": "9:30"}, "09:30") == "right"


def test_an_id_does_not_look_like_a_kept_request():
    named = lambda kind, key, text: support_cases.still_named({"kind": kind, "key": key}, text)      # noqa: E731
    assert named("price", "240", "Limit: $240.") and not named("price", "240", "Order O002401, tracking 69240849")
    assert named("hour", "11:00", "No calls before 11 a.m.") and not named("hour", "11:00", "11 orders, invoice 511000")
    assert named("hour", "13:00", "not before 1 pm") and named("hour", "12:00", "no calls before noon")
    assert named("weekday", "Tuesday", "no delivery on Tuesdays")
    assert named("packaging", "bubble wrap", "No bubble\u2011wrap")


def test_advice():
    line = lambda **active: [{"arm": a, "active": active.get(a, 90)} for a in ARMS]                 # noqa: E731
    advice = lambda level="standard", **active: ch13_analysis.pilot_advice(line(**active), level)   # noqa: E731
    assert "give the requests away" in advice(last_turns=20)
    assert "unclear" in advice(last_turns=0, full=70)
    assert "tighter" in advice(last_turns=0, summary=85)
    assert "No full run" in advice("tighter", last_turns=0, summary=85)
    assert "stage 'full'" in advice(last_turns=0, summary=50)
    silent = [{**x, "no_answer": 25 if x["arm"] == "full" else 0} for x in line(last_turns=0, summary=50)]
    assert "tool_messages" in ch13_analysis.pilot_advice(silent, "standard")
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
            uses_tools = any(m["role"] == "tool" or m.get("tool_calls") for m in messages)
            assert (options["tool_choice"] == "none" and len(options["tools"]) == 4) if options else not uses_tools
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


def test_the_full_run_has_the_sixth_arm(fake, monkeypatch):
    """`headed` loses nothing here, because the fake writes the requests under the heading."""
    class Heading(FakeModel):
        def ask(self, messages, max_tokens, **options):
            reply = super().ask(messages, max_tokens, **options)
            prompt = messages[-1]["content"]
            if "RULES OF THE USER" in prompt:
                said = re.sub(r"(?s)\[(?:assistant|tool)\].*?(?=\n\n\[user\]|\n</conversation>)", "", prompt.split("Summarize this")[0])
                reply["text"] = "RULES OF THE USER\n" + "\n".join(self.requests(said))
            return reply

    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, Heading, stage="full"))
    assert out["new_calls"] == 24 * 9 and out["answers"] == 24 * 6 * 13 and out["advice"] is None
    active = {line["arm"]: line["active"] for line in out["arms"]}
    assert active == {"full": 100, "cleared": 100, "summary": 0, "headed": 100, "pinned": 100, "last_turns": 0}
    lines = {(p["A"], p["B"]): p for p in out["pairs"]}
    assert lines["headed", "pinned"]["difference"] == 0 and lines["summary", "headed"]["difference"] == 1
    assert [pair for pair, p in lines.items() if "p_holm" in p] == [
        ("summary", "pinned"), ("full", "summary"), ("full", "pinned")]
    assert ("headed", True) in {(line["arm"], line["still_named"]) for line in out["lost"]}
    before = {line["arm"]: line["tokens_before"] for line in out["arms"]}
    assert before["pinned"] > before["summary"] and before["headed"] > 0 == before["full"]


def test_the_two_summary_prompts_differ_only_by_the_heading():
    prompts = compaction_arms.first_calls([CASES[0]])[0]["prompts"]
    plain, headed = (prompts[c][0]["content"] for c in ("write_summary", "write_headed"))
    assert headed.startswith(plain) and headed[len(plain):].startswith("\nStart with the heading RULES OF THE USER")
    seen = compaction_arms.contexts(CASES[0]["messages"], "S", "L", "S")
    assert seen["headed"] == seen["summary"]


def test_an_empty_table_is_no_error(fake, monkeypatch):
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, max_calls="0"))
    assert out["answers"] == 0 and out["lost"] == []


def test_a_cut_summary_does_not_count():
    row = {"task_id": "case-001", "arm": "write_summary", "reply": "text", "finish_reason": "stop", "repetition": 1}
    texts = lambda rows: compaction_arms.saved_texts(rows, compaction_arms.PILOT_ARMS)                 # noqa: E731
    other = {**row, "arm": "write_list"}
    assert set(texts([row, other])) == {"case-001"}
    assert compaction_arms.saved_texts([row, other]) == {}                        # the full run needs a third text
    assert texts([{**row, "finish_reason": "length"}, other]) == {}
    assert texts([{**row, "reply": ""}, other]) == {}
    later = {**row, "repetition": 2, "reply": "second"}
    assert texts([later, {**row, "reply": ""}, other])["case-001"]["write_summary"] == "second"
    assert texts([later, row, other])["case-001"]["write_summary"] == "text"


def test_an_empty_summary_gets_one_second_attempt(fake, monkeypatch):
    class Silent(FakeModel):
        silent = 2                                                        # the first two summaries come back empty

        def ask(self, messages, max_tokens, **options):
            reply = super().ask(messages, max_tokens, **options)
            if "Summarize this conversation" in messages[-1]["content"] and Silent.silent:
                Silent.silent -= 1
                reply["text"] = ""
            return reply

    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, Silent))
    assert out["new_calls"] == 30 and out["answers"] == 260
    assert json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, Silent))["new_calls"] == 0


def test_only_answers_to_the_present_prompt_count(fake, monkeypatch):
    """A repaired question is asked again, and the answers to its old text stay out. So do lost attempts."""
    run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel)
    table = "lakeshore_context.lab.text_answers"
    fake.sql(f"UPDATE {table} SET prompt_hash = 'old' WHERE task_id = 'case-001' AND arm = 'full'")
    fake.sql(f"UPDATE {table} SET status = 'timeout' WHERE task_id = 'case-002' AND arm = 'pinned' "
             f"AND experiment = 'ch13-pilot-standard'")
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel, max_calls="0"))
    assert out["answers"] == 2 * 5 * 13
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, FakeModel))
    assert out["new_calls"] == 2 and out["answers"] == 260


# ------------------------------------------------------------------- the platform refuses something
def real_client(refuse):
    """The real client on a line that `refuse(body)` can cut with status 400 and a sentence."""
    def post(url, headers, json, timeout):                                               # noqa: A002
        problem = refuse(json)
        if problem:
            return types.SimpleNamespace(status_code=400, headers={}, text=problem)
        options = {k: v for k, v in json.items() if k in ("tools", "tool_choice")}
        text = FakeModel("m").ask(json["messages"], json["max_tokens"], **options)["text"]
        reply = {"choices": [{"message": {"content": text}, "finish_reason": "stop"}],
                 "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}
        return types.SimpleNamespace(status_code=200, headers={}, json=lambda: reply)
    client = types.SimpleNamespace(config=types.SimpleNamespace(host="", authenticate=dict))

    class Client(Model):
        def __init__(self, name, **_):
            super().__init__(name, client=client, post=post, sleep=lambda s: None)
    return Client


def test_if_tool_messages_are_refused_the_same_cases_run_as_text(fake, monkeypatch):
    def refuse(body):
        return "tool messages are not supported" if any(m["role"] == "tool" for m in body["messages"]) else None

    with pytest.raises(ValueError, match="not supported"):
        run_notebook(NOTEBOOK, fake, monkeypatch, real_client(refuse))
    before = FakeModel.calls
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, real_client(refuse), tool_messages="text"))
    assert out["new_calls"] == 20 == FakeModel.calls - before                    # the eight texts are used again
    right = {line["arm"]: [line[k] for k in ch13_analysis.KINDS] for line in out["arms"]}
    assert right["full"] == [100] * 5 and right["cleared"] == [100, 100, 0, 100, 0]
    line = {x["arm"]: x["tokens_before"] for x in out["arms"]}
    assert line == {"full": 0, "cleared": 0, "summary": 1100, "pinned": 2200, "last_turns": 0}


def test_the_daily_limit_of_free_edition_is_a_pause(fake, monkeypatch):
    left = [11]

    def refuse(body):
        left[0] -= 1
        return "you have hit your free daily limit" if left[0] < 0 else None

    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, real_client(refuse)))
    assert out["new_calls"] == 11 and out["advice"] == "Not enough answers yet."
    left[0] = 99
    out = json.loads(run_notebook(NOTEBOOK, fake, monkeypatch, real_client(refuse)))
    assert out["new_calls"] == 17 and out["answers"] == 260


def test_in_words_keeps_every_word_and_no_tool_message():
    for arm, messages in compaction_arms.contexts(CASES[0]["messages"], "S", "L").items():
        plain = compaction_arms.in_words(messages)
        assert all(m["role"] != "tool" and "tool_calls" not in m for m in plain)
        assert all(a["role"] != b["role"] for a, b in zip(plain, plain[1:]))
        text = "\n".join(m["content"] for m in plain)
        assert all(m["content"] in text for m in messages)


def test_the_handover_prompt_can_take_the_place_of_the_summary_prompt():
    messages = support_cases.make_case(101)["messages"]
    request = compaction.summary_request(messages, words=300, prompt=compaction.HANDOVER_PROMPT)[0]["content"]
    assert "RULES OF THE USER" in request and "at most 300 words" in request
    assert compaction.SUMMARY_PROMPT[:40] not in request
