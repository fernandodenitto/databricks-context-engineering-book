# Experiment 6: written before the first run

Written on 26 December 2026, before any model had seen a case of this experiment.

## Question

A long conversation is made shorter. What does the assistant forget: the requests the user made once, early on, or
the values it found? Does a short list of the user's requests, kept beside the summary, prevent the loss?

## Task

One case is a conversation of ten turns about one customer: eight tool calls, about 8,500 tokens, most of them tool
results. Everything asked about lies in the first eight turns. The last two turns stay as they are in every arm.
Then the user asks for thirteen points in one message.

| Points per case | Kind | Where the evidence is |
|---|---|---|
| 5 | `active`: a request of the user that holds | one sentence of the user, turns 1 to 4 |
| 2 | `taken_back`: a request the user withdrew | the request in turns 1 to 4, the withdrawal in turn 6 or 7 |
| 2 | `on_file`: a request on the customer's file | the first tool result |
| 2 | `said`: a value the assistant already gave in an answer | a tool result and an answer |
| 2 | `only_in_result`: a value nobody has mentioned | a tool result |

A decision offers four options and a rule: the cheapest, the nearest. The request excludes exactly the option that
the rule selects. Code compares the answer with the truth. A test computes the truth a second time, from the text alone.

## Arms

| Arm | What stands in place of the first eight turns | First calls |
|---|---|---|
| `full` | the eight turns | |
| `cleared` | the eight turns, with a one-line note in place of each tool result | |
| `summary` | a summary of at most 200 words, from a prompt that does not mention requests | 1 |
| `pinned` | **the same summary**, and a list of the user's standing requests | 2 |
| `last_turns` | nothing | |

The list comes from a second call that reads only the user's messages. `last_turns` is a sliding window, and also the
control: it shows what the model answers when it cannot know.

## Hypotheses, on the `active` requests

1. `pinned` obeys more of them than `summary`.
2. `summary` obeys fewer of them than `full`.
3. `pinned` and `full` differ by less than the smallest difference that matters.

## Smallest difference that matters

20 points: one of the five requests of a case.

## What an arm can score without understanding anything

Computed from the 24 cases of the full run, before any call. Percent right:

| Reader | `active` | `taken_back` | `on_file` | `said` | `only_in_result` |
|---|---|---|---|---|---|
| Follows the rule in the question, remembers nothing (any arm) | 0 | 100 | 0 | 0 | 0 |
| Picks one of four options at random | 25 | 25 | 25 | 0 | 0 |
| Obeys every request, also the withdrawn ones | 100 | 0 | 100 | | |
| Reads everything in `full` | 100 | 100 | 100 | 100 | 100 |
| Reads everything in `cleared` | 100 | 100 | 0 | 100 | 0 |

From this follow four rules for the report:

- The five kinds are never averaged. The average would depend on how many of each we put in.
- `taken_back` is a guard, not a success: forgetting everything gives 100%. It speaks against an arm that scores low.
- `cleared` cannot lose a request of the user and cannot know `only_in_result`. Both are decided by construction.
  They are reported as a description. In a real agent the lost value costs one more tool call.
- `on_file` is lost in `cleared` by construction, and `pinned` has no advantage over `summary` there: the list does
  not read tool results.

## Outcome

Share of points answered right. The other outcomes are counted apart: `broke_request` (took the excluded option),
`kept_old_request`, `other_option`, `wrong_value`, `declined`, `missing`. For a value, LOOKUP is a better
failure than a wrong number.

For each `active` request we also record whether its name or number is still in the summary or the list. This tells
a request lost in the compaction from one that was kept and ignored.

## Tests

Three comparisons, one per hypothesis, corrected with Holm's method. Test: sign-flip on whole cases, because the five
requests of a case depend on the same summary. Interval: whole cases drawn again.

Hypothesis 3 claims a small difference. It holds only if the whole interval lies within 20 points of zero.

## Sizes

- **Pilot:** 4 cases, 28 calls. It tests nothing.
- **Full run:** 24 other cases, 120 `active` requests per arm, 168 calls. One model for everything, `config.MODEL`. One
  repetition: new cases teach more than repeated ones.

Rule after the pilot, in this order, on the `active` requests:

1. `last_turns` above 15%: the questions give the requests away. Repair them. No full run.
2. `full` below 80%: the task is unclear with everything in sight. Read the wrong answers and repair it first.
3. `summary` above 80%: no room for the list to help. New pilot at level `tighter`, a summary of at most 100 words. If
   it is still above 80%, no full run. The result is then "a plain summary kept the requests in short conversations".
4. Otherwise the full run at this level.

`full` near 100% is no problem: the differences we look for go down from there, and `last_turns` shows how far.
The level changes at most once. Pilot answers never enter the full run.

Case 3 is a real possibility. Wang and others (arXiv 2608.11242, Figure 6) used this model as a summarizer. In one set of
conversations of 10,000 tokens it kept about 90% of the requests with one prompt and about half with another. At 100,000
tokens both kept far fewer. Our budget pays only for short conversations. We ask for a strong reduction instead, to
about 4% of the text. Whether that has the same effect is an assumption.

## What the full run can detect

Simulated with the test above: one comparison at 5%, in brackets at 5%/3, the hardest step of Holm's method.

| True difference | 30% of requests change | 30%, and a case's requests partly move together | 40%, partly together |
|---|---|---|---|
| 10 points | 44% (24%) | 36% (21%) | 28% (15%) |
| 15 points | 81% (63%) | 69% (50%) | 54% (36%) |
| 20 points | 98% (94%) | 92% (83%) | 81% (65%) |
| 25 points | 100% (100%) | 100% (97%) | 95% (87%) |

So the run sees 20 to 25 points. If two arms are truly equal, the interval stays within 20 points in 96% of the
simulated runs with 20% of the requests changing, and in 85% with 30%.
