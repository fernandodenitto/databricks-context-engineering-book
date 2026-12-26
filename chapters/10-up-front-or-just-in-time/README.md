# Chapter 10: up front or just in time

> **Run on 26 December 2026** on Databricks Free Edition. Answers and counts are in `results/`.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect from the paired run, and what it cannot show, written before the first run |
| `delivery_arms.py` | one table of 120 rows, two ways to deliver it, 16 questions with their answers |
| `delivery_cost.py` | input tokens of a conversation, pasted against fetched: arithmetic, no model |
| `route_questions.py` | 48 messages with the route we would choose, half for the rules and half for the check |
| `router.py` | the router with rules, the router with a model call, and what code resolves by itself |
| `10-up-front-or-just-in-time.py` | the notebook |

`shared/ctxlab/delivery.py` runs an agent per arm and question, saves every answer and resumes.

## Run it

On your computer, without any package:

    python chapters/10-up-front-or-just-in-time/delivery_arms.py
    python chapters/10-up-front-or-just-in-time/delivery_cost.py
    python chapters/10-up-front-or-just-in-time/router.py

In the workspace, the notebook needs the right to create the schema `lab`, and no table of the setup. Set `stage` to
`delivery`, then to `router`.

## Token estimate

| Stage | Model calls | Expected tokens | Stops at |
|---|---|---|---|
| `offline` | 0 | 0 | |
| `delivery` | about 50 | 75,000 | 125,000 |
| `router` | 48 | 16,000 | 25,000 |

The estimate for `delivery` takes 2,000 tokens of prompt for the pasted table, two or three model calls for the tool,
and 500 to 1,000 tokens of reasoning and answer per question. The notebook stops before a question that could pass the
limit by a high estimate, so both stages together should stay below 150,000. The estimate leaves out the rows that a query
returns. The arithmetic in the book takes 1,340 tokens for the same prompt: characters divided by four, a low guess for a table
of short numbers.

## Limits

- One model, one small table, one repetition, 16 questions by one author.
- A smaller or a larger table would change the tokens of one arm and not of the other. `delivery_cost.py` shows by how
  much. The run does not measure it.
- The rules of the router were written by the author of the messages.
