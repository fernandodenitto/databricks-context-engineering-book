# Experiment of Chapter 5: written before the first run

Written on 26 December 2026, before any model had seen a ticket of this experiment.

## Question

A hand-written prompt gets some tickets wrong. What repairs it: one sentence, three examples, twelve examples,
or a prompt written by an optimizer? Does the repair break what worked? Is there a gain where the first prompt
is already good?

## Task

One call labels one support ticket with one of six labels. The generator (`datagen/triage_tickets.py`) computes the
label, so no person and no model judges an answer.

- **Clear** tickets have one topic. We expect little room there.
- **Borderline** tickets have two topics about two products. A house rule, an ordered list of the six labels, says
  which topic wins. The winning topic is told first in half of them, so "take the first topic" gets 50%.

The first prompt asks for one label and does not say what to do with two topics. We made that gap on purpose. That
`hand` fails there will be no discovery. `one_rule` hands over the very list that computes the labels, so a high score
there shows only that the model follows a sentence. The experiment asks how well five additions pass on a rule that the
model cannot know, and at what price.

## Arms

All arms start with the same instructions. `ch05_design.py` estimates the tokens.

| Arm | Addition | Tokens per call, with 200 for the answer |
|---|---|---|
| `hand` | none | 450 |
| `one_rule` | one sentence with the order of the labels | 485 |
| `three_typical` | three examples with one topic each | 554 |
| `three_chosen` | three examples with two topics each, same three labels | 596 |
| `twelve` | twelve examples, two per label, nine of them with two topics | 967 |
| `optimized` | what GEPA writes from `hand` and 63 labelled tickets | 1,229, if it is 4,000 characters long |

There are 15 pairs of topics. The examples show 3 of them in `three_chosen` and 9 in `twelve`. The nine are enough
to work out the whole order. The three share no topic, so nobody can work out the other twelve from them: a prompt that
learns exactly what `three_chosen` shows gains 10 points over "take the first topic", 12 tickets of 120, and the
test cannot see that. The rule names all six labels.

## Hypotheses

1. **Room.** On borderline tickets `one_rule`, `three_chosen` and `optimized` each label more tickets right than `hand`.
2. **Choice.** On borderline tickets `three_chosen` does better than `three_typical`.
3. **No room, no harm.** On clear tickets no addition loses more than 10 points against `hand`.
4. **Length.** `twelve` is not better than `one_rule` by the smallest difference that matters, although it costs
   about 480 tokens more in each call.

Hypothesis 1 is wrong for an arm that does not pass the test. Hypothesis 2 is wrong if typical examples do as well. For 3 and
4 a large p-value proves nothing: 3 holds only if the largest loss that fits the count is below 10%, 4 only if
the whole interval of `twelve` minus `one_rule` lies below 20 points.

For `three_chosen`, hypotheses 1 and 2 are bold: they hold only if the examples teach more than the three pairs they
show. If they fail, it does not follow that examples are useless; the table of shown and not shown pairs says more.
If `one_rule` is right nearly always, `twelve` has no room above it, and hypothesis 4 says little.

## Smallest difference that matters

20 points on borderline tickets. If a quarter of the tickets of a shop had two topics, 20 points there would be one
ticket in twenty on the wrong desk. On clear tickets we accept a loss of up to 10 points and no more.

## Outcome

Right if the reply names the true label and no other label. A reply with two labels or none is wrong and counted as
`missing`. Also reported without a test: accuracy on pairs of topics that the examples show and do not show, prompt and
answer tokens, points gained per 100 tokens.

## Tests

Four comparisons on borderline tickets, corrected with Holm's method: `hand` with `one_rule`, `three_chosen` and
`optimized`, and `three_typical` with `three_chosen`. The unit is the pair of topics, not the ticket, because a prompt
tends to get a pair right or wrong as a whole: a sign-flip test over the 15 pairs, and an interval that draws pairs. A
difference counts if the corrected p-value is below 0.05 and the interval leaves out zero.

## Sizes

- **Pilot:** 42 development tickets, 30 borderline and 12 clear, five arms, 210 calls. It tests nothing.
- **Optimizer:** 42 other development tickets to read mistakes from, 21 to choose the best rewrite. No new
  round after 180 labelled answers, so at most 206, and at most 27 rewrites. We run it once and take the first prompt
  it saves, good or bad. If it finds nothing better, that is the first draft, and the arm `optimized` repeats `hand`.
  A run that an error or a limit stops saves nothing and is started again, whatever it had found.
- **Full run:** 180 held-out tickets, 120 borderline (8 per pair) and 60 clear (10 per label), six arms, 1,080 calls.
  They share the rule with the development tickets and no sentence about a topic. One model, `config.MODEL`, one repetition.

- **Parts, an extra:** the pilot tickets with a prompt that holds the instructions, the rule and the three chosen
  examples, and with five versions that each miss one part. 252 calls. It tests nothing. The rule and the examples say
  partly the same, so each may look useless while the other is there.

Rules after the pilot:

- `hand` below 90% on clear tickets: the descriptions of the labels are unclear. Repair them and pilot again, once.
- `hand` above 80% on borderline tickets: the model guesses our order. No room. Pilot with `order` = `reversed`, once. If
  that has no room either, there is no full run, and the result is "no room".
- Otherwise run the optimizer, then the full run.

Pilot answers never enter the full run. The tests of the full run are read once, when all 1,080 answers are there.

## What the full run can detect

Simulated with the test above on 120 borderline tickets, one comparison at 5%; in brackets at 5%/4, the hardest step of
Holm's method. "Together" is the share of a pair's tickets that change as one.

| True difference | 30% of tickets change | 30%, 30% together | 45%, 30% together | 45%, 60% together |
|---|---|---|---|---|
| 15 points | 76% (49%) | 59% (34%) | 40% (20%) | 21% (8%) |
| 20 points | 96% (85%) | 86% (65%) | 66% (40%) | 36% (18%) |
| 25 points | 100% (99%) | 98% (91%) | 85% (64%) | 54% (30%) |
| 30 points | 100% (100%) | 100% (100%) | 96% (84%) | 74% (49%) |

So the run sees 25 points or more reliably if the tickets of a pair do not move together too much. It can miss 20.
With 60 clear tickets, no ticket lost still fits a loss of up to 6%, and two lost tickets already fit 11%.

## Changes before the first run

**26 December 2026.** An independent check of the design. No model had been called. Arms, tickets, tests and sizes
stayed as they were.

- The calls that rewrite the prompt now go through our own code, to the same model. Before, GEPA made them: nobody
  counted their tokens, and when they failed, GEPA went on and would have returned the first draft as its result. Now
  any failed call makes the run invalid. A rewrite may have 6,000 tokens. The optimizer starts no new round after
  300,000 tokens and sends no call that could pass 390,000, so the experiment stays below 1.5 million.
- A reply such as "1. sizing 2. wrong_item", on two lines, was read as `sizing`. It names two labels and is now `missing`,
  as the section "Outcome" says.
- After a repair of the first prompt, the second pilot would have been averaged with the first. Now only answers to the
  current prompts count.
- "At most 180 labelled answers" was wrong: GEPA looks at the limit only before a round.
- One cell of the last table was copied from another row: 98% is now 100%.
- The text now says what `one_rule` shows by construction, how much `three_chosen` can gain from the pairs it shows, and
  when hypothesis 4 says little.
