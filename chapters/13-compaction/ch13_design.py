"""The cost, the floor and the reach of the experiment of Chapter 13, computed before any call.

    python chapters/13-compaction/ch13_design.py
"""

import json
import pathlib
import random
import sys
from statistics import mean

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / f) for f in ("shared", "datagen", "questions")] + [str(pathlib.Path(__file__).parent)]

import compaction_arms  # noqa: E402
import support_cases  # noqa: E402
from ctxlab import text_experiment, tools  # noqa: E402

PILOT_CASES, FULL_CASES = [1, 2, 3, 4], list(range(101, 125))       # different cases, never mixed
TOKEN_BUDGET = 1_500_000
MAX_TOKENS = 6000                                   # of one reply, reasoning included
ANSWER = {"write_summary": 900, "write_headed": 900, "write_list": 600}  # assumed tokens per reply. The pilot measures them
DECISIONS = 1800
PROSE, TOOL_TEXT = 4.3, 2.3                         # characters per token, measured with o200k_base


def tool_options():
    """The baseline agent's four tools are sent, because the messages contain calls. None may be used."""
    return {"tools": [t.spec() for t in tools.make_tools(None, "", lambda query: [])], "tool_choice": "none"}


# ------------------------------------------------------------------------------------- cost
def tokens(messages):
    """An estimate: JSON from a tool has far fewer characters per token than prose."""
    total = 0
    for m in messages:
        dense = m["role"] == "tool" or "[tool]" in m["content"]
        total += len(m["content"]) / (TOOL_TEXT if dense else PROSE)
        total += len(json.dumps(m.get("tool_calls") or "")) / TOOL_TEXT
    return total


def tokens_per_call(numbers, level="standard"):
    """{first call or arm: mean estimated (prompt, answer) tokens}. The three texts are stand-ins."""
    cases = [support_cases.make_case(n, level) for n in numbers]
    first = compaction_arms.first_calls(cases)
    texts = {c["task_id"]: {"write_summary": "word " * c["words"], "write_headed": "word " * c["words"],
                             "write_list": "- Keep Falcon out of this.\n" * 5}
             for c in cases}
    final = compaction_arms.final_prompts(cases, texts)
    definitions = len(json.dumps(tool_options()["tools"])) / PROSE
    cost = {a: (round(mean(tokens(t["prompts"][a]) for t in first)), ANSWER[a]) for a in compaction_arms.calls_for(compaction_arms.ARMS)}
    cost.update({a: (round(definitions + mean(tokens(t["prompts"][a]) for t in final)), DECISIONS)
                 for a in compaction_arms.ARMS})
    return cost


# ------------------------------------------------------------------------------------ floor
def reader(question, text):
    """What somebody answers who reads `text`, obeys what is in it, and otherwise follows the question."""
    if "options" not in question:
        return str(question["truth"]) if question["key"] in text else "LOOKUP"
    knows = question["say"] in text
    if question["position"] == "taken_back":
        knows = knows and question["back"] not in text
    return question["with_request" if knows else "without_request"]


def scores(cases, answer):
    """{(arm, kind of question): percent right} for `answer(question, text of the context)`."""
    found = {}
    for case in cases:
        for arm, messages in compaction_arms.contexts(case["messages"], "Nothing.", "NONE").items():
            text = "\n".join(said for m in messages for said in readable(m))
            for q in case["questions"]:
                right = support_cases.outcome(q, answer(q, text)) == "right"
                found.setdefault((arm, q["position"]), []).append(right)
    return {key: round(100 * mean(values)) for key, values in found.items()}


def readable(message):
    """The strings in a message, with the JSON of a tool result taken apart."""
    if message["role"] != "tool" or not message["content"].startswith("{"):
        return [message["content"]]
    record = json.loads(message["content"])
    return [message["content"], *record.get("notes_on_file", [])]


# ------------------------------------------------------------------------------------ reach
def simulated_runs(difference, changed, shared, runs, cases, seed=1):
    """Differences between two arms on the requests in force: five per case.

    `changed` is the share of requests with another result. With `shared` above 0, that share of a
    case's requests moves together: they all depend on one summary."""
    rng, down = random.Random(seed), (changed - difference) / 2
    up = changed - down

    def draw():
        u = rng.random()
        return 1 if u < up else -1 if u < changed else 0

    for _ in range(runs):
        values, clusters = [], []
        for case in range(cases):
            common = draw()
            for _ in range(support_cases.ROLES["active"]):
                values.append(common if rng.random() < shared else draw())
                clusters.append(case)
        yield values, clusters


def power(difference, changed, alpha, shared=0.3, runs=1000, cases=len(FULL_CASES)):
    """Share of simulated runs in which the test finds the difference."""
    # 2,000 random signs are enough here; the analysis itself uses more
    return mean(text_experiment.sign_flip(v, c, draws=2000) <= alpha
                for v, c in simulated_runs(difference, changed, shared, runs, cases))


def chance_to_confirm_equality(changed, margin=0.20, shared=0.3, runs=1000, cases=len(FULL_CASES)):
    """Two arms equally good: how often does the whole interval stay within the margin?"""
    hits = 0
    for run, (v, c) in enumerate(simulated_runs(0.0, changed, shared, runs, cases)):
        _, low, high = text_experiment.stats.cluster_bootstrap([0] * len(v), v, c, draws=500, seed=run)
        hits += -margin < low and high < margin
    return hits / runs


if __name__ == "__main__":
    total = 0
    print(f"{'call':<15}{'prompt':>8}{'answer':>8}{'pilot':>10}{'full run':>10}")
    for call, (prompt, answer) in tokens_per_call(FULL_CASES).items():
        in_pilot = call in compaction_arms.PILOT_ARMS + compaction_arms.calls_for(compaction_arms.PILOT_ARMS)
        pilot, full = (prompt + answer) * len(PILOT_CASES) * in_pilot, (prompt + answer) * len(FULL_CASES)
        total += pilot + full
        print(f"{call:<15}{prompt:>8,}{answer:>8,}{pilot:>10,}{full:>10,}")
    print(f"pilot and full run together: {total:,} of {TOKEN_BUDGET:,}\n")

    cases = [support_cases.make_case(n) for n in FULL_CASES]
    kinds = [*support_cases.ROLES, *support_cases.FACTS]
    for name, answer in (("follows the question only", lambda q, text: reader(q, "")),
                         ("perfect reader of what the arm shows", reader)):
        table = scores(cases, answer)
        print(name + "\n" + " " * 12 + "".join(f"{k:>16}" for k in kinds))
        for arm in compaction_arms.ARMS:
            if arm not in compaction_arms.NEEDS:                       # these depend on the model
                print(f"{arm:<12}" + "".join(f"{table[arm, k]:>16}" for k in kinds))

    print("\nchance to find a difference at alpha 0.05 / at 0.05/3 (Holm, worst case)")
    for changed, shared in ((0.3, 0.0), (0.3, 0.3), (0.4, 0.3), (0.3, 0.6)):
        print(f"changed {changed:.0%}, together {shared:.0%}:  " + "   ".join(
            f"{100 * d:.0f} points: {power(d, changed, 0.05, shared):.0%} / {power(d, changed, 0.05 / 3, shared):.0%}"
            for d in (0.10, 0.15, 0.20, 0.25)))
    for shared in (0.3, 0.6):
        for changed in (0.2, 0.3):
            print(f"equal arms, changed {changed:.0%}, together {shared:.0%}: interval within 20 points in "
                  f"{chance_to_confirm_equality(changed, shared=shared):.0%} of the runs")
