# Chapter 16: cost, caching and the capstone

> **Not yet run.** The code passes its tests with a scripted model. All deciding entries of `choices.json` are closed since
> 27 December 2026, so the notebook accepts the final run. No result exists.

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

Together about 903,000 tokens. `final` and `ablations` share a limit of 1,200,000. A model that repairs its queries more often
costs more; then the ablations stop early, never the main comparison. On our Free Edition workspace the daily limit came once
after 508,136 tokens, so plan two days for `final` and `ablations`, or more. `one_day` stops at 450,000.

## Limits

See the last section of `HYPOTHESIS.md`. Prices in `bill.py` are from 26 December 2026.
