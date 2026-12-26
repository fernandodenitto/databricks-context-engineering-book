"""Four ways to make a conversation shorter. Each takes a list of messages and returns a new one.

- `last_turns`           keep the instructions and the last turns, drop the rest
- `clear_tool_results`   keep every message, put a short note in place of old tool results
- `compacted`            put a summary, written by a model, in place of the old turns
- `compacted(pinned=)`   the same, with the user's standing requests beside the summary

A turn starts with a message of the user and ends before the next one. Cutting between turns keeps
every tool request together with its result.
"""

CLEARED = ("[Result of {tool}({arguments}) removed to save space. "
           "Call the tool again if you need it.]")

SUMMARY_PROMPT = """Summarize this conversation, so that another assistant
can take over the case.
Cover the goal, what was done, what was found, and what is still open.
Keep the ids and figures that matter. Write at most {words} words."""

# The same prompt, and one heading more.
HEADED_PROMPT = SUMMARY_PROMPT + """
Start with the heading RULES OF THE USER: every limit, exclusion and preference
that still holds. Leave out what the user took back."""

# For your own agent. The experiment of Chapter 13 does not use it.
HANDOVER_PROMPT = """Write a handover note for the assistant that continues this
conversation. It will see your note and nothing of what stands above.
Use these headings:
GOAL: what the user wants in the end.
RULES OF THE USER: every limit, exclusion and preference that still holds, in the
user's words. Leave out what the user took back.
DONE: each action that changed something, with its id and its result.
DECIDED: each decision with its reason, and what was ruled out.
VALUES: ids, amounts and dates that later steps need, copied exactly.
OPEN: what is left to do, and the next step.
Write "none" under a heading without content. Write at most {words} words."""

LIST_PROMPT = """The lines above are everything the user wrote in one conversation,
in order.
List the standing requests: what to avoid, limits, and preferences that hold for
the rest of the case.
- Write one short line for each, with its names and numbers.
- Leave out one-time tasks and questions.
- Leave out a request that the user took back later.
If there is none, write NONE."""


def split_turns(messages):
    """(the messages before the first user message, [turn, turn, ...])."""
    starts = [i for i, m in enumerate(messages) if m["role"] == "user"]
    starts.append(len(messages))
    return messages[:starts[0]], [messages[a:b] for a, b in zip(starts, starts[1:])]


def join(turns):
    return [message for turn in turns for message in turn]


# --------------------------------------------------------------------------- without a model
def last_turns(messages, keep=2):
    """A sliding window: the instructions and the last `keep` turns."""
    head, turns = split_turns(messages)
    return head + join(turns[-keep:])


def clear_tool_results(messages, keep=2, never=()):
    """Replace the tool results before the last `keep` turns.

    `never` names tools to leave alone."""
    head, turns = split_turns(messages)
    old, recent = join(turns[:-keep]), join(turns[-keep:])
    calls = {c["id"]: c["function"] for m in old for c in m.get("tool_calls") or []}
    shorter = []
    for message in old:
        call = calls.get(message.get("tool_call_id"))
        if call and call["name"] not in never:
            note = CLEARED.format(tool=call["name"], arguments=call["arguments"])
            message = {**message, "content": note}
        shorter.append(message)
    return head + shorter + recent


# ------------------------------------------------------------------------------ with a model
def transcript(messages):
    """The messages as text, one block each, for a model that only has to read them."""
    blocks = []
    for m in messages:
        asked = [f"{c['function']['name']}({c['function']['arguments']})" for c in m.get("tool_calls") or []]
        blocks.append(f"[{m['role']}] " + "\n".join(filter(None, [m["content"], *asked])))
    return "\n\n".join(blocks)


def summary_request(messages, keep=2, words=200, prompt=SUMMARY_PROMPT):
    """The call that asks for a summary of all but the last `keep` turns."""
    old = join(split_turns(messages)[1][:-keep])
    text = f"<conversation>\n{transcript(old)}\n</conversation>\n\n"
    return [{"role": "user", "content": text + prompt.format(words=words)}]


def list_request(messages, keep=2):
    """The call that asks for the user's standing requests.

    It sees no tool result and no answer."""
    old = join(split_turns(messages)[1][:-keep])
    old = [m for m in old if m["role"] == "user"]
    return [{"role": "user", "content": transcript(old) + "\n\n" + LIST_PROMPT}]


def compacted(messages, summary, pinned=None, keep=2):
    """The instructions, the summary in place of the old turns, the last turns."""
    head, turns = split_turns(messages)
    note = f"Summary of our conversation so far:\n{summary.strip()}"
    if pinned and pinned.strip().upper() != "NONE":
        note += f"\n\nMy requests that still hold:\n{pinned.strip()}"
    return [*head, {"role": "user", "content": note},
            {"role": "assistant", "content": "Understood. I continue from here."},
            *join(turns[-keep:])]


# ------------------------------------------------------------------------- when, and what is lost
def time_to_compact(prompt_tokens, limit, next_result, answer):
    """True if the next step might not fit: what was sent last, one more tool
    result, and the answer."""
    return prompt_tokens + next_result + answer > limit


def lost(text, must_keep):
    """What `text` no longer holds.

    `must_keep` maps a name to the words that prove it is there."""
    return [name for name, words in must_keep.items()
            if not all(word.lower() in text.lower() for word in words)]
