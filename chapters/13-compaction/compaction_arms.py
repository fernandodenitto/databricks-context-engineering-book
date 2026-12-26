"""The contexts of the experiment of Chapter 13, built from the same case.

Three of them need calls of the model first: `first_calls()` prepares them, `final_prompts()` uses the
saved replies. `summary` and `pinned` share one summary, word for word. The list is the only difference.
`headed` has a summary of its own, from the same prompt with a heading for the user's requests.
"""

import json

from ctxlab import compaction
from ctxlab.text_experiment import hash_of

ARMS = ["full", "cleared", "summary", "headed", "pinned", "last_turns"]
PILOT_ARMS = [arm for arm in ARMS if arm != "headed"]               # the rule of the pilot does not need it
NEEDS = {"summary": ["write_summary"], "headed": ["write_headed"], "pinned": ["write_summary", "write_list"]}


def calls_for(arms):
    """The first calls that these arms need, each once."""
    return list(dict.fromkeys(call for arm in arms for call in NEEDS.get(arm, [])))


def first_calls(cases):
    """The cases as tasks for `text_experiment.run`: a call for each of the two summaries, one for the list."""
    return [{"task_id": c["task_id"],
             "questions": [{"question_id": c["task_id"] + "-text", "kind": "compaction", "position": "-", "truth": "-"}],
             "prompts": {"write_summary": compaction.summary_request(c["messages"], words=c["words"]),
                         "write_headed": compaction.summary_request(c["messages"], words=c["words"],
                                                                    prompt=compaction.HEADED_PROMPT),
                         "write_list": compaction.list_request(c["messages"])}} for c in cases]


def current(rows, tasks, max_tokens, options=None):
    """The saved rows that answer exactly these prompts with these settings, without lost attempts.
    After a repair of a question, the answers to its old text no longer count."""
    asked = {(t["task_id"], arm): hash_of(messages) for t in tasks for arm, messages in t["prompts"].items()}
    settings = json.dumps(options or {}, sort_keys=True)
    return [r for r in rows if r["status"] != "timeout" and r["max_tokens"] == max_tokens
            and r["options"] == settings and asked.get((r["task_id"], r["arm"])) == r["prompt_hash"]]


def usable(row):
    """A reply that was cut or empty is no summary and no list."""
    return row["finish_reason"] != "length" and bool((row["reply"] or "").strip())


def to_repeat(tasks, rows, arm):
    """The tasks whose reply for `arm` came back cut or empty. They get one second attempt."""
    came = {r["task_id"] for r in rows if r["arm"] == arm}
    good = {r["task_id"] for r in rows if r["arm"] == arm and usable(r)}
    return [t for t in tasks if t["task_id"] in came - good]


def saved_texts(rows, arms=ARMS):
    """{case: {first call: text}}: the first usable reply of each. Only cases with every text `arms` need."""
    texts = {}
    for r in sorted(filter(usable, rows), key=lambda r: r["repetition"]):
        texts.setdefault(r["task_id"], {}).setdefault(r["arm"], r["reply"].strip())
    return {task: found for task, found in texts.items() if set(calls_for(arms)) <= set(found)}


def contexts(messages, summary, pinned, headed=""):
    """{arm: the conversation as this arm sees it}."""
    return {"full": messages,
            "cleared": compaction.clear_tool_results(messages),
            "summary": compaction.compacted(messages, summary),
            "headed": compaction.compacted(messages, headed),
            "pinned": compaction.compacted(messages, summary, pinned),
            "last_turns": compaction.last_turns(messages)}


def in_words(messages):
    """The same conversation without tool messages: call and result stand as text before the answer.
    Only for the case that the platform refuses old tool messages."""
    plain, notes = [], []
    for m in messages:
        if m.get("tool_calls"):
            notes += [f"[Called {c['function']['name']}({c['function']['arguments']})]" for c in m["tool_calls"]]
        elif m["role"] == "tool":
            notes.append(f"[Result] {m['content']}")
        else:
            plain.append({**m, "content": "\n".join([*notes, m["content"]])})
            notes = []
    return plain


def final_prompts(cases, texts, as_text=False, arms=ARMS):
    """The cases as tasks for `text_experiment.run`. A case without its two texts waits."""
    tasks = []
    for case in cases:
        if case["task_id"] in texts:
            found = texts[case["task_id"]]
            seen = contexts(case["messages"], found["write_summary"], found["write_list"],
                            found.get("write_headed", ""))
            if as_text:
                seen = {arm: in_words(messages) for arm, messages in seen.items()}
            tasks.append({"task_id": case["task_id"], "questions": case["questions"],
                          "prompts": {arm: seen[arm] + [case["closing"]] for arm in arms}})
    return tasks
