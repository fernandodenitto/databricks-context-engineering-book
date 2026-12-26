"""What one agent passes to another, and what comes back.

- `summary_request`, `notes_request`   ask a model to write the handoff
- `task_message`                       the first message of the agent that takes over
- `as_tool`                            a sub-agent as a tool of an orchestrator
- `Shelf`                              full results stay outside, a short report goes back
- `not_told`                           which facts an agent could not know
"""

from .agent import Tool, ToolError
from .compaction import transcript

SUMMARY = """Write the handoff for that agent: a summary of the work above.
At most {words} words."""

NOTES = """Write the handoff for that agent, as notes under these five headings:
DECIDED: each decision, with the rule or reason behind it
FOUND: ids, numbers and dates that were read, each with the record it came from
RULED OUT: what was rejected, and why
NOT CHECKED: what is assumed or was not read
NEXT: what the next agent can start from
At most {words} words."""

RECEIVED = """Another agent left this handoff. It records what that agent read and
decided. Use it. Read a record again only if something is missing or looks wrong.

<handoff>
{note}
</handoff>"""


def _request(messages, next_task, prompt, words):
    """One message: the work so far, what comes next, and what to write."""
    return [{"role": "user", "content":
             f"<work>\n{transcript(messages)}\n</work>\n\n"
             f"Another agent takes over. It cannot see the work above. Its task:\n"
             f"<next_task>\n{next_task}\n</next_task>\n\n" + prompt.format(words=words)}]


def summary_request(messages, next_task, words=100):
    """Ask for a free summary."""
    return _request(messages, next_task, SUMMARY, words)


def notes_request(messages, next_task, words=100):
    """Ask for the same length under fixed headings."""
    return _request(messages, next_task, NOTES, words)


def task_message(before, task, note=None):
    """The first message of a sub-agent: the task before, the note, its task."""
    parts = [f"Another agent worked on an earlier stage. Its task was:\n{before}",
             RECEIVED.format(note=note) if note
             else "Its result is not attached. You can read the same records.",
             f"Your task:\n{task}"]
    return "\n\n".join(parts)


# ---------------------------------------------------------------- a sub-agent as a tool
def as_tool(name, description, agent, runs=None):
    """An agent that another agent can call. It sees `task` and nothing else.

    Every finished run is appended to `runs`, for the trace and the tokens."""
    def call(task):
        result = agent.run(task)
        if runs is not None:
            runs.append((name, result))
        if result.stopped != "answered":
            raise ToolError(f"{name} did not finish ({result.stopped}). "
                            "Give it a smaller task, or continue without it.")
        return result.answer
    parameters = {"type": "object", "required": ["task"], "properties": {"task": {
        "type": "string", "description":
        "Everything the agent needs: the goal, what is already decided and why, "
        "what to leave alone, the form of the answer. It sees only this text."}}}
    return Tool(name, description, parameters, call)


# -------------------------------------------------------------- what comes back
class Shelf:
    """Keeps full results outside the orchestrator's context."""

    def __init__(self):
        self.items = {}

    def put(self, text):
        """Store a full result and return its reference."""
        reference = f"result-{len(self.items) + 1}"
        self.items[reference] = text
        return reference

    def report(self, full, conclusion, facts, open_points="none"):
        """What the orchestrator gets: conclusion, needed facts, a reference."""
        lines = [f"CONCLUSION: {conclusion}",
                 *(f"{key.upper()}: {value}" for key, value in facts.items()),
                 f"OPEN: {open_points}",
                 f"FULL RESULT: {self.put(full)}"]
        return "\n".join(lines)

    def tool(self, limit=2000):
        """Lets the orchestrator open a full result, if the report is not enough."""
        def read(reference):
            if reference not in self.items:
                raise ToolError(f"No result {reference}. Known: {', '.join(self.items)}.")
            text = self.items[reference]
            left = len(text) - limit
            return text[:limit] + (f"\n[{left} more characters]" if left > 0 else "")
        return Tool("open_result", "Read the full result behind a reference. "
                    "Use it only when the report leaves a question open.",
                    {"type": "object", "required": ["reference"],
                     "properties": {"reference": {"type": "string"}}}, read)


# -------------------------------------------------------------- reading a trace
def not_told(messages, facts):
    """The facts missing from what an agent was given before it did anything.

    `facts` maps a name to the words that prove it is there."""
    given = []
    for message in messages:
        if message["role"] == "assistant":
            break
        given.append(message["content"].lower())
    text = "\n".join(given)
    return [name for name, words in facts.items()
            if not all(word.lower() in text for word in words)]
