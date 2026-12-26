"""The baseline agent: a loop around a model, with nothing hidden.

    agent = Agent(Model(config.MODEL), instructions, tools)
    result = agent.run("What is the status of order O001358?")
    print(result.answer)
    print(result.report())

The model never runs anything. It asks for a tool, this file runs it, and the next call
contains the request and its result. That goes on until the model answers with text.
"""

import json
import time
from dataclasses import dataclass, field
from typing import Callable

from .models import ModelUnavailable
from .tracing import span, tokens


# --------------------------------------------------------------------------- tools
@dataclass
class Tool:
    """A function the model may ask for. The model never sees `function`."""
    name: str
    description: str
    parameters: dict                    # JSON schema of the arguments
    function: Callable                  # called with the arguments by name

    def spec(self):
        """The tool as the model sees it."""
        return {"type": "function", "function": {
            "name": self.name, "description": self.description,
            "parameters": self.parameters}}


class ToolError(Exception):
    """A message for the model: what went wrong, and what to do instead."""


def read_arguments(tool, text):
    """The arguments the model wrote, as a dict, or a ToolError if they do not fit."""
    try:
        arguments = json.loads(text or "{}")
    except json.JSONDecodeError as error:
        raise ToolError(f"The arguments are not valid JSON: {error}. "
                        f"You sent: {text[:200]}")
    if not isinstance(arguments, dict):
        raise ToolError(f"Send the arguments as a JSON object, not {text[:200]}")
    known, needed = tool.parameters["properties"], tool.parameters.get("required", [])
    missing = [name for name in needed if name not in arguments]
    unknown = [name for name in arguments if name not in known]
    if missing or unknown:
        raise ToolError(f"{tool.name} takes the arguments {list(known)}. "
                        f"Missing: {missing}. Unknown: {unknown}.")
    return arguments


# -------------------------------------------------------------------------- result
@dataclass
class Step:
    """One call of the model, and the tools it asked for."""
    number: int
    prompt_tokens: int
    completion_tokens: int
    seconds: float
    calls: list = field(default_factory=list)     # one dict per tool: see Agent._run_tool


@dataclass
class Result:
    """What a run leaves behind."""
    answer: str
    messages: list                      # all of them, in the order the model saw
    steps: list
    stopped: str                        # answered, cut_off, empty or step_limit

    @property
    def history(self):
        """The conversation without the instructions: pass it to the next `run`."""
        return self.messages[1:]

    @property
    def prompt_tokens(self):
        return sum(step.prompt_tokens for step in self.steps)

    @property
    def completion_tokens(self):
        return sum(step.completion_tokens for step in self.steps)

    def report(self):
        """The run as text: a line per model call, a line per tool."""
        lines = []
        for s in self.steps:
            lines.append(f"{s.number}. model  {s.prompt_tokens} in, "
                         f"{s.completion_tokens} out, {s.seconds:.1f} s")
            for call in s.calls:
                lines.append(f"   tool   {call['tool']} {call['arguments']}")
                if call["error"]:
                    lines.append(f"          ERROR {call['error']}")
        return "\n".join([*lines, f"{self.stopped}: {self.prompt_tokens} in, "
                                  f"{self.completion_tokens} out"])


