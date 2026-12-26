# Chapter 4: budget, order and degradation

> **Not yet run.** The code passes its tests with a fake model. No result exists yet.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect and how we will judge it, written before the first run |
| `04-budget-order-and-degradation.py` | Experiment 1: five contexts, same questions |
| `partner_terms.py` | makes the sheets: notices, questions, truth, filler |
| `ch04_design.py` | token estimate and power, without a model |

## Run it

1. Run `setup/00-setup`, or at least have the right to create the schema `lab`. The notebook reads no table of the setup.
2. Run the notebook with its defaults: the pilot. Read the advice it prints.
3. Set `stage` to `full` and run it again. When the daily limit stops it, run it again the next day.

Answers go in `lab.text_answers`, twelve rows per call.

## Token estimate

From `python chapters/04-budget-order-and-degradation/ch04_design.py`, with 3,000 tokens assumed per answer:

| Arm | Prompt, one call | Pilot, 2 sheets | Full run, 12 sheets |
|---|---|---|---|
| `short` | 2,487 | 11,024 | 65,844 |
| `similar_mid` | 8,617 | 23,196 | 139,404 |
| `unrelated_long` | 24,587 | 55,178 | 331,044 |
| `similar_long` | 24,615 | 55,214 | 331,380 |
| `similar_long_moved` | 24,615 | 55,214 | 331,380 |
| **All** | | **199,826** | **1,199,052** |

Together 1,398,878 tokens. The cap is 1,500,000, and the notebook stops before it. The rest pays for a second pilot
with two arms, if the first one leaves no room.

The prompt sizes come from characters: 3.95 per token for notices, 4.35 for the other text. We measured both ratios with
the public tokenizer `o200k_base`; the model may count a little differently. The answer size is an assumption. The
pilot measures it.

## Limits

- One model, invented notices, one style of text. Twelve questions share a call.
- The longest context has about 24,600 tokens. The experiment says nothing about longer ones.
- `similar_long` differs from `unrelated_long` in topic and also in format: notices look alike, reviews do not.
- Reviews and tickets are made from a limited set of sentences, so `unrelated_long` repeats itself.
