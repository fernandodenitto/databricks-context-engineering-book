# Experiment 4: written before the first run

Written on 26 December 2026, before any model had seen a request of this experiment.

## Question

An agent calls the wrong tool. Is the list too long, or do the tools sound alike?

A small probe came first: 10 questions, 3 tools, asked twice. Vague names with vague texts gave 6 of 20 right
choices with one model and 12 of 20 with another; good names with good texts gave 20 of 20 with both. The probe
had three tools, so it says nothing about length. It also never tested good texts under vague names.

## Task

One call is one request with a list of tools. Only the first tool call counts, so the tools have no functions.
There are 20 target tools in five families of four siblings, and 40 tools of other departments that no request
needs. Siblings take the same argument, so the argument does not give the answer away.

**The right tool.** Each request asks for one fact. The right tool is the one whose clear description says that
it returns this fact. A test checks that only one of the sixty does. In the overlapping texts each tool keeps
one short hint of its own, which no sibling has, so the request still has one right tool.

There are 100 requests, 5 per target tool, written by hand: 1 for the pilot, 4 for the full run.

## Arms

| Arm | Tools in the list | Names | Texts |
|---|---|---|---|
| `clear_5` | the family of the right tool and 1 other | distinct | clear |
| `clear_20` | all targets | distinct | clear |
| `clear_60` | all targets and 40 others | distinct | clear |
| `overlap_5` | as `clear_5` | similar | overlapping |
| `overlap_20` | as `clear_20` | similar | overlapping |
| `names_20` | as `clear_20` | similar | clear |
| `texts_20` | as `clear_20` | distinct | overlapping |
| `few_clear` | the 5 that an embedding search returns from all 60 | distinct | clear |
| `few_overlap` | the same search | similar | overlapping |

- The three siblings of the right tool are in every list, except where a search made it. So a longer list adds only
  unrelated tools: that is length alone.
- Overlapping texts are as long as clear ones (within 15%), so overlap does not change the tokens.
- The order is shuffled per request. Two tools keep their order in every arm that has both.
- The 40 other tools keep their clear texts in all arms.

**If sixty tools are refused.** The documentation allows 32 functions per request. The notebook tries once. If the
platform refuses, `clear_30` (all targets and 10 others) replaces `clear_60` everywhere below. The search still runs
over all 60. If sixty tools are accepted but cost hardly more tokens than twenty, the platform may drop some, and
the arm is not used.

## Hypotheses

1. Overlap: `overlap_20` has fewer right choices than `clear_20`.
2. Overlap costs more than length: the loss from `clear_20` to `overlap_20` is larger than the loss from `clear_5`
   to `clear_60`.
3. A search does not cost accuracy: `few_clear` against `clear_60`. We expect less than the smallest difference that
   matters, in either direction.

## Smallest difference that matters

15 points. Below that, we would choose by tokens.

## Outcome

Share of requests whose first tool call names the right tool. Several calls in one reply: the first counts. No call,
an unknown name and a reply cut at its limit (1,500 tokens) all count as wrong, and are reported apart.

Also reported, without a test: which wrong tool (sibling or other), the names and texts arms, `overlap_5`,
`few_overlap`, how often a search shows the right tool, whether the argument is right, prompt tokens.

## Tests

Three comparisons, one per hypothesis, corrected with Holm's method: a sign-flip test on whole tools, because the
four requests of one tool are not independent. The second test compares, per request, the two losses.

Hypothesis 3 claims a small difference. A large p-value does not prove it. It holds only if the whole interval lies
within 15 points of zero.

## Sizes

- **Pilot:** 20 requests, the five arms of the three tests, 100 calls. It tests nothing.
- **Full run:** 80 other requests, all arms, 720 calls. One model, `config.MODEL`, one repetition.

Rule after the pilot:

- `clear_5` below 80%: our texts or requests are unclear. Rewrite them once and repeat the pilot.
- No error in any arm: no full run. The result is "no wrong choice in 20 requests per arm", with its interval.
- Otherwise the full run.

Pilot answers never enter the full run. In the full run the five arms of the tests go first. If the token budget ends
early, the describing arms are the ones that stay incomplete, and we say so.

## What the full run can detect

Simulated with the test above, one comparison at 5%; in brackets at 5%/3, the hardest step of Holm's method.

| True difference | Two arms, 25% of requests change | The same, requests of a tool partly move together | Two losses (25% and 10% change) |
|---|---|---|---|
| 10 points | 32% (16%) | 25% (11%) | 27% (13%) |
| 15 points | 70% (48%) | 54% (34%) | 57% (35%) |
| 20 points | 95% (84%) | 82% (66%) | 81% (66%) |
| 25 points | 100% (100%) | 100% (99%) | 98% (92%) |

So the run sees 20 to 25 points well, and 15 points about every second time. It can miss a difference that matters.
A result without a difference must be read with its interval.
