# Chapter 5: instructions and examples

> **Not yet run.** The code passes its tests with a fake model. No result exists yet.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect and how we will judge it, written before the first run |
| `05-instructions-and-examples.py` | Experiment 8: six prompts, the same tickets |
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
   limit comes first, it saves nothing: run it again the next day.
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

Together 897,966 tokens. The stage `parts` adds 252 calls and about 145,000. The notebook stops before 1,100,000. The optimizer may use 300,000 more for its answers. We
expect about 180 calls of 450 to 1,200 tokens, so 80,000 to 220,000. The calls of the model that rewrites the prompt are
not counted by our code: a few, of some thousand tokens each. In all: about 1.2 million, at most 1.4 million and
the rewriting calls.

The prompt sizes come from characters, 4.4 per token, measured on these prompts with the public tokenizer
`o200k_base`; the model may count a little differently. The 80 tokens for the message format, the 200 for the answer
and the length of the optimized prompt are assumptions. The pilot measures the first two.

## Limits

- One model, invented tickets, one house rule. The tickets are made from a limited set of sentences.
- We made the gap that the additions close. How large such gaps are in a real shop is another question.
- The order of the examples is fixed by a seed. Another order may give another result, and nothing here tests it.
- One run of GEPA with a small budget. A second run would give another prompt.
