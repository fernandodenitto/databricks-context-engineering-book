# Chapter 12: memory

> **Run on 26 December 2026** on Databricks Free Edition: the pilot (36 questions), the full run (240 questions) and the
> store notebook `12-memory-store.py`. Answers and tables of the experiment are in `results/`. Two notebooks have **not**
> run on Databricks. The Lakebase one ran on a local Postgres 16.2 with pgvector. The managed one was only checked against
> the signatures of `databricks-agentbricks` 0.14.0.

| Arm, full run | Right, of 240 | Stale answers, of 80 updated facts | Prompt tokens per question |
|---|---|---|---|
| `semantic_3` | 62.5% | 25 | 264 |
| `semantic_10` | 80.0% | 14 | 418 |
| `semantic_30` | 85.4% | 20 | 861 |
| `current_10` | 85.8% | 0 | 423 |
| `structured` | 100% | 0 | 281, and 416 tokens for the call that names the topic |

Of the four planned tests only the fourth shows a difference: `structured` gains 14.2 points over `current_10` (95% interval
3.6 to 27.9, corrected p 0.005). The topics were designed together with the questions, one topic per question, and replaced
notes are marked without error. Both favor this arm. Not shown: that 10 notes beat 3 (corrected p 0.057 as planned, 0.019
after the correction below), that 30 notes harm (-2.8 points, -9.5 to 3.3), and that hiding replaced notes gives fewer
stale answers (0.065).

These are corrected scores. Six answers counted as wrong were defensible: the correction was made after the answers were known.
See the last section of `HYPOTHESIS.md` and `results/first-scoring/`. The notebook reads every saved reply again, so it shows the
corrected scores. The column `is_correct` in the table and in the CSV files is a plain comparison of text and is not used.

| File | Content |
|---|---|
| `12-memory-store.py` | a memory for the agent on one Delta table: remember, replace, recall, forget. No model by default |
| `HYPOTHESIS.md` | what we expect of the experiment and how we will judge it, written before the first run |
| `12-memory.py` | Experiment of Chapter 12: six ways to choose memories, same questions. Delta tables only |
| `memory_arms.py` | the arms, the scoring, the token estimate and the power |
| `search_without_a_model.py` | what a search by words brings, on your computer, in seconds |
| `12-memory-on-lakebase.py` | optional: memories and conversation state in Lakebase Postgres, with your own project |
| `12-managed-memory.py` | optional: agent sessions and agent memory (Beta) |

The customers come from `datagen/customer_memories.py`, the store from `shared/ctxlab/memory_store.py`.

## Run it

1. Run `12-memory-store.py`. It creates the schema `lab` if it is missing and needs nothing else.
2. Run `12-memory.py` with its defaults: the pilot. Read the advice it prints.
3. Set `stage` to `full` and run it again. When the daily limit stops it, run it again the next day.
   If the first run ends before the prompts are ready, its message says what is missing.

Answers go in `lab.text_answers`, vectors in `lab.memory_vectors`.

## Token estimate

From `python chapters/12-memory/memory_arms.py` (half a minute), with 250 tokens assumed per answer:

| Arm | Prompt, one call | Pilot, 36 questions | Full run, 240 questions |
|---|---|---|---|
| `topics` (the model names a topic) | 330 | 20,893 | 139,284 |
| `none` | 197 | 16,104 | not run |
| `semantic_3` | 258 | 18,277 | 121,849 |
| `semantic_10` | 405 | 23,596 | 157,306 |
| `semantic_30` | 853 | 39,716 | 264,770 |
| `current_10` | 410 | 23,752 | 158,344 |
| `structured` | 272 | 18,777 | 125,182 |
| **All** | | **161,115** | **966,735** |

The cost of `structured` in use is its own row plus `topics`. Together 1,127,850 tokens, and about 20,000 for the embeddings of 1,416 texts. The notebook stops before 1,400,000 chat
tokens. The rest pays for a second pilot, if the first one leaves no room.

The answer size is an assumption. Measured in the full run: 86 to 167 tokens per answer, by arm. Pilot and full run together
took 923,648 chat tokens. The prompt sizes come from characters, 4.3 per token for text and 3.1 for notes, measured with the
public tokenizer `o200k_base`.

## Limits

- One model, one embedding model, one repetition, invented customers, one style of note.
- 59 notes per customer. The experiment says nothing about thousands.
- The replaced notes are marked without error. In a real store the writer makes mistakes, and `current_10` and
  `structured` inherit them.
- The topics were designed together with the questions, one topic per question. That favors `structured`.
- "Gas" can mean gasoline in US English, and both are possible values of the stove fuel. Four answers "gasoline" stay wrong.
- The corrections were worded unlike the questions, by us. How often a search misses them depends on that.
