# Chapter 8: chunks

> **Run on 26 December 2026** on Databricks Free Edition, pilot and full run. The results are in `results/`.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect and how we will judge it, written before the first run, and what we changed before it |
| `08-chunks.py` | Experiment of Chapter 8: five ways to cut, same questions |
| `chunk_arms.py` | the five arms, their sizes and costs, without a model |
| `results/` | `pilot.json` and `full.json`: averages and comparisons; `scores.csv`: every question in every arm |

The documents come from `datagen/long_documents.py`, the questions and labels from `questions/retrieval.py`.

## Run it

1. Run `setup/00-setup`, or at least have the right to create the schema `lab`. The notebook reads no table of the setup.
2. Run the notebook with its defaults: it embeds everything and shows the pilot. If the daily limit stops it, run it
   again the next day.
3. Set `split` to `full` and run it again. It calls no model any more.

Vectors go in `lab.chunk_vectors`, scores in `lab.chunk_scores_pilot` and `lab.chunk_scores_full`.

## Token estimate

From `python chapters/08-chunks/chunk_arms.py`, with 1.25 tokens per word:

| Arm | Chunks | Tokens to embed |
|---|---|---|
| `fixed` | 212 | 96,311 |
| `fixed_overlap` | 237 | 111,235 |
| `fixed_matched` | 424 | 97,474 |
| `headings` | 424 | 97,804 |
| `paragraphs` | 224 | 96,386 |

A text that appears in two arms is embedded once. With the 352 questions that makes 1,754 texts, 220 calls of at most 8 and
about 451,000 tokens, pilot and full run together. No chat model is called. The ratio is an estimate: another public
tokenizer (`o200k_base`) counts 1.16 per word on these documents.

After the run: one chunk of 400 words measured 464 tokens on `gte-large-en`, also 1.16 per word. That makes about 418,000
tokens for the whole run. The notebook does not count them.

## Results of the full run

292 questions, `recall_800w` decides: the share of the answer in the first 800 words that the search returns.

| Arm | `recall_800w` | A search that guesses |
|---|---|---|
| `fixed` | 0.61 | 0.48 |
| `fixed_overlap` | 0.62 | 0.45 |
| `paragraphs` | 0.64 | 0.47 |
| `fixed_matched` | 0.68 | 0.46 |
| `headings` | 0.71 | 0.47 |

| Comparison | Difference | 95% interval | p (Holm) |
|---|---|---|---|
| `headings` - `fixed` | +0.09 | 0.04 to 0.14 | 0.008 |
| `headings` - `fixed_matched` | +0.03 | -0.02 to 0.08 | 0.38 |
| `paragraphs` - `fixed` | +0.03 | -0.03 to 0.09 | 0.38 |
| `fixed_overlap` - `fixed` | +0.01 | -0.04 to 0.05 | not tested |

Hypothesis 1 holds, with a difference just below the margin of 0.10. Hypothesis 2 holds: the whole interval of overlap
lies within the margin. Hypotheses 3 and 4 stay open: the run found no difference, which does not prove that there is none.

## Limits

- The documents are generated. Each fact is one to eight plain sentences among sentences on the same subject, and those
  sentences repeat across documents. Real documents vary more.
- The author of the documents decided where headings go, and every heading fits its text. That favors `headings`.
- `headings` also repeats the heading on later pieces of a section, so it is a way of cutting plus a line of context.
- One embedding model, no keyword search, no reranking, and no check of the final answer of an assistant.
