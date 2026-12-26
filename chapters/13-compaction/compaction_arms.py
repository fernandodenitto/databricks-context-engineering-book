"""The five contexts of Experiment 6, built from the same case.

Two of them need a call of the model first: `first_calls()` prepares it, `final_prompts()` uses the
saved replies. `summary` and `pinned` share one summary, word for word. The list is the only difference.
"""

from ctxlab import compaction

ARMS = ["full", "cleared", "summary", "pinned", "last_turns"]
FIRST_CALLS = ["write_summary", "write_list"]


def first_calls(cases):
    """The cases as tasks for `text_experiment.run`: one call for the summary, one for the list."""
    return [{"task_id": c["task_id"],
             "questions": [{"question_id": c["task_id"] + "-text", "kind": "compaction", "position": "-", "truth": "-"}],
             "prompts": {"write_summary": compaction.summary_request(c["messages"], words=c["words"]),
                         "write_list": compaction.list_request(c["messages"])}} for c in cases]


def saved_texts(rows):
    """{case: {"write_summary": text, "write_list": text}}. A reply that was cut or empty does not count."""
    texts = {}
    for r in rows:
        if r["finish_reason"] != "length" and (r["reply"] or "").strip():
            texts.setdefault(r["task_id"], {})[r["arm"]] = r["reply"].strip()
    return {task: found for task, found in texts.items() if set(found) == set(FIRST_CALLS)}


def contexts(messages, summary, pinned):
    """{arm: the conversation as this arm sees it}."""
    return {"full": messages,
            "cleared": compaction.clear_tool_results(messages),
            "summary": compaction.compacted(messages, summary),
            "pinned": compaction.compacted(messages, summary, pinned),
            "last_turns": compaction.last_turns(messages)}


def final_prompts(cases, texts):
    """The cases as tasks for `text_experiment.run`. A case without its two texts waits."""
    tasks = []
    for case in cases:
        if case["task_id"] in texts:
            found = texts[case["task_id"]]
            seen = contexts(case["messages"], found["write_summary"], found["write_list"])
            tasks.append({"task_id": case["task_id"], "questions": case["questions"],
                          "prompts": {arm: seen[arm] + [case["closing"]] for arm in ARMS}})
    return tasks
