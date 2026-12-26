# Experiment 1: written before the first run

Written on 26 December 2026, before any model had seen a sheet of this experiment.

## Question

Every fact the answer needs is in the context. Does accuracy fall when the context gets longer? Does similar
text hurt more than unrelated text? Does it matter where the facts are?

An earlier probe with easy questions (one fact, one lookup) lost nothing up to about 30,000 tokens. So these
questions are harder: find all notices of one partner, category and term, choose the one in force on a day,
and often combine two or three results.

## Task

One call is one sheet: 12 questions over one set of notes. Six kinds, each twice: term in force, last day of a
return window, number of notices, sum of two fees, difference between two partners, cheapest of three partners.
The generator computes the truth. A test computes it a second time, from the prompt alone, for every arm.

Twelve questions share a call because of the budget. With one question per call, 1.5 million tokens pay for
fewer than 20 questions at these lengths.

## Arms

All arms have the same instructions, questions and needed notices (about 2,000 tokens).

| Arm | Text around the needed notices | Tokens, about |
|---|---|---|
| `short` | none | 2,500 |
| `similar_mid` | notices for other partners, categories or terms | 8,600 |
| `unrelated_long` | product reviews, tickets, gear guides | 24,600 |
| `similar_long` | notices for other partners, categories or terms | 24,600 |
| `similar_long_moved` | as `similar_long`, with the needed notices in other places | 24,600 |

The added notices never speak about a partner, category and term that a question asks about, so no arm
contradicts the truth.

Place: in each sheet, the notices of six questions are at the edges of the context (first or last tenth) and those of
the other six in the middle fifth. `similar_long_moved` swaps the two groups. Every question is therefore answered
once from an edge and once from the middle.

## Hypotheses

1. Length: accuracy is lower in `unrelated_long` than in `short`.
2. Similarity: accuracy is lower in `similar_long` than in `unrelated_long`.
3. Place: accuracy at the edges and in the middle differs by less than the smallest difference that matters.
   Studies of 2023 models found a loss in the middle; a vendor's report on 18 later models did not.

## Smallest difference that matters

15 points.

## Outcome

Share of questions answered right: exact number, exact date, or exact partner name. A missing answer is wrong.
Answers lost because the reply reached its limit (8,000 tokens) are counted apart. If the pilot has any, the limit is
raised for the full run. If the full run has more than 2% of them in an arm, the text gives accuracy with and without them.

Also reported, without a test: accuracy per kind of question, `similar_mid` against its neighbors, start against end
(in `similar_long`), prompt and answer tokens, seconds.

## Tests

Three comparisons, one per hypothesis, corrected with Holm's method. The test is a sign-flip test on whole sheets:
12 questions of one call are not independent. The interval draws whole sheets again. With 12 sheets it is a little
too narrow, so the test decides, not the interval.

Hypothesis 3 claims a small difference. A large p-value does not prove it. It holds only if the whole interval lies
within 15 points of zero.

## Sizes

- **Pilot:** 2 sheets, 24 questions, all arms, 10 calls. It tests nothing. It shows whether there is room for a loss,
  how many tokens an answer takes, and what share of questions changes.
- **Full run:** 12 other sheets, 144 questions, 60 calls. One model, `config.MODEL`. One repetition: in the pilot of
  Chapter 6, 5 of 200 cells changed in a second repetition, so new questions teach more than repeated ones.

Rule after the pilot:

- `short` below 70%: the task is hard without filler. New pilot at level `easier`, arms `short` and `similar_long` only.
- `similar_long` above 95%: no room. New pilot at level `harder`, arms `short` and `similar_long` only.
- Otherwise the full run at this level.

The level changes at most once. If `similar_long` is still above 95%, the full run is not made, and the result is
"no loss seen up to about 24,000 tokens on this task". Pilot answers never enter the full run.

## What the full run can detect

Simulated with the test above, one comparison at 5%; in brackets at 5%/3, the hardest step of Holm's method.

| True difference | 20% of questions change | 30% change | 20%, and a sheet's questions partly move together |
|---|---|---|---|
| 10 points | 62% (40%) | 46% (27%) | 40% (22%) |
| 15 points | 96% (89%) | 85% (65%) | 79% (61%) |
| 20 points | 100% (100%) | 99% (95%) | 100% (100%) |

So the run sees 15 to 20 points. It cannot rule out a loss of 10 points or less.
