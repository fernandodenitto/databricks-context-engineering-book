# Experiment of Chapter 12: written before the first run

Written on 26 December 2026, before any model had seen a question of this experiment. We had seen one thing: a
rehearsal of the search in which words were counted instead of embedded. It is quoted below where it shaped the plan.

## Question

An assistant has 59 notes about a customer from earlier conversations. How many should enter the prompt? Do too many
hurt as well as too few? Does a replaced fact, stored next to its correction, lead to wrong answers? Does a lookup by
topic do better than a search by meaning?

## Task

One call is one question about one invented customer, with one selection of the customer's notes. Six questions each:

| Kind | Per customer | Example |
|---|---|---|
| `preference` | 1 | Which color does this customer like for gear? |
| `updated` | 2 | Which boot width does this customer need? (an older note says another width) |
| `event` | 1 | On which product did this customer take a workshop in April 2026? |
| `not_known` | 1 | a preference that no note holds, sometimes with a note about a relative |
| `two_memories` | 1 | Where did this customer sleep on the trip for which they bought the Driftline Paddle? |

The generator knows the answers. A test finds them a second time from the notes alone. Every value comes from a short
list, so code reads the answer: no model judges.

## Arms

Instructions and question are the same in all arms. Notes always stand oldest first, with their dates, and the
instructions say that the newer note counts.

| Arm | Notes in the prompt |
|---|---|
| `none` | none; in the pilot only, to check that nobody can guess |
| `semantic_3`, `semantic_10`, `semantic_30` | the closest in meaning, replaced versions included |
| `current_10` | the 10 closest among those not replaced |
| `structured` | all current notes under the topics that a model named for the question (at most three) |

The store is perfect: the generator marks replaced notes. So the experiment tests reading, not writing.

## Hypotheses

1. Too little: `semantic_10` gives more right answers than `semantic_3`. All questions.
2. Too much: `semantic_30` gives fewer right answers than `semantic_10`. Only questions whose needed notes are all among
   the first ten. The search decides which these are, before any chat call. For them the twenty extra notes add
   nothing but company, so a loss can only come from the company. The difference over all questions is reported too.
3. Stale: `current_10` gives fewer stale answers than `semantic_10`. Only `updated` questions.
4. Lookup: `structured` gives more right answers than `current_10`. All questions.

## Smallest difference that matters

10 points for hypotheses 1, 2 and 4. 15 points of stale answers for hypothesis 3.

## Outcome

Share of right answers. For `not_known`, right means that the model says so. Wrong answers are counted apart: `stale`
(a value that used to be true), `declined` (says it is not known, but it is), `other`, `missing`.

Also reported, without a test: every kind on its own, tokens per arm, how often the search finds what is needed, how
often the model names the right topic, and whether the similarity of the best note could tell that nothing is known.

## Tests

Four comparisons, corrected with Holm's method. Questions with the same wording are not independent, so the
sign-flip test and the interval treat a wording as one unit (29 wordings in all, 17 among `updated`).

## Sizes

- **Pilot:** customers 1 to 6, 36 questions, six arms, 252 calls. It tests nothing.
- **Full run:** customers 101 to 140, 240 questions, five arms, 1,440 calls. One model, `config.MODEL`. One repetition.

Rule after the pilot, on the questions of hypothesis 2:

- `semantic_10` below 70%: read the wrong answers before going on. Something other than memory is hard.
- `semantic_30` above 95%: no room for a loss. One new pilot at level `harder` (more notes about relatives, two
  replaced versions). The level changes at most once.
- Otherwise the full run at this level.

If the second pilot is above 95% too, the full run is made all the same, because hypotheses 1, 3 and 4 need it. The
result for hypothesis 2 is then "no loss seen up to 30 notes on this task". Pilot answers never enter the full run.

## What the full run can detect

Simulated with the test above, one comparison at 5%; in brackets at 5%/4, the hardest step of Holm's method. In the last
column, three in ten questions of one wording move together.

| Hypothesis | True difference | 20% of answers change | 30% change | 30%, partly together |
|---|---|---|---|---|
| 1 and 4: 240 questions | 10 points | 91% (77%) | 79% (51%) | 53% (29%) |
| | 15 points | 100% (99%) | 100% (94%) | 89% (72%) |
| 2: about 160 questions | 10 points | 77% (49%) | 55% (30%) | 43% (22%) |
| | 15 points | 99% (93%) | 92% (76%) | 74% (55%) |
| 3: 80 questions | 15 points | 78% (51%) | 54% (26%) | 46% (21%) |
| | 20 points | 100% (95%) | 85% (61%) | 74% (47%) |

So the run sees 10 to 15 points for hypotheses 1 and 4, about 15 for 2, about 20 for 3. The number of questions for
hypothesis 2 depends on the embedding: in the rehearsal it was 156 of 240. A result that is not significant does not
show that thirty notes are harmless; the interval says how much harm is still possible.

## Changes before the first run

Written later on 26 December 2026, after a review of the design. Still no model has seen a question. The text above is
the first version and stays as it was. Where the two differ, this section counts.

**Questions without an answer.** Some gaps were not clean. "Call in the evening" hints at the phone when the preferred
channel is missing, a four-person tent bought for a trip at the size of the group, a kayak level at the main sport.
There "not known" and a guess can both be defended, and only the arms that show other topics could fall for it. No
question asks for such a gap any more (`HINTED` in `datagen/customer_memories.py`).

**Two corrections were ambiguous.** "Order that for coats" left open which size counts for jackets, and "the instructor"
did not say of what. Both sentences now name their subject.

**Reading an answer.** `regular (used to be wide)` counted as wrong, and `not known (a friend needs wide)` counted as the
value wide. Only arms that show old notes and relatives invite such remarks, so the error was not the same in all arms.
A remark after the value no longer counts. Neither do hyphens, digits for number words, the date of a note, or a missing
`1 =` in a reply of one line.

**Hypothesis 2** also uses the questions that no note answers: they need no note, so ten are always enough. The search
decides which questions belong to it before any of them is answered, but after the calls that name a topic. The twenty
extra notes may include the replaced version of a fact. That is part of the company.

**Hypothesis 4** compares with the best case of a lookup: every question belongs to exactly one topic, and its wording
almost names it. The test shows how much that is worth, not that topics win in general. The call that names the topic is
reported as a cost of `structured`.

**Unfinished runs.** The four tests are made once, when all answers are there. Until then the notebook shows counts for
the questions answered in every arm, and no p-value. If a prompt changes, answers to the old one do not count.

**What the run can detect, again.** The last column of the table above could not be reproduced: it changed with every
start of Python. It is now fixed, and a second program gives the same picture. The bracketed values are up to 6 points
too low for hypothesis 3, because the simulation draws fewer signs than the real test.

| Hypothesis | True difference | 20% of answers change | 30% change | 30%, partly together |
|---|---|---|---|---|
| 1 and 4: 240 questions | 10 points | 92% (76%) | 78% (51%) | 54% (28%) |
| | 15 points | 100% (100%) | 100% (94%) | 88% (70%) |
| 2: about 160 questions | 10 points | 77% (50%) | 55% (30%) | 43% (22%) |
| | 15 points | 99% (94%) | 92% (76%) | 76% (54%) |
| 3: 80 questions | 15 points | 78% (51%) | 54% (26%) | 46% (22%) |
| | 20 points | 100% (95%) | 85% (61%) | 73% (45%) |

In the rehearsal 163 of 240 questions now belong to hypothesis 2, 40 of them without an answer.
