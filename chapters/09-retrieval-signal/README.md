# Chapter 9: retrieval signal

> **The notebook ran on 26 December 2026** on Databricks Free Edition, all three stages; the results are in `results/`.
> `09-ai-search.py` ran on the same day.

| File | Content |
|---|---|
| `probes.py` | 37 questions with the place of their answer; 12 have none |
| `faults.py` | an assistant with five planted faults, the repairs, and `diagnose` |
| `search_measures.py` | recall@k, best scores, and the question "are these passages enough?" |
| `retrieval_log.py` | the log as a table, two queries that join it with the catalog, chunk ids from a trace |
| `09-retrieval-signal.py` | the notebook: offline by default, two optional stages with a model |
| `09-ai-search.py` | optional: the same questions on an AI Search index |
| `HYPOTHESIS.md` | what we expect from the two stages with a model |

In `shared/ctxlab/`: `ranking.py` has the keyword search, fusion, the date filter, near copies and the
two rules for abstaining.

## Run it

On your computer, without any package:

    python chapters/09-retrieval-signal/faults.py
    python chapters/09-retrieval-signal/search_measures.py

In the workspace, run `setup/00-setup` first, then the notebook. The defaults call no model.

## Token estimate

| Stage | Calls | Tokens |
|---|---|---|
| `offline` | 0 | 0 |
| `vectors` | 12, to the embedding model | about 5,000 |
| `judge` | 37, to the chat model | 10,000 in; 60,000 with the answers is the cap |
| `09-ai-search.py` | the index embeds 54 chunks and at most 222 queries | about 8,000 |

Characters divided by four. Everything is saved, and a second run asks only for what is missing.

## Limits

- `reader` stands in for a model. It copies one sentence and never doubts. Its number of right answers says nothing
  about any model.
- The 37 questions and the documents have the same author. The glossary of the repair was written after
  looking at the failures.
- `ranking.keyword_search` is BM25 with a simple list of stop words. AI Search prepares words in its own way, so its
  scores and its order can differ.
