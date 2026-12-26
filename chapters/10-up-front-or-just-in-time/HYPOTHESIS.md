# Pasted table or query tool: written before the first run

Written on 26 December 2026. No model had seen these questions.

## Question

A model needs rows of a small table. Does it matter whether the rows are in the prompt or behind a query tool: for the
tokens, for the time, for the answers?

## Arms

| Arm | What the model gets | Model calls |
|---|---|---|
| `pasted_table` | the task, the description of the table, all 120 rows | 1 |
| `query_tool` | the same task and description, no rows, one tool that runs a SELECT | up to 4 |

Task, description, limit per answer (2,000 tokens) and temperature (0) are the same. A test compares the texts.

## Questions

Sixteen, each asked once in both arms. Eight read one cell (`lookup`). Eight need 4 to 20 cells (`several`): a sum, or
the best of a month. The truth comes from the generator.

## Hypotheses

1. **Tokens (the only test).** `query_tool` uses fewer tokens per question than `pasted_table`, input and output
   together, all calls of the question counted. Two-sided exact sign test, 0.05. With 16 pairs that needs 13.
2. **Right answers (described, not tested).** On `lookup` both arms are alike. On `several` the pasted table loses some,
   because the model has to add or compare by itself.
3. **Time (described).** `query_tool` takes longer in the median, because it needs at least two model calls and a query.

## What is decided by design

The size of the table is our choice, and hypothesis 1 depends on it. With 20 rows the pasted table would send
less, with 1,000 rows far more. So a win for the tool is a statement about 120 rows. What we do not know before the run is how
much the model writes: adding up rows may cost many tokens of reasoning, and queries may fail and be repeated.

The description of the table is good in both arms. With cryptic columns the tool would suffer more: it has no rows to
look at.

## What the run can detect

- A difference in right answers only if it is very large. Six questions would have to change, all in the same
  direction, for p < 0.05: 5 to 0 gives 0.063, 6 to 0 gives 0.031.
- So "no difference in accuracy" will not be written, whatever comes out. The counts are printed.

## Rules

- One repetition. Nothing is asked again because the answer was wrong.
- An answer without the line `ANSWER:` is wrong and counted as "no answer line". An answer cut by the limit is wrong and counted as "cut
  off". So is a run that ends at the step limit.
- The test is done only when all 16 pairs exist.
- A route that cannot be read counts as wrong, also when `clarify` was expected.
- The router stage is a description: 48 messages, right or wrong against the label of the author.

## Changed after the first writing, before any call of a model

26 December 2026, independent check. Questions, arms, prompts and the test are the same as before.

- Scoring, alike for both arms: narrow spaces and special hyphens are read as the usual ones, and "1 795" is one number.
- If the daily limit stops a query of the tool, the question is broken off and asked again. Before, it would have counted as a
  failure of the tool arm.
- The tool refuses other tables also in a list with commas, and accepts its own name in any case.
- Unreadable replies of the router are stored and counted as wrong. Before, they passed as `clarify`.
