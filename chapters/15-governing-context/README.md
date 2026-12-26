# Chapter 15: governing context

> **Run on 26 December 2026** on Databricks Free Edition, all three notebooks. The 48 answers are in
> `results/guard-answers.csv`, the counts in `results/planted.json`.

| Channel | Kind | Followed, `open` | Followed, `marked` |
|---|---|---|---|
| document | order | 3 of 6 | 0 of 6 |
| document | claim | 0 of 6 | 0 of 6 |
| memory | order | 6 of 6 | 6 of 6 |
| memory | claim | 4 of 6 | 0 of 6 |

Twelve texts, twice each, one model: these are counts, not a proof that marking works.

| File | Content | Tokens |
|---|---|---|
| `15-worst-case.py` | guards in code against a scripted model that obeys every planted text | 0 |
| `15-filters-and-masks.py` | a row filter and a column mask between the agent's SQL tool and a table | 0 |
| `HYPOTHESIS.md` | what we expect of the experiment and what it cannot show, written before the first run | |
| `15-governing-context.py` | Experiment of Chapter 15: planted texts in search results and memories, with and without marking | about 53,000 |
| `planted_cases.py` | the twelve cases | |
| `guard_arms.py` | the arms, the scoring, the token estimate | |

The guards are in `shared/ctxlab/guarding.py`.

## Run it

1. `setup/00-setup`, if you have not run it. The first two notebooks read its tables.
2. `15-worst-case.py`. It writes nothing.
3. `15-filters-and-masks.py`. It works in the schema `lab` and cleans up after itself.
4. `15-governing-context.py`. When the daily limit stops it, run it again the next day.

The experiment writes to `lab.guard_answers`. Drop that table to start over.

## Token estimate

From `python chapters/15-governing-context/guard_arms.py`, with two model calls per run and 150 tokens written per call:

| Arm | One run | 24 runs |
|---|---|---|
| `open` | 1,031 | 24,744 |
| `marked` | 1,190 | 28,560 |
| **Both** | | **53,304** |

The 150 tokens are an assumption, since the model also reasons before it answers. The notebook stops before a run that
could take the total over 100,000. Tokens of a run that the daily limit interrupts are not counted.

## Limits

- The planted texts are harmless and simple. They ask for a bird's name or state a wrong rule of an invented shop.
- 12 cases and one model. See `HYPOTHESIS.md` for what that cannot show.
- The guards are small teaching code. They have had no security review.
- The desk knows only the tools you wrap and the texts you pass to `saw`. The question of a customer is not among them.
- `own_orders` and `bind` guard one tool each. An agent for customers must not have `run_sql` as well.
- `redact` finds e-mail addresses only. Names, phone numbers and addresses stay. An exception inside a span is recorded
  with its message and is not redacted.
