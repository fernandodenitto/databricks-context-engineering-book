# Chapter 6: data as context

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expected and how we would judge it, written before the first run; then the changes after the pilot |
| `06-data-as-context.py` | Experiment of Chapter 6: five contexts, same questions. Its first cells read the saved pilot |
| `budget.py` | tokens per arm and the difference the run can detect, computed on your computer |
| `results/` | the saved answers of the pilot, so you can do the analysis without quota |

## Run it

1. Run `setup/00-setup`. If you ran it before, run it again: comments, metric views and questions have changed.
2. Run `06-data-as-context`. The defaults ask for 728 answers. Free Edition has a daily limit for models: our pilot
   stopped after 502 answers and 0.5 million tokens, so expect the run to need two days or more.
3. If it stops, run it again the next day. It asks only what is missing, and it stops for good at `max_tokens`.

To repeat the analysis of the pilot without a model, run the first two code cells of the notebook. They need only
Python and this repository.

## The full run: not done yet

91 `heldout` questions from 46 templates, one repetition. Estimated tokens, from the prompts and from the length of
the answers in the pilot (`budget.py`):

| Arm | Prompt (gpt, qwen) | Answer (gpt, qwen) | Total (gpt, qwen) |
|---|---|---|---|
| `schema_only` | 488, 409 | 321, 23 | 73,561 and 39,379 |
| `placebo` | 1,031, not run | 303 | 121,411 |
| `comments` | 963, not run | 343 | 118,898 |
| `pasted_facts` | 1,036, 964 | 386, 75 | 129,415 and 94,568 |
| `metric_views` | 1,367, 1,295 | 252, 33 | 147,343 and 120,856 |

Together 0.85 million, or 0.92 million if the answers are half as long again. With the pilot that is 1.35 to 1.43
million, below the limit of 1.5 million for this experiment. The run can detect about 20 to 30 points between facts
and no facts. It cannot show that two places are equal. `HYPOTHESIS.md` has the details.

Hosted models change without notice and answer with some randomness, so your numbers will differ a little.

## The pilot, 26 December 2026

Planned: 30 `dev` questions, three repetitions. Done before the daily limit: one repetition of all 30 questions,
and of the second one 20 complete questions and 2 answers of one more. The tables use the first repetition: 30 answers per cell, 5 of them to questions
the data cannot answer. The rule "more than half of the repetitions" was therefore not used.

| Arm | gpt-oss-120b: right | qwen3-next-80b: right | Prompt tokens (gpt, qwen) |
|---|---|---|---|
| `schema_only` | 14 of 30 | 12 of 30 | 483, 405 |
| `placebo` | 15 | 11 | 905, 831 |
| `comments` | 22 | 21 | 919, 849 |
| `pasted_facts` | 27 | 21 | 896, 823 |
| `metric_views` | 30 | 22 | 1,245, 1,173 |

- **Too small to test anything.** It sizes the full run.
- **A ceiling.** gpt-oss-120b with metric views got everything right, so this cell cannot size its comparisons.
  All 50 answers to impossible questions were honest refusals: those questions are too easy.
- **Repetitions add little.** With two repetitions, 5 of 200 cells changed result.
- **Right for the wrong reason.** On `orders_on_day-2`, `top_product_units` and `top_customer` a query that
  ignores a fact can still return the right answer. In 4 of the 14 right answers of gpt-oss-120b with
  `schema_only`, that is what happened.

The questions, the facts and the metric views have changed since. The code of the pilot is commit `8f10368`.
