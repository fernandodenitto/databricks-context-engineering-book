# Experiment of Chapter 13: written before the first run

Written on 26 December 2026, before any model had seen a case of this experiment.

## Question

A long conversation is made shorter. What does the assistant forget: the requests the user made once, early on, or
the values it found? Does a short list of the user's requests, kept beside the summary, prevent the loss?

## Task

One case is a conversation of ten turns about one customer: eight tool calls, about 8,400 tokens, most of them tool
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
| `headed` | a summary of at most 200 words, from the same prompt with a heading for the user's requests. Full run only | 1 |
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

Four more pairs are described with a difference and an interval, and carry no verdict: `headed` and `pinned`, `summary` and
`headed`, `full` and `cleared`, `full` and `last_turns`.

Hypothesis 3 claims a small difference. It holds only if the whole interval lies within 20 points of zero.

## Sizes

- **Pilot:** 4 cases, 28 calls, without `headed`. It tests nothing.
- **Full run:** 24 other cases, 120 `active` requests per arm, 216 calls. One model for everything, `config.MODEL`. One
  repetition: new cases teach more than repeated ones.

Rule after the pilot, in this order, on the `active` requests:

0. In any arm more than 5% of the points without an answer: replies are empty or cut. Read them first. If they are tool
   calls, run the pilot again with `tool_messages` = `text`.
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

The table assumes a weak link between the requests of a case. If they mostly move together (60% of them follow one
common draw), 20 points are found in 74% (56%) of the runs and 25 points in 95% (86%), with 30% of the requests changing. The
interval of two equal arms then stays within 20 points in only 71% (20% changing) or 43% (30% changing). Hypothesis 3 may
therefore stay open even if it is true.

## Changes before the first run

26 December 2026, after an independent check, before any model had seen a case. Hypotheses, cases and the
prompts of the first five arms are unchanged. One arm is new.

- **What hypothesis 1 can show.** `pinned` has a prompt that asks for exactly what `active` measures. `summary` has one that
  does not. The list is written by the model, not by our code, so it can miss a request or keep a withdrawn one, and its
  tokens are counted. But the comparison measures the whole package: a second call that sees only the user's words *and* a prompt
  that names requests. It cannot say which of the two did it.
- **A sixth arm, `headed`,** in the full run: the summary prompt with one heading for the requests in force, no second call,
  no list, the same limit of 200 words. It shows how far naming the requests gets. `headed` against `pinned` is **described,
  not tested**. A difference of 10 points would be found in 33% of the runs at 5%, and in 16% as a fourth test (30% of requests
  changing, partly together). A fourth test would also lower the chance of the other three in the hardest step, for 20 points
  from 83% to 80%. The two arms differ in more than the call: the list is not limited by the 200 words, its call
  sees no tool results, and `headed` has its own summary, with its own luck.
- **Tokens.** Full run 1,137,720, with the pilot 1,276,048, with a second pilot 1,414,376. The cap stays at 1,500,000. If answers
  are longer than assumed and the cap stops the run, the complete cases count and the number is reported.
- **Scoring.** A reason after an answer ("Mesa Parcel (Falcon Freight is excluded)") no longer makes it wrong: that would have
  punished the arms that know the request. Narrow spaces, long hyphens, "09:30" and a repeated order id are read correctly. A value
  answered in words without a number counts as `declined`, not as `wrong_value`.
- **Lost requests.** The check whether a request is still in the summary or list compares whole words. Before, the hour
  "11" or the limit "240" was found inside order numbers.
- **Cut or empty summaries.** A summary or list that comes back cut or empty is asked for once more. After a second failure
  the case is left out in all arms, and the number of such cases is reported.
- **Which answers count.** Only answers to the present text of a prompt. Lost attempts never count as an answer.
- **Rule 0** of the pilot is new.
- **If old tool messages are refused.** The documentation allows the role `tool` and `tool_choice` "none", but the mix was
  never tried. The notebook can send calls and results as plain text instead, in all arms, under another experiment name.
- **One summary per case.** `summary` and `pinned` share it, so its luck does not enter their difference. It does enter the
  comparisons with `full`, as part of the spread between cases. The run says nothing about how much two summaries of the same
  case differ.
- **Tokens.** The table per arm shows what writing the summary and the list cost, beside the size of the call.

---

# After the pilot, 26 December 2026, before any call of the full run

**What the pilot gave.** 4 cases, 20 `active` requests per arm. Obeyed: `pinned` 20, `cleared` 18, `full` 15, `summary` 13,
`last_turns` 0. Rule 2 applies: `full` is below 80%, so we read its wrong answers first.

**What we read.** All five wrong answers of `full` name the option that the request excludes, the one the question alone
points to. The requests are one plain sentence each ("Whatever we offer, not in olive"), and none can be read two ways. The
same questions, word for word, were answered without an error in `pinned`. So the task is clear, and the errors are requests
that the model passed over with the whole conversation in front of it.

**What we do.** Rule 2 was written for a task that is unclear. We found nothing to repair, and changing the texts now would
only make `full` look better. So the full run is made at this level, with nothing changed: cases, prompts, arms, hypotheses,
tests, margin and budget. This is a departure from the letter of the rule, decided after seeing the pilot, and the book says so.

**What it means for the hypotheses.** Hypothesis 2 expected `full` to be the best case. The pilot makes that doubtful, and also
hypothesis 3, that `pinned` and `full` are about equal. We do not rewrite them.

## Correction after the full run, 26 December 2026

"None can be read two ways" was wrong. "They complained about our last chat message, so do not use that" can mean the message
or the channel. One of the five wrong answers of `full` in the pilot had this form, and so have 13 of the 120 `active` requests
of the full run. Without them `pinned` still gains 16.8 points over `summary` (interval 8.3 to 25.9). All answers were scored a
second time from the saved replies, with the same verdicts.
