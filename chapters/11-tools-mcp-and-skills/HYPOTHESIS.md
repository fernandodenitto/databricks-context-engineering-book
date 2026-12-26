# Experiment of Chapter 11: written before the first run

Written on 26 December 2026, before any model had seen a request of this experiment. Changed once since then, also
before the first run: see the last section.

## Question

An agent calls the wrong tool. Is the list too long, or do the tools sound alike?

A small probe came first: 10 questions, 3 tools, asked twice. Vague names with vague texts gave 6 of 20 right
choices with one model and 12 of 20 with another; good names with good texts gave 20 of 20 with both. The probe
had three tools, so it says nothing about length. It also never tested good texts under vague names, and neither does
this experiment.

## Task

One call is one request with a list of tools. Only the first tool call counts, so the tools have no functions.
There are 20 target tools in five families of four siblings, and 40 tools of other departments that no request
needs. Siblings take the same argument, so the argument does not give the answer away.

**The right tool.** Each request asks for one fact. The right tool is the one whose clear description says that
it returns this fact. A test checks that only one of the sixty does. In the overlapping texts each tool keeps
one short hint of its own, which no sibling has, and the right tool is the one whose hint covers the fact. A test
checks that no request uses the word of a sibling's hint.

There are 140 requests, 7 per target tool, written by hand: 1 for the pilot, 6 for the full run.

**What "overlap" means here.** Names and texts change together, and a text that overlaps also says less: one hint in
place of three facts and a border. Every such text also promises "other details". So a sibling is a weaker choice, not
an absurd one, and some loss is to be expected. The experiment measures how large it is, with tools whose functions
would return different facts. It cannot say how much comes from the likeness and how much from the missing facts, or
how much from the names and how much from the texts.

## Arms

| Arm | Tools in the list | Names | Texts |
|---|---|---|---|
| `clear_5` | the family of the right tool and 1 other | distinct | clear |
| `clear_20` | all targets | distinct | clear |
| `clear_60` | all targets and 40 others | distinct | clear |
| `overlap_20` | as `clear_20` | similar | overlapping |
| `few_clear` | the 5 that an embedding search returns from all 60 | distinct | clear |

- The three siblings of the right tool are in every list, except where a search made it. So a longer list adds only
  unrelated tools: that is length alone. A long list in real life also brings near neighbors, so this is its mildest form.
- Overlapping texts are as long as clear ones (within 15%), so overlap does not change the tokens.
- The order is shuffled per request. Two tools keep their order in every arm that has both.
- The 40 other tools keep their clear texts in all arms.
- The requests ask for facts that the clear texts name, often with the same words. That helps the clear arms and the
  search. It is what clear texts are for, but real users know the texts less well than we do.

**If sixty tools are refused.** The documentation allows 32 functions per request. The notebook tries once. If the
platform refuses, `clear_30` (all targets and 10 others) replaces `clear_60` everywhere below. The search still runs
over all 60, so it then has the harder task. If sixty tools are accepted but cost less than 1.2 times the tokens of
twenty, the platform drops some. Then `clear_30` takes the place too, and the pilot is completed with it.

## Hypotheses

1. Overlap: `overlap_20` has fewer right choices than `clear_20`.
2. Overlap costs more than length, in the amounts of this experiment: the loss from `clear_20` to `overlap_20` is
   larger than the loss from `clear_5` to `clear_60`.
3. A search does not cost accuracy: `few_clear` against `clear_60`. We expect less than the smallest difference that
   matters, in either direction.

## Smallest difference that matters

15 points. Below that, we would choose by tokens.

## Outcome

Share of requests whose first tool call names the right tool. Several calls in one reply: the first counts. No call,
an unknown name and a reply cut at its limit (1,500 tokens) all count as wrong, and are reported apart.

Also reported, without a test: which wrong tool (sibling or other), the losses from `clear_5` and `clear_20` to
`clear_60`, how often the search shows the right tool, whether the argument is right, prompt tokens.

## Tests

Three comparisons, one per hypothesis, corrected with Holm's method: a sign-flip test on whole tools, because the
six requests of one tool are not independent. The second test compares, per request, the two losses.

Hypothesis 3 claims a small difference. A large p-value does not prove it. It holds only if the whole interval lies
within 15 points of zero.

## Sizes

- **Pilot:** 20 requests, all five arms, 100 calls. It tests nothing.
- **Full run:** 120 other requests, all five arms, 600 calls. One model, `config.MODEL`, one repetition, temperature
  0.7 as everywhere in the book.

Rule after the pilot:

- `clear_5` below 80%: our texts or requests are unclear. Rewrite them once and repeat the pilot.
- No error in any arm: no full run. The result is "no wrong choice in 20 requests per arm", with its interval.
- Otherwise the full run.

Pilot answers never enter the full run. The full run asks one request of every tool before the second of any, and all
arms of a request together. If the token budget ends early, for example after a second pilot, the last requests are
missing in every arm, and we say how many.

## What the full run can detect

Simulated with the test above, one comparison at 5%; in brackets at 5%/3, the hardest step of Holm's method.

| True difference | Two arms, 25% of requests change | The same, requests of a tool partly move together | Two losses (25% and 10% change) | The same, moving together |
|---|---|---|---|---|
| 10 points | 48% (29%) | 31% (16%) | 38% (21%) | 23% (12%) |
| 15 points | 86% (72%) | 66% (48%) | 75% (55%) | 51% (32%) |
| 20 points | 99% (98%) | 94% (83%) | 96% (86%) | 79% (60%) |
| 25 points | 100% (100%) | 100% (100%) | 100% (99%) | 96% (87%) |

So the run sees 20 points well, and 15 points in about three of four cases, less often if the requests of a tool move
together. It can still miss a difference that matters. A result without a difference must be read with its interval.

Hypothesis 3 needs the whole interval within 15 points. How often that happens, by the true difference:

| Requests that change | True difference 0 | 5 points | 10 points |
|---|---|---|---|
| 10% | 98% | 88% | 43% |
| 10%, moving together | 84% | 65% | 30% |
| 20% | 87% | 65% | 28% |
| 20%, moving together | 54% | 41% | 16% |

If the search misses the right tool for one request in ten, hypothesis 3 will most likely stay open.

## Changes before the first run

**26 December 2026.** An independent check of the design. No model had been called.

- Nine arms became five. `names_20`, `texts_20`, `overlap_5` and `few_overlap` had no test and took almost 30% of the
  tokens. The full run has 120 requests in place of 80. At 15 points the chance to find a difference rises from 54-70%
  to 66-86% for two arms, and from about 52% to 75% for the two losses. Whether names or texts matter more stays open.
- Two requests ("Has it been shipped?", "Does it show as delivered?") were replaced. In the overlapping texts they fitted
  the sibling that promises "shipping" as well as the right tool. Forty new requests were added, and a test for this rule.
- The full run goes through the tools in turns, so an early end leaves about the same number of requests per tool.
- If the platform drops tools from the list of sixty, the notebook now changes to `clear_30`. Before, it only warned.
- The text now says what "overlap" changes, and how likely hypothesis 3 is to be settled.
