# Chapter 8: chunks

> **Not yet run.** The code passes its tests with fake vectors. No result exists yet.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect and how we will judge it, written before the first run, and what we changed before it |
| `08-chunks.py` | Experiment of Chapter 8: five ways to cut, same questions |
| `chunk_arms.py` | the five arms, their sizes and costs, without a model |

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
tokenizer (`o200k_base`) counts 1.16 per word on these documents, and the embedding model has its own.

## Limits

- The documents are generated. Each fact is one to eight plain sentences among sentences on the same subject, and those
  sentences repeat across documents. Real documents vary more.
- The author of the documents decided where headings go, and every heading fits its text. That favors `headings`.
- `headings` also repeats the heading on later pieces of a section, so it is a way of cutting plus a line of context.
- One embedding model, no keyword search, no reranking, and no check of the final answer of an assistant.
