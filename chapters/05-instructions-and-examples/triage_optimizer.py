"""What GEPA needs from us: labelled tickets, a function that labels one, a scorer, and a brake.

GEPA reads a few wrong answers, has a model rewrite the instructions, and keeps the rewrite if it scores
better. MLflow calls our function hundreds of times for that. If the function raises an error, MLflow counts
a wrong answer and goes on. So a daily limit in the middle would make good prompts look bad without a word.
`Meter` remembers the error, stops the optimizer, and lets the notebook throw the result away.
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
    """Labels tickets, counts tokens, and says when to stop."""

    def __init__(self, model, token_budget, max_tokens=2000):
        self.model, self.token_budget, self.max_tokens = model, token_budget, max_tokens
        self.calls = self.tokens = 0
        self.problem = None                            # set when the model refuses: the result is not valid

    def label(self, system, ticket):
        """The model's reply for one ticket under the system prompt `system`."""
        if self.problem:
            raise ModelUnavailable(self.problem)
        try:
            reply = self.model.ask(triage_prompts.messages_for(system, ticket), max_tokens=self.max_tokens)
        except ModelUnavailable as error:
            self.problem = str(error)
            raise
        self.calls, self.tokens = self.calls + 1, self.tokens + reply["prompt_tokens"] + reply["completion_tokens"]
        return reply["text"]

    def stop(self, state=None):
        """GEPA asks this before each round."""
        return self.problem is not None or self.tokens >= self.token_budget


def verdict(reply, expected):
    """(1.0 or 0.0, the sentence that the reflection model reads)."""
    label = read_label(str(reply), triage_prompts.LABELS)
    if label == expected:
        return 1.0, "Right."
    return 0.0, f"Wrong. The label should be {expected}, the reply gave {label or 'no single label'}."
