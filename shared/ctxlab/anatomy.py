"""Take one request apart: which elements it holds, and how many tokens each of them costs.

The API returns one number for the whole prompt. Two ways to get to the parts:

- `measure()`   asks the model twice, with a part and without it, and takes the difference
- `estimate()`  counts characters and divides by four. It needs no model, and it is only an estimate
"""

import json
from math import ceil

from .models import text_of

ELEMENTS = ("instructions", "tool definitions", "examples", "retrieved text", "data description",
            "history", "memory", "tool results", "question")
WRAPPING = "wrapping"                        # what the model's own message format and the server add

# A line like this inside the system message starts a new element. Any other `## ` line goes back to
# the instructions.
HEADINGS = {"## Examples": "examples", "## Documents": "retrieved text",
            "## Tables": "data description", "## Memory": "memory"}
SEARCH_TOOLS = ("search_documents",)         # the results of these count as retrieved text
CHARACTERS_PER_TOKEN = 4


def split_system(text, headings=HEADINGS):
    """[(element, text)] of one system message, cut at the headings."""
    parts, element, lines = [], "instructions", []
    for line in text.splitlines():
        if line.startswith("## "):
            parts.append((element, "\n".join(lines)))
            element, lines = headings.get(line.strip(), "instructions"), []
        lines.append(line)
    parts.append((element, "\n".join(lines)))
    return [(e, t) for e, t in parts if t.strip()]


def split(messages, tools=None, headings=HEADINGS, search_tools=SEARCH_TOOLS):
    """{element: text} of one request. The last user message is the question. Every other user or
    assistant message is history, with the tool calls the model wrote."""
    last_user = max((i for i, m in enumerate(messages) if m["role"] == "user"), default=-1)
    tool_of, parts = {}, []
    if tools:
        parts.append(("tool definitions", json.dumps(tools)))
    for i, message in enumerate(messages):
        text = text_of(message.get("content"))
        if message["role"] in ("system", "developer"):
            parts += split_system(text, headings)
        elif message["role"] == "tool":
            searched = tool_of.get(message.get("tool_call_id")) in search_tools
            parts.append(("retrieved text" if searched else "tool results", text))
        else:
            calls = message.get("tool_calls") or []
            tool_of.update({c["id"]: c["function"]["name"] for c in calls})
            said = [text] + [" ".join((c["function"]["name"], c["function"]["arguments"]))
                             for c in calls]
            element = "question" if i == last_user else "history"
            parts.append((element, "\n".join(filter(None, said))))
    return {e: "\n\n".join(t for name, t in parts if name == e and t)
            for e in ELEMENTS if any(name == e and t for name, t in parts)}


def estimate(messages, tools=None, **options):
    """{element: tokens}, from the number of characters. No model is called."""
    return {e: ceil(len(t) / CHARACTERS_PER_TOKEN) for e, t in split(messages, tools, **options).items()}


def measure(model, messages, tools=None, **options):
    """{element: tokens} as `model` counts them. The rest of the total is `wrapping`.

    One short call per element and two more: about twice the tokens of the request.
    """
    def size(request, **extra):
        return model.ask(request, max_tokens=16, **extra)["prompt_tokens"]

    def alone(text, **extra):
        return size([{"role": "user", "content": "Hi\n" + text}], **extra)

    nothing, counts = alone(""), {}
    for element, text in split(messages, tools, **options).items():
        is_tools = element == "tool definitions"
        counts[element] = (alone("", tools=tools) if is_tools else alone(text)) - nothing
    total = size(messages, **({"tools": tools} if tools else {}))
    return {**counts, WRAPPING: total - sum(counts.values())}


def requests_of_run(messages):
    """The requests an agent sent for the last question: every step sends all the messages before it."""
    asked = max(i for i, m in enumerate(messages) if m["role"] == "user")
    ends = [i for i, m in enumerate(messages) if m["role"] == "assistant" and i > asked]
    if messages[-1]["role"] != "assistant":
        ends.append(len(messages))                          # the request that waits for an answer
    return [messages[:end] for end in ends]


def table(counts):
    """The counts as text, the largest element first, with its share of the total."""
    total = sum(counts.values())
    rows = sorted(counts.items(), key=lambda row: -row[1])
    return "\n".join([f"{e:<18}{n:>6}{100 * n / total:>6.0f}%" for e, n in rows]
                     + [f"{'total':<18}{total:>6}"])
