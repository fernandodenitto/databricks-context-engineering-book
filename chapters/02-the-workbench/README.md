# Chapter 2: the workbench

| File | Content |
|---|---|
| `02-the-workbench.py` | the four tools by hand, a rehearsal without a model, the agent with a trace, six first questions |

The agent is in `shared/ctxlab/agent.py`, its tools in `tools.py`, the search in `search.py`, the MLflow spans in
`tracing.py`. The tests are in `tests/test_agent.py` and need no workspace.

## Run it

1. Run `setup/00-setup`. It also embeds the 54 chunks, which is its only call to a model.
2. Run `02-the-workbench`. With the default settings it calls no model. Its rehearsals leave traces in the MLflow
   experiment `context-engineering` in your home folder.
3. Set the widget `call_models` to `yes` and run it again.

## What it costs

| Part | Model calls | Tokens |
|---|---|---|
| The last step of `00-setup` | 7, embedding model | about 4,000 |
| The notebook with `call_models = no` | 0 | 0 |
| The notebook with `call_models = yes` | about 25, plus a few embeddings of one line | 25,000 to 40,000 |

These are estimates from characters divided by four, with a margin for what the model writes. The notebook ran on
26 December 2026 on Databricks Free Edition. The output of the half with a model is in `results/model-half.txt`, and three
small checks of the agent and the model are in `results/small-checks.json`.

## Optional

`setup/01-search-index` builds an AI Search index. To use it, replace `by_meaning` with
`search.ai_search(WorkspaceClient(), f"{knowledge}.chunks_index")`. Delete the index when you are done.
