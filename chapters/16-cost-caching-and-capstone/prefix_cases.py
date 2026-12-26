"""How much of a request could a cache reuse from the one before? Counts characters, calls no model.

    python chapters/16-cost-caching-and-capstone/prefix_cases.py

A cache compares two requests from the first token on and stops at the first difference. Here a request is one text in this
order: tools, instructions, messages. A provider may use another order, minimum sizes and blocks: this is the upper limit.
"""

import json

import ch16_design as design                    # puts the folders on the path
import capstone_arms
from ctxlab import config

QUESTIONS = ["How many orders were on hold in May 2026?", "Which city has the most customers?"]
CLOCK = ["It is 14:32:07.", "It is 14:33:51."]
NOTES = ["Likes short answers.", "Writes from Boise."]


def as_text(tools, instructions, messages):
    return json.dumps([tools, instructions, messages], ensure_ascii=False)


def reusable(first, second):
    """The characters at the beginning that are the same."""
    for n, (a, b) in enumerate(zip(first, second)):
        if a != b:
            return n
    return min(len(first), len(second))


def cases(agent):
    """{what happens between two requests: (the first, the second)}."""
    tools, text = [t.spec() for t in agent.tools.values()], agent.instructions
    ask = [[{"role": "user", "content": q}] for q in QUESTIONS]
    call, result = {"role": "assistant", "content": "run_sql(...)"}, {"role": "tool", "content": "row " * 1000}
    old = {"role": "tool", "content": "[cleared: run_sql can fetch it again]"}
    long = ask[0] + [call, result] * 3
    here = lambda n, m: ask[n][:-1] + [{"role": "user", "content": m + "\n" + QUESTIONS[n]}]             # noqa: E731
    return {
        "next step of the same run": ((tools, text, long), (tools, text, long + [call, result])),
        "another question": ((tools, text, ask[0]), (tools, text, ask[1])),
        "the time beside the question": ((tools, text, here(0, CLOCK[0])), (tools, text, here(1, CLOCK[1]))),
        "the time on top of the instructions": ((tools, CLOCK[0] + text, ask[0]), (tools, CLOCK[1] + text, ask[1])),
        "a note about the user below the instructions": ((tools, text + NOTES[0], ask[0]), (tools, text + NOTES[1], ask[1])),
        "the same tools in another order": ((tools, text, ask[0]), (tools[::-1], text, ask[1])),
        "a fifth tool at the end of the list": ((tools, text, ask[0]), (tools + tools[:1], text, ask[1])),
        "the oldest tool result cleared": ((tools, text, long), (tools, text, long[:2] + [old] + long[3:])),
        "the history replaced by a summary": ((tools, text, long), (tools, text, [{"role": "user", "content": "So far: ..."}])),
    }


if __name__ == "__main__":
    spark = design.PaperSpark()
    arms = capstone_arms.arms(spark, config.Places(spark), design.words_in_common, capstone_arms.load())
    print(f"{'between two requests':46}{'second request':>15}{'reusable':>10}")
    for name, pair in cases(arms["improved"](None)).items():
        first, second = (as_text(*request) for request in pair)
        same = reusable(first, second)
        print(f"{name:46}{len(second) // 4:8,} tokens{same / len(second):10.0%}")
