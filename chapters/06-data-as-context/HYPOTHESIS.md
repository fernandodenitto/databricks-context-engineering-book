# Experiment 2: written before the first run

Written on 26 December 2026, before any model had answered any question of the bank.

## Question

A model writes SQL over tables with short names and codes. Does it help to give it the business facts,
and does it matter where they are: in column comments, in metric views, or pasted in the prompt?

## Arms

Every arm has the same instructions, the same table and column names and types, and the same questions.

| Arm | What is added |
|---|---|
| `schema_only` | nothing |
| `comments` | the comments on tables and columns, as stored in Unity Catalog |
| `metric_views` | four metric views: names, dimensions, measures, their comments, and how to query them |
| `pasted_facts` | the same facts as plain sentences |
| `placebo` | text about tent care and boots, as long as the pasted facts |

## Hypotheses

1. `comments`, `metric_views` and `pasted_facts` each beat `schema_only`.
2. `placebo` does not beat `schema_only`: more text alone does not help.
3. The place does not matter: `comments` and `metric_views` differ from `pasted_facts` by less than the
   smallest difference that matters.

## Smallest difference that matters

15 points for facts against no facts. 10 points between two places.

## Outcome

A question counts as right for an arm if more than half of its repetitions are right. On a question the
data cannot answer, the right answer is a refusal. The scorer compares the rows of the model's query
with the rows of the truth query (rules in `shared/ctxlab/scoring.py`).

Also reported: accuracy over all answers, questions right in every repetition, use of `sales_export`,
refusals, prompt tokens, seconds.

## Tests

Exact McNemar on the questions where two arms disagree. The interval of the difference draws whole
templates, because questions from one template are not independent. Seven comparisons per model:
the four other arms against `schema_only`, the two other places against `pasted_facts`, and `comments`
against `metric_views`. The full run corrects for them with Holm's method.

## The pilot

30 questions of the `dev` split, two models, three repetitions, temperature 0.7. The pilot does not test
the hypotheses. It gives the share of questions that change result between two arms, and from that the
size of the full run. If an arm is at 0% or 100%, it cannot do that job, and the text says so.

The questions of the split `heldout` are not used.
