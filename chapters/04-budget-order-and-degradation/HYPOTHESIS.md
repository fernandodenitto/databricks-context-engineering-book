# Experiment of Chapter 4: written before the first run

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

## Changes before the first run

Written later on 26 December 2026, after a review of the design. Still no model has seen a sheet. The text above is
the first version and stays as it was. Where the two differ, this section counts.

**Filler.** `unrelated_long` now holds notices of invented campgrounds: cancellation period, site fee, parking fee.
They have the same form as the notices of the shops, with a date and a number in each line. No question speaks about a
campground. The two long arms now differ in subject and no longer in form. Lines are slightly longer, so there are
about 5% fewer of them for the same number of tokens. All arms hold a sheet's needed notices as before.

**Evidence against hypothesis 2.** Levy and others (2024, "Same Task, More Tokens") found the opposite in most of
their cases: passages on other subjects lowered accuracy more than passages like the relevant ones. We keep the
hypothesis as written. The test is two-sided, so it can also find the opposite.

**Hypothesis 3 is an estimate.** It claims a small difference, and a test for a difference cannot confirm that. It
leaves the Holm family. We report edge against middle with its interval, and say "no difference that matters" only if
the whole clustered interval lies within 15 points of zero. Holm's method now corrects for two tests, hypotheses 1 and
2, and its harder step is 2.5%.

**Size.** The pilot measures how long the answers are. The notebook then computes how many sheets the rest of the
budget pays for, in all five arms, and takes that number: at most 14, at least 8, otherwise there is no full run. It
takes the arm with the longest answers and adds 10%. If answers have 3,000 tokens, that is 12 sheets after the pilot,
11 after a second pilot at the harder level. A sheet starts only if all its calls fit. Only sheets with an answer in
every arm are analyzed. The notebook shows no result of the full run before its last sheet. If the budget ends first,
we report the number of complete sheets and what that number detects.

**Ceiling.** Two sheets are too few to say "no loss". If `similar_long` is still above 95% at the harder level, four
more sheets follow there, in `short` and `similar_long` (stage `ceiling`, 8 calls, about 136,000 tokens). At 95% or
less on the six sheets, the full run is made. Above 95%, it is not, and the result is "no loss seen up to about 24,000
tokens on this task, with this error still possible". The error is a one-sided 95% bound, printed twice: for
independent questions, and for half as many, because the questions of a sheet partly go wrong together. The six sheets
include the two of the harder pilot, which were chosen because they looked good, so the bound is a little too kind.

| Right in 72 | Error still possible, independent | Partly together |
|---|---|---|
| 72 | 4.1% | 8.0% |
| 71 | 6.4% | 12.5% |
| 70 | 8.5% | 12.5% |
| 69 | 10.4% | 16.5% |

**Settings.** `reasoning_effort` medium and `temperature` 0.7, fixed, sent with each call and saved with each answer.
The effort is not an arm: this experiment says nothing about it. Also saved: `max_tokens`, `finish_reason`, and
reasoning and cached tokens if the model reports them. An answer is used again only if prompt, `max_tokens` and
settings are the same. If the pilot has cut answers and the limit is raised, the pilot is asked again with the new
limit.

**Timeouts.** A call that times out is sent once more, then the run stops. Each lost attempt counts in the budget with
its prompt and the largest possible answer.

**Budget.** (Raised later, see the last section.) The notebook stops at 1,480,000 tokens for everything together. The remaining 20,000 are for the estimate
being wrong.

**What the full run can detect.** Simulated for 12 sheets, one test at 5%; in brackets at 2.5%, the harder step of
Holm's method. The last column is the chance that the interval confirms equal places if they are equal.

| Questions that change | 10 points | 15 points | 20 points | Equal places confirmed |
|---|---|---|---|---|
| 20%, independent | 63% (48%) | 97% (92%) | 100% (100%) | 96% |
| 30%, independent | 45% (32%) | 83% (71%) | 98% (95%) | 82% |
| 20%, 30% of a sheet moving together | 41% (30%) | 82% (72%) | 100% (100%) | 64% |
| 30%, 30% of a sheet moving together | 28% (20%) | 57% (45%) | 85% (75%) | 36% |

The last row is the worst case, and the first table left it out. There the run finds a loss of 15 points about half
the time. With 8 sheets the same row has 16% (8%), 35% (19%), 62% (42%) and 24%.

### After an independent check, 26 December 2026

Still before the first run. The arms, the hypotheses, the tests and the margin are unchanged.

**Count questions.** They asked for the notices "past and present". Of the 28 count questions in the sheets of the full
run, 19 have a notice that starts in 2026, which a model may take for the future and leave out. The question now says:
"Count every one, whatever its start date." The truth is the same as before.

**Reading an answer.** The form of an answer no longer decides. A date with typographic hyphens or written in words, a
partner with "and" for "&", a sum with its result (`29 + 14 = 43`) and a remark in brackets now count by their value. Two
different values still count as wrong. The reason: a model may forget the format more easily after a long text, and that
would look like a loss of accuracy.

**Cut answers.** If the pilot has any, the notebook now says so before any other advice: set the limit to 16,000 and ask
the pilot again. The full run takes its size only from a pilot with the same limit, and keeps back room for five answers of
that size.

**Saving.** Each answer is saved at once. Before, up to four could be lost, and missing from the budget, when the daily
limit stops the compute.

**The interval for the place.** Simulated with 12 sheets: if the true difference is exactly 15 points, the interval lies
inside the margin in 5 to 7% of the runs, not in 2.5%. With 8 sheets it is 5 to 10%.

### After the pilot, 26 December 2026, before any call of the full run

**What happened.** The pilot with 8,000 tokens per reply cut every answer of `similar_long` and `similar_long_moved`. By the
rule above it was asked again with 16,000. No answer was cut then, and 24 questions per arm gave: `short` 18 right,
`unrelated_long` 14, `similar_mid` 12, `similar_long` 10, `similar_long_moved` 8. The advice was the full run at this level.

**What is changed.** The budget goes from 1,480,000 to 2,400,000 tokens. The two pilots took 500,410. An answer took 6,000 to
11,700 tokens on average, not the assumed 3,000, so the old budget paid for 6 sheets, and below 8 there is no full run. The
new one pays for the 12 sheets that were planned.

**Why this is allowed.** The old budget stood for three days of a quota that turned out larger. It was never part of the
argument. We had seen the pilot when we raised it, and the pilot pointed the way we expected. So the change could not be
made blind. What protects the result: the pilot does not enter the full run, the number of sheets is the planned one, and
the notebook shows no result before the last sheet. Arms, hypotheses, tests and margins are unchanged. There will be no
second raise: if the budget ends early, we report the complete sheets.
