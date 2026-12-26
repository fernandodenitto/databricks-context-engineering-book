"""MLflow spans in one line, and nothing at all when MLflow is not installed."""

import contextlib

try:
    import mlflow
except ImportError:                                        # the tests run without it
    mlflow = None


class _NoSpan:
    """Stands in for a span: takes the same calls and forgets them."""

    def set_outputs(self, outputs):
        pass

    def set_attributes(self, attributes):
        pass


@contextlib.contextmanager
def span(name, kind, **inputs):
    """One box in the trace. `kind` is AGENT, CHAT_MODEL, TOOL or RETRIEVER."""
    if mlflow is None:
        yield _NoSpan()
        return
    with mlflow.start_span(name=name, span_type=kind) as live:
        live.set_inputs(inputs)
        yield live


def tokens(reply):
    """The attribute from which MLflow adds up the tokens of a trace."""
    used, written = reply["prompt_tokens"], reply["completion_tokens"]
    return {"mlflow.chat.tokenUsage": {
        "input_tokens": used, "output_tokens": written,
        "total_tokens": used + written}}


def as_documents(found):
    """Search results in the form that MLflow shows as documents."""
    if mlflow is None:
        return found
    from mlflow.entities import Document
    return [Document(id=f["chunk_id"], page_content=f["text"], metadata={"score": f["score"]}) for f in found]
