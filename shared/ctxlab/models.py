"""Call a model, wait when the platform says "too fast", and count tokens."""

import random
import time

import requests

from .config import GATEWAY_PATH, SECONDS_BETWEEN_CALLS


class ModelUnavailable(Exception):
    """The model still refuses after every retry. Stop, and resume later."""


def text_of(content):
    """The answer as a string. Reasoning models return blocks: keep the text."""
    if isinstance(content, list):
        return "".join(b.get("text", "") for b in content
                       if b.get("type") == "text")
    return content or ""


def details_of(usage):
    """Reasoning and cached tokens, only if this model reports them. Both are parts of the totals."""
    inside = {"reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
              "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens")}
    direct = {"reasoning_tokens": usage.get("reasoning_tokens"), "cached_tokens": usage.get("cache_read_input_tokens")}
    found = {k: inside[k] if direct[k] is None else direct[k] for k in direct}
    return {k: v for k, v in found.items() if v is not None}


class Model:
    """One model behind Unity Gateway.

    model = Model("system.ai.gpt-oss-120b")
    model.ask([{"role": "user", "content": "Hello"}])["text"]
    """

    _last_call = 0.0                                       # shared by all models: one workspace

    def __init__(self, name, client=None, retries=6, post=requests.post, sleep=time.sleep):
        if client is None:
            from databricks.sdk import WorkspaceClient
            client = WorkspaceClient()
        self.name, self.client, self.retries = name, client, retries
        self._post, self._sleep = post, sleep

    def ask(self, messages, max_tokens=4000, temperature=0.7, **options):
        """Send the messages. Returns text, tool_calls, finish_reason, prompt_tokens, completion_tokens,
        seconds, attempts, and reasoning_tokens and cached_tokens if the model reports them.
        Pass `tools=[...]` to let the model ask for a tool."""
        reply = self._call("/chat/completions", {"messages": messages, "max_tokens": max_tokens,
                                                 "temperature": temperature, **options})
        choice, usage = reply["choices"][0], reply["usage"]
        return {"text": text_of(choice["message"].get("content")),
                "tool_calls": choice["message"].get("tool_calls") or [],
                "finish_reason": choice.get("finish_reason"),
                "prompt_tokens": usage["prompt_tokens"], "completion_tokens": usage["completion_tokens"],
                "seconds": reply["seconds"], "attempts": reply["attempts"],
                **details_of(usage)}

    def embed(self, texts):
        """One vector per text, in the same order. Send at most 8: Free Edition refused a batch of 16."""
        data = self._call("/embeddings", {"input": texts})["data"]
        return [[float(x) for x in item["embedding"]] for item in sorted(data, key=lambda item: item["index"])]

    def _call(self, path, body):
        """Send, and wait and retry when the platform asks for it. Returns the parsed answer."""
        for attempt in range(1, self.retries + 1):
            self._sleep(max(0.0, SECONDS_BETWEEN_CALLS - (time.time() - Model._last_call)))
            start = Model._last_call = time.time()
            status, detail, wait = self._send(path, {"model": self.name, **body})
            if status == 200:
                return {**detail, "seconds": round(time.time() - start, 2), "attempts": attempt}
            if "daily limit" in str(detail):               # Free Edition says this with status 400
                raise ModelUnavailable(f"{self.name}: the free daily limit is used up. {detail}")
            if status != 429 and status < 500:             # our mistake: a retry cannot help
                raise ValueError(f"{self.name} answered {status}: {detail}")
            if attempt < self.retries:
                self._sleep(wait or min(60, 2 ** attempt) + random.random())
        raise ModelUnavailable(f"{self.name} after {self.retries} attempts: {status} {detail}")

    def _send(self, path, body):
        """One HTTP call: (status, parsed answer or error text, seconds the server asks to wait)."""
        url = f"{self.client.config.host}{GATEWAY_PATH}{path}"
        try:
            reply = self._post(url, headers=self.client.config.authenticate(), json=body, timeout=180)
        except requests.RequestException as error:
            return 503, type(error).__name__, None
        if reply.status_code == 200:
            return 200, reply.json(), None
        wait = reply.headers.get("Retry-After", "")
        return reply.status_code, reply.text[:400], float(wait) if wait.isdigit() else None

    def count_tokens(self, text):
        """How many tokens this model sees in `text`: ask with and without it, take the difference."""
        def size(content):
            return self.ask([{"role": "user", "content": content}], max_tokens=16)["prompt_tokens"]
        return size("Hi\n" + text) - size("Hi\n")
