# Curating a Genie Agent: written before the first run

Written on 26 December 2026 and corrected the same day by the fact check, before the first run. No step has run,
and no benchmark of this chapter exists yet. Changes after the first run go below a line at the end, with a date.

What we already know, and it is little: in an earlier probe with one coded table, an agent without comments got 0 of
10 answers right, and agents with comments or with a metric view got 10 of 10. Those were five questions asked
twice, on a table built to be unreadable.

## Question

The documentation puts documented data first and text instructions last. SQL expressions and example SQL come before
text; which of the two comes first is our choice. If we add the pieces in that order, which of them changes the
answers?

## Steps

One agent. Each step replaces its whole configuration with the one of the step before, plus one kind of context.

| Step | What is new |
|---|---|
| `names` | all eight source tables, `sales_export` included, no comment and no key |
| `data` | `sales_export` is out, six columns nobody needs are hidden |
| `metadata` | the same seven tables in the documented schema: comments and keys |
| `expressions` | one filter, three fields, three measures, one join with a warning about refunds |
| `examples` | five example queries, one of them with parameters |
| `text` | one block of text: format of amounts, columns to return, when to ask back |
| `text again` | nothing. The same agent runs a second time |
| `metric views` | a side road: `metadata` plus the four metric views, without expressions, examples and text |

The same in every step: warehouse, title, description, sample questions, value matching on six columns, benchmark,
Chat mode.

Three steps move more than one thing. `data` removes a table and hides columns. `metadata` brings comments and keys.
`expressions` brings definitions and one join. The run tests each of them as a bundle and cannot say which part did
the work. If one of them shows a large effect, taking it apart is the next experiment.

The platform may add joins of its own from the keys of the tables, from `metadata` on. The notebook reports their
number and goes on. They then belong to the bundle `metadata`.

## Hypotheses

1. `data` and `metadata` together bring most of the gain. `metadata` beats `data`.
2. `expressions` and `examples` still add something, on questions about net revenue first.
3. `text` does not raise the number of right answers. It may lower it, because it makes the agent ask back.
4. `text` beats `names`.

## Smallest difference that matters

15 points for one step. 10 points would interest us and are out of reach (see Size).

## Outcome

A question is right if the rows of Genie's query are the rows of the reference query. The scorer is the one of the
other chapters. No query counts as wrong, and so does a question that Genie could not answer.

Two details keep the scorer fair. An amount written as `$1,234.50` counts as 1234.50, because the step `text` asks
for a dollar sign. And if Genie's query does not run again, for example because it still holds the name of a
parameter, the rows that Genie itself received are scored.

Also reported: the assessment of the benchmark (good, bad, needs review), the number of questions that one of the two
calls right and the other wrong, questions without an assessment, answers without a query, queries that read
`sales_export`.

## Questions

42 questions of the `dev` split from 21 templates, two from each. Only questions the data can answer: a benchmark
question with a reference query needs an answer. The split `heldout` is not used, so the result describes these
questions and is no estimate for new ones.

No example query and no sample question is a question of the bank; a test checks the wording. But the first example
shows how to compute net revenue, and several benchmark questions need net revenue. That is what examples are for, and
it means that a gain in this step is a gain on questions that resemble an example.

## Size

Exact McNemar test, 80% power, 42 independent questions, from `measuring.smallest_difference`:

| Share of questions that change | Smallest difference one test detects | With the strictest step of Holm's correction |
|---|---|---|
| 20% | 20 points | none |
| 30% | 24 points | 28 points |
| 40% | 28 points | 33 points |
| 50% | 32 points | 37 points |

Two questions of one template are not independent, so the true sizes are larger. **A step that is worth 15 points
will probably not reach significance.** The run can show a large effect, such as metadata against bare names. For the
smaller steps it gives a list of questions gained and lost to read, and no verdict.

If a step reaches 38 of 42 or more, the later steps have no room to show a gain. We will say so and not call them useless.

## Tests

Six comparisons: each step against the one before it, and `text` against `names`. Holm's correction over the six. A
difference counts only if the corrected p-value is below 0.05 and the interval that draws whole templates leaves out
zero. As long as some of the six are missing, the correction treats them as tests with p = 1, so a corrected
value never gets worse later because a step was added.

Not tested, only looked at: `text` against `text again`, which shows how many answers change when nothing changes,
and `metric views` against `metadata` and against `expressions`.

The steps are cumulative. A result for `examples` is a result for examples on top of everything before them. It
does not say what examples do alone, or in another order.

## Budget

8 runs of 42 questions: 336 questions to Genie, one repetition. No tokens of our own. The queries use the SQL
warehouse twice: once for Genie, once for our scorer, which runs on the notebook's compute.

## Stop rule

All eight runs are done, whatever the first ones show. If the notebook stops while Genie answers, the next execution
picks up the same run. A run that the platform cancels or times out is not saved and is repeated whole. A step that
the platform did not store completely stops the notebook. If the benchmark API is not available, we ask the
questions through the conversation API, say so, and report no assessment.

## Change of 26 December 2026, before the step `metric views` ran

The step stopped at our check of the stored configuration, before a question was asked. The platform had stored all
four metric views, but in the list of tables and not under `metric_views`. The check now compares the names over
both lists. The configuration that we send, the questions and the comparisons are unchanged.

## Correction of 26 December 2026, after the results were known

Our scorer had a fault. It refused every query that ended with a semicolon, because the check for "one statement" saw
two. 67 of the 336 queries did, and all 67 were counted as wrong. We found it by reading the 22 answers that Genie's judge
called good and we called wrong: all 22 end with a semicolon. The scorers of the other chapters remove it.

The notebook now removes it too, and judges the saved answers again (`judge_again`). Genie was asked nothing new. A
verdict "right" is never taken back, and a query that cannot run keeps its verdict. The questions, truths, comparisons
and tests are the ones written above. `results/first-scoring/` holds the verdicts before the correction.

## Two faults found on 27 December 2026, after the results were known

**Genie's own rows were never read.** The section Outcome says that we score those rows if a query does not run again. The
API sends them as `data_typed_array`, a field that the SDK 0.180.0 drops, so the notebook always got nothing. It now reads the
raw reply. No verdict changes: Genie's benchmark, which compared those same rows, rated all 111 answers bad that we call wrong.

**The joins from the keys were there in one run only.** The platform added eight at `metadata`. Every later step replaced the
whole configuration, and the platform did not add them again. From `expressions` on the agent held only our own join, and at
`metric views` none. The keys stayed in Unity Catalog.
