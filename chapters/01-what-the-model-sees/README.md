# Chapter 1: what the model sees

| File | Content |
|---|---|
| `support_request.py` | one request of a support assistant, written by hand: messages and tool definitions |
| `01-what-the-model-sees.py` | the notebook: the request, an estimate of its parts, the real counts of two models |

The functions are in `shared/ctxlab/anatomy.py`, their tests in `tests/test_anatomy.py`.

## Run it

The notebook needs no tables. On your computer, without a workspace:

```bash
python chapters/01-what-the-model-sees/support_request.py
```

## What it costs

| Part | Model calls | Tokens |
|---|---|---|
| Estimate (default) | 0 | 0 |
| `call_models = yes`: count nine elements with two models | 22 | about 5,000 to 8,000 |
| `call_models = yes`: one answer | 1 | about 1,500 to 3,000 |

These figures come from characters divided by four plus a margin for what the models add to each request. The
notebook had not yet run on a workspace when they were written. It ran on 26 December 2026.

`measure()` sends each element once, alone, and the whole request once: about twice the tokens of the request,
plus the fixed part that comes with every call.
