# Chapter 16: cost, caching and the capstone

> **Run on 27 December 2026** on Databricks Free Edition: `rehearsal`, `final` and `ablations`. Answers and tables are in `results/`.
> `one_day` has not run. `results/answers.csv` holds the truths of the final questions: do not open it before your own final run.

| Right answers | Questions | `baseline` | `improved` |
|---|---|---|---|
| Data | 24 | 7 | 20 |
| Policy | 16 | 13 | 14 |
| Both | 12 | 4 | 9 |
| Without an answer | 12 | 10 | 10 |
| **All** | **64** | **34** | **53** |
| Tokens per question, in and out | | 2,976 and 407 | 4,196 and 397 |
| Cents per right answer | | 0.130 | 0.105 |

The one planned test counts: `improved` gains 29.7 points (95% interval 14.1 to 45.2, p 0.0001). Only `improved` was right on 21
questions, only `baseline` on 2. On policy questions and on questions without an answer the baseline was already good.

Everything below is described, not tested:

- **A saving is not shown.** Cents per right answer of `improved` divided by those of `baseline`: 0.81 (0.54 to 1.16).
- Without the four questions that the outdated policy answers wrongly: +28.3 points (12.1 to 44.4).
- `without_facts` had 10 of 36 right. `improved` is 52.8 points higher on the same questions (30.6 to 75.0), 19 questions against 0.
- `without_rules` had 19 of 24 right, as many as `improved` (0.0, -17.4 to 16.7), 2 questions against 2. No effect was shown on these
  24 questions. That does not prove that the rules are useless.
- `improved` gave up on 3 questions that have an answer, `baseline` on 1.

The scoring was checked after the run. All 188 answers were scored again with separate code, all 36 truths from SQL were computed again
from the generator, and all 72 wrong answers were read. No correction. The prompt hashes of all 188 answers match the prompts in this folder.

16 replies were empty, with neither text nor a request for a tool: 5 in `baseline`, 7 in `without_facts`, 4 in `without_rules`, none in
`improved`. We do not know the cause. By the rules they are wrong. If all five of `baseline` had been right, the difference would
be 21.9 points (4.4 to 39.4), and the test would still count.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect, the one test, what the run can detect: written before the first run |
| `choices.json` | what the improved agent gets, the experiment behind each choice, the rule that closes it |
| `capstone_arms.py` | the baseline of Chapter 2, the improved agent, two ablations |
| `final_set.py` | the 64 final questions, the rule for right and wrong, and 4 questions for the rehearsal |
| `bill.py` | dollars from token counts, with a dated price list; when a compaction pays |
| `where_the_bill_shows.sql` | two queries on the system tables of Unity Gateway |
| `prefix_cases.py` | how much of a request a cache could reuse after nine kinds of change |
| `ch16_design.py` | tokens per arm and the power of the test; needs no model |
| `ch16_analysis.py` | right answers, dollars per right answer, intervals |
| `16-cost-caching-and-capstone.py` | the notebook |
| `../../shared/ctxlab/final_run.py` | runs whole agents, saves every answer with cached and reasoning tokens, resumes |

## Run it

1. `setup/00-setup` first. The notebook reads its schemas `bare`, `documented`, `shop` and `knowledge`, and writes to `lab`.
2. `stage` = `offline`: prints the choices and builds the agents.
3. `stage` = `rehearsal`: four other questions. Look at the answers, not at the score.
4. No entry is open. If you have repeated the experiments of Chapters 5, 6 and 9, apply the rule of each entry to your own results before the
   first final answer.
5. `stage` = `final`, again the next day if the daily limit stops it, then `ablations`. Or `one_day` alone: the notebook refuses to
   run both, and it refuses to go on if a choice or a prompt has changed since the first answer.

Do not read `final_set.py` before the entries are as you want them.

## Token estimate

From `python chapters/16-cost-caching-and-capstone/ch16_design.py`, with the candidates now in the file. Characters divided by
four. Assumed: one to three tool calls per question, 250 tokens per request and 350 per answer, reasoning included.

| Stage | Arm | Answers | In | Out | Per answer |
|---|---|---|---|---|---|
| `final` | `baseline` | 64 | 182,453 | 53,400 | 3,685 |
| | `improved` | 64 | 294,741 | 53,400 | 5,440 |
| `ablations` | `without_facts` | 36 | 129,205 | 33,600 | 4,522 |
| | `without_rules` | 24 | 132,489 | 23,400 | 6,495 |
| **both stages** | | **188** | **738,888** | **163,800** | |
| `one_day` | both | 64 | 238,890 | 53,400 | 4,567 |

Measured: 510,488 tokens for `final`, 274,865 for `ablations`, 18,250 for `rehearsal`, all on one day.

The estimate is about 903,000 tokens for both stages. `final` and `ablations` share a limit of 1,200,000. A model that repairs its queries more often
costs more; then the ablations stop early, never the main comparison. On our Free Edition workspace the daily limit came once
after 508,136 tokens, so plan two days for `final` and `ablations`, or more. `one_day` stops at 450,000.

## Limits

- Each question was asked once, of one model, about an invented shop with a schema made cryptic on purpose.
- The questions, the facts and the rules have the same author.
- The ablations cover 36 and 24 questions, too few for a test.

See also the last section of `HYPOTHESIS.md`. Prices in `bill.py` are from 26 December 2026.