# --------------------------------------------------------------------------- agent
class Agent:
    """A model, its instructions and its tools. `options` go to every model call."""

    def __init__(self, model, instructions, tools, max_steps=6, **options):
        self.model, self.instructions, self.max_steps = model, instructions, max_steps
        self.tools = {tool.name: tool for tool in tools}
        self.options = options

    def run(self, question, history=None):
        """Answer one question. ModelUnavailable is left to the caller."""
        messages = [{"role": "system", "content": self.instructions},
                    *(history or []), {"role": "user", "content": question}]
        steps, answer, stopped = [], "", "step_limit"
        with span("agent", "AGENT", question=question) as box:
            for number in range(1, self.max_steps + 1):
                reply = self._ask_model(messages)
                step = Step(number, reply["prompt_tokens"],
                            reply["completion_tokens"], reply["seconds"])
                steps.append(step)
                if not reply["tool_calls"]:         # no request: this is the answer
                    answer = reply["text"].strip()
                    messages.append({"role": "assistant", "content": answer})
                    stopped = why_it_stopped(reply)
                    break
                step.calls = [self._run_tool(call) for call in reply["tool_calls"]]
                messages.append(request_message(reply, step.calls))
                messages += [{"role": "tool", "tool_call_id": call["id"],
                              "content": call["result"]} for call in step.calls]
            box.set_outputs(answer)
            box.set_attributes({"stopped": stopped, "steps": len(steps)})
        return Result(answer, messages, steps, stopped)

    def _ask_model(self, messages):
        """One model call, with the whole conversation and all the tools."""
        options = dict(self.options)
        if self.tools:
            options["tools"] = [tool.spec() for tool in self.tools.values()]
        sent = {"messages": list(messages), **options}
        with span(self.model.name, "CHAT_MODEL", **sent) as box:
            reply = self.model.ask(**sent)
            box.set_outputs({k: reply[k] for k in ("text", "tool_calls")})
            box.set_attributes(tokens(reply))
        return reply

    def _run_tool(self, call):
        """Run one requested tool. An error becomes the result, and the run goes on."""
        name = call["function"]["name"]
        text = call["function"].get("arguments") or "{}"
        start, error = time.time(), None
        with span(name, "TOOL", arguments=text) as box:
            try:
                if name not in self.tools:
                    raise ToolError(f"There is no tool {name}. "
                                    f"The tools are {', '.join(self.tools)}.")
                tool = self.tools[name]
                result = as_text(tool.function(**read_arguments(tool, text)))
            except ModelUnavailable:                # no quota: the model cannot help
                raise
            except Exception as problem:
                error = str(problem)[:500]
                result = f"ERROR: {error}"
            box.set_outputs(result)
            box.set_attributes({"failed": error is not None})
        return {"id": call["id"], "tool": name, "arguments": text, "result": result,
                "error": error, "seconds": round(time.time() - start, 2)}


def as_text(value):
    """What a tool returned, as text for the model: JSON, unless it is text already."""
    if isinstance(value, str):
        return value
    return json.dumps(value, default=str, ensure_ascii=False)


def request_message(reply, calls):
    """The model's request, as it goes back into the conversation, without its reasoning.
    Arguments that are not JSON become {}: the error message already quotes them."""
    def clean(text):
        try:
            return text if isinstance(json.loads(text), dict) else "{}"
        except json.JSONDecodeError:
            return "{}"
    return {"role": "assistant", "content": reply["text"], "tool_calls": [
        {"id": call["id"], "type": "function",
         "function": {"name": call["tool"], "arguments": clean(call["arguments"])}}
        for call in calls]}


def why_it_stopped(reply):
    """A reply without a tool request: a full answer, one cut by max_tokens, or nothing."""
    if reply.get("finish_reason") == "length":
        return "cut_off"
    return "answered" if reply["text"].strip() else "empty"


# ----------------------------------------------------------------------- rehearsal
class ScriptedModel:
    """Plays back replies you wrote yourself. It costs nothing and always says the same: use it to
    test the loop, never to judge an answer. A tool request is a (name, arguments) tuple."""

    name = "scripted"

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []        # `seen`: the messages of every call

    def ask(self, messages, **options):
        self.seen.append(list(messages))
        line = self.replies.pop(0)
        request = isinstance(line, tuple)
        calls = [{"id": f"call_{len(self.seen)}", "type": "function",
                  "function": {"name": line[0], "arguments": line[1]}}] if request else []
        return {"text": "" if request else line, "tool_calls": calls, "prompt_tokens": 0,
                "completion_tokens": 0, "seconds": 0.0, "attempts": 1,
                "finish_reason": "tool_calls" if request else "stop"}
