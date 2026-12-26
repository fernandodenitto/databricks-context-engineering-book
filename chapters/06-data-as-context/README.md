# Chapter 6: data as context

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expected and how we would judge it, written before the first run |
| `06-data-as-context.py` | Experiment 2: five contexts, same questions |
| `results/` | the saved answers of the pilot, so you can do the analysis without quota |

## Run it

1. Run `setup/00-setup`.
2. Run `06-data-as-context`. The defaults ask for 900 answers, about 0.9 million tokens. Free Edition has a
   daily limit for models: our pilot stopped after 502 answers and 0.5 million tokens.
3. If it stops, run it again the next day. It asks only what is missing.

To repeat the analysis without a model, read `results/pilot-answers.csv` with `ctxlab.report.read_csv`.

Hosted models change without notice and answer with some randomness, so your numbers will differ a little.

## The pilot, 26 December 2026

Planned: 30 `dev` questions, three repetitions. Done: one repetition of all 30 questions, and a second one of
20, before the daily limit. The tables use the first repetition: 30 answers per cell, 5 of them to questions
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
  `schema_only`, that is what happened. The questions stay as they are for this pilot.
