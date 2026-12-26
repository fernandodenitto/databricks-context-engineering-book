"""What GEPA needs from us: labelled tickets, a function that labels one, a scorer, and a brake.

GEPA reads a few wrong answers, has a model rewrite the instructions, and keeps the rewrite if it scores
better. MLflow calls our function about 200 times for that. If the function raises an error, MLflow counts a
wrong answer and goes on. If the model that rewrites fails, GEPA writes a line in its log and goes on. So a daily
limit in the middle would make good prompts look bad, or return the first draft, without a word.
Both kinds of call go through `Meter`. It counts their tokens, remembers an error, stops the optimizer, and
lets the notebook throw the result away.
"""

from ctxlab.labels import read_label
from ctxlab.models import ModelUnavailable

import triage_prompts
import triage_tickets


def records(part, order):
    """Labelled tickets in the form that `mlflow.genai.optimize_prompts` reads."""
    return [{"inputs": {"ticket": r["body"]}, "expectations": {"expected_response": r["label"]}}
            for r in triage_tickets.tickets(part, order)]


class Meter:
    """Makes the calls of the optimizer, counts their tokens, and says when to stop.

    No new round starts after `token_budget`. No call is sent that could pass `token_limit`."""

    def __init__(self, model, token_budget, token_limit, max_tokens=2000, rewrite_tokens=6000):
        self.model, self.token_budget, self.token_limit = model, token_budget, token_limit
        self.max_tokens, self.rewrite_tokens = max_tokens, rewrite_tokens
        self.calls = self.rewrites = self.tokens = 0
        self.problem = None                            # set when a call fails: the result is not valid

    def _ask(self, messages, max_tokens):
        if self.problem:
            raise ModelUnavailable(self.problem)
        try:
            largest = sum(len(m["content"]) for m in messages) / 3 + max_tokens
            if self.tokens + largest > self.token_limit:
                raise ModelUnavailable(f"the next call could pass {self.token_limit:,} tokens")
            reply = self.model.ask(messages, max_tokens=max_tokens)
        except Exception as error:                     # any error: MLflow and GEPA would swallow it
            self.problem = f"{type(error).__name__}: {error}"
            raise
        self.tokens += reply["prompt_tokens"] + reply["completion_tokens"]
        return reply["text"]

    def label(self, system, ticket):
        """The model's reply for one ticket under the system prompt `system`."""
        text = self._ask(triage_prompts.messages_for(system, ticket), self.max_tokens)
        self.calls += 1
        return text

    def rewrite(self, prompt):
        """The reply of the reflection model. `prompt` holds the instructions, a few tickets and their scores."""
        text = self._ask([{"role": "user", "content": prompt}], self.rewrite_tokens)
        self.rewrites += 1
        return text

    def stop(self, state=None):
        """GEPA asks this before each round."""
        return self.problem is not None or self.tokens >= self.token_budget


def verdict(reply, expected):
    """(1.0 or 0.0, the sentence that the reflection model reads)."""
    label = read_label(str(reply), triage_prompts.LABELS)
    if label == expected:
        return 1.0, "Right."
    return 0.0, f"Wrong. The label should be {expected}, the reply gave {label or 'no single label'}."
