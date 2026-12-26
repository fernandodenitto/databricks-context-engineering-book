# Chapter 4: budget, order and degradation

> **Run on 26 December 2026** on Databricks Free Edition: two pilots and the full run. Answers and tables are in `results/`.

| Arm, 144 questions each | Prompt tokens | Right |
|---|---|---|
| `short` | 2,564 | 81% |
| `similar_mid` | 8,707 | 55% |
| `unrelated_long` | 24,625 | 51% |
| `similar_long` | 24,717 | 35% |
| `similar_long_moved` | 24,717 | 35% |

Length costs 31 points (95% interval 20 to 41), similar text another 15 (10 to 22). Edge or middle: no difference that matters.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect and how we will judge it, with the changes made before the first run |
| `04-token-budget.py` | the budget per element, a limit for the answer, three efforts; its first half calls no model |
| `token_budget.py` | the functions of that notebook |
| `04-budget-order-and-degradation.py` | Experiment of Chapter 4: five contexts, same questions |
| `partner_terms.py` | makes the sheets: notices, questions, truth, filler |
| `ch04_design.py` | cost, number of sheets, power and error bounds, without a model |

## Run it

1. `04-token-budget.py` needs the tables of `setup/00-setup`. The experiment reads none of them, only the schema `lab`.
2. Run `04-budget-order-and-degradation.py` with its defaults: the pilot. Read the advice it prints.
3. Follow the advice. If answers were cut at the limit, set `max_tokens` to 16000 and keep it for every later stage. `stage` = `full` computes its number of sheets from the pilot. When the daily limit stops it, run it
   again the next day.

Answers go in `lab.text_answers`, twelve rows per call. A call lost to a timeout leaves one row with status `timeout`.
An older table gets the new columns the first time a notebook runs.

## Token estimate

From `python chapters/04-budget-order-and-degradation/ch04_design.py`, with 3,000 tokens assumed per answer:

| Arm | Prompt, one call | Pilot, 2 sheets | Full run, 12 sheets |
|---|---|---|---|
| `short` | 2,499 | 11,048 | 65,988 |
| `similar_mid` | 8,629 | 23,220 | 139,548 |
| `unrelated_long` | 24,643 | 55,302 | 331,716 |
| `similar_long` | 24,627 | 55,240 | 331,524 |
| `similar_long_moved` | 24,627 | 55,240 | 331,524 |
| **All** | | **200,050** | **1,200,300** |

Together 1,400,350 tokens. The cap was 1,480,000 for everything, and is 2,400,000 since the pilot (`HYPOTHESIS.md`, last section). The size of an answer is an assumption until the pilot
measures it. It decides the number of sheets:

| Tokens per answer | Sheets after the pilot | After a harder pilot | After 6 harder sheets |
|---|---|---|---|
| 1,000 | 13 | 13 | 11 |
| 2,000 | 13 | 12 | 10 |
| 3,000 | 12 | 11 | 10 |
| 4,000 | 11 | 10 | 9 |
| 5,000 | 11 | 10 | 8 |
| 6,000 | 10 | 9 | 8 |

Below 8 sheets there is no full run. A second pilot at the harder level takes about 68,000 tokens, four more sheets there
136,000.

The prompt sizes come from characters: 3.95 per token for shop notices, 3.85 for campground notices. We measured both ratios
with the public tokenizer `o200k_base`; the model may count a little differently. The plan uses the measured size.

## Limits

- One model, one effort, invented notices, one style of text. Twelve questions share a call.
- The longest context has about 24,600 tokens. The experiment says nothing about longer ones.
- `similar_long` and `unrelated_long` have the same form, but campgrounds are only one unrelated subject. Reviews or code
  could act differently.
