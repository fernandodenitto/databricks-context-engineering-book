# Chapter 5: instructions and examples

> **Run on 26 and 27 December 2026** on Databricks Free Edition: the pilot (42 tickets) and the stage `parts` on the 26th, the
> optimizer and the full run (180 tickets) on the 27th. Answers and tables are in `results/`, the prompt that the optimizer
> wrote in `results/optimized-prompt.txt`.

| Arm, full run | Right, 120 borderline tickets | Right, 60 clear tickets | Prompt tokens per call | Answer tokens, borderline tickets |
|---|---|---|---|---|
| `hand` | 65.0% | 100% | 252 | 203 |
| `one_rule` | 100% | 100% | 286 | 96 |
| `three_typical` | 65.8% | 100% | 356 | 191 |
| `three_chosen` | 77.5% | 100% | 410 | 594 |
| `twelve` | 85.0% | 100% | 809 | 902 |
| `optimized` | 100% | 100% | 824 | 102 |

Of the four planned tests, two show a difference: `one_rule` and `optimized` each gain 35 points over `hand` (95% interval 20.8 to
49.2, corrected p 0.005). Not shown: that `three_chosen` beats `hand` (12.5 points, -4.2 to 29.2, corrected p 0.416) or
`three_typical` (11.7, -4.2 to 26.7, 0.416). No arm lost a clear ticket; with 60 tickets a loss of up to 6% still fits. `twelve` stays
15 points behind `one_rule` (-21.7 to -9.2).

We left the rule out of `hand` on purpose, and `one_rule` contains the list that computes the labels. Its 100% shows that the model
follows a sentence, not that rules beat examples in general. The optimizer did not know the list. It tried four orders in five
rewrites, and the 21 tickets of `check` picked the right one. This took 181 labels and 148,911 tokens.

In the stage `parts` (42 tickets, no test) the whole prompt had all 30 borderline tickets right. Without the rule it had 23. Without
any one of the other four parts it still had 30.

The scoring was checked after the run. All 1,080 replies were read again by a second program, and the labels were computed again
from the text: no difference. All 128 wrong replies were read. In 127 the model named the other topic of the ticket. The last one, in
`twelve`, reached the limit of 2,000 tokens without an answer. It counts as wrong and has the status `cut`. The
p-values come from 20,000 random draws. Over all 32,768 patterns of signs, the corrected p of the two gains is 0.008 in place of
0.005. No verdict changes.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect and how we will judge it, written before the first run |
| `05-instructions-and-examples.py` | Experiment of Chapter 5: six prompts, the same tickets |
| `05-optimize-prompt.py` | lets GEPA write the sixth prompt |
| `triage_prompts.py` | the prompts, and which examples they show |
| `prompt_parts.py` | cuts a prompt in parts and leaves out one at a time |
| `choose_examples.py` | chooses examples under a token budget |
| `triage_optimizer.py` | the function, the scorer and the brake for the optimizer |
| `triage_report.py` | tables: losses, price per point, pairs shown and not shown |
| `ch05_design.py` | token estimate and power, without a model |

The tickets come from `datagen/triage_tickets.py`. The notebooks read no table of the setup.

## Run it

1. Run `05-instructions-and-examples` with its defaults: the pilot. Read the advice it prints.
2. On a day with an untouched quota run `05-optimize-prompt`, once. It cannot continue a stopped run. If the daily
   limit comes first, it saves nothing: run it again the next day. The stopped run has used its tokens all the same,
   and prints how many. A second one fits into 1.5 million only if the first used less than about 200,000 and you leave
   out the stage `parts`.
3. Run `05-instructions-and-examples` with `stage` = `full`. When the daily limit stops it, run it again the next day.

4. An extra, after the pilot: `stage` = `parts` labels the pilot tickets with one prompt that holds everything written
   by hand, and with five versions that each miss one part. It tests nothing and points at the part that works.

Both need environment version 5. Answers go in `lab.text_answers`, one row per call.

## Token estimate

From `python chapters/05-instructions-and-examples/ch05_design.py`, with 200 tokens assumed per answer:

| Arm | One call | Pilot, 42 tickets | Full run, 180 tickets |
|---|---|---|---|
| `hand` | 450 | 18,732 | 81,000 |
| `one_rule` | 485 | 20,244 | 87,300 |
| `three_typical` | 554 | 23,100 | 99,720 |
| `three_chosen` | 596 | 24,864 | 107,280 |
| `twelve` | 967 | 40,446 | 174,060 |
| `optimized` | 1,229 | | 221,220 |
| **All** | | **127,386** | **770,580** |

Together 897,966 tokens. The stage `parts` adds 252 calls and about 145,000. The notebook stops before 1,100,000.

Measured: 1,076,776 tokens for the three stages, 801,777 of them in the full run, and 148,911 for the optimizer. The answers
of `three_chosen` and `twelve` were much longer than assumed.

The optimizer has its own limit. It labels 180 to 206 tickets, at 450 to 1,200 tokens each: 80,000 to 250,000. It
rewrites the prompt at most 27 times. A request for a rewrite has 750 to 1,700 tokens, and the reply at most 6,000. With
3,000 per reply that is at most 130,000. Both are counted. No new round starts after 300,000 tokens, and no call is sent that
could pass 390,000. In all: about 1.3 million, and never more than 1.49 million if the optimizer runs once.

The prompt sizes come from characters, 4.4 per token, measured on these prompts with the public tokenizer
`o200k_base`; the model may count a little differently. The 80 tokens for the message format, the 200 for the answer
and the length of the optimized prompt are assumptions. The prompt of the optimizer has 2,939 characters, not 4,000.

## Limits

- One model, invented tickets, one house rule, one answer per ticket. The tickets are made from a limited set of sentences.
- Every arm has 100% on clear tickets. They can show a loss and no gain.
- With the prompts `hand`, `three_typical` and `three_chosen`, all 110 wrong labels are defensible: the prompt does not contain what decides
  them. "Right" means right by the house rule.
- We made the gap that the additions close. How large such gaps are in a real shop is another question.
- The order of the examples is fixed by a seed. Another order may give another result, and nothing here tests it.
- One run of GEPA with a small budget. A second run would give another prompt. The house rule puts urgent things first, and
  every order that GEPA tried put sizes and questions last. A rule without such a sense could be harder to find.
