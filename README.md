<div align="center">

<img src="assets/cover.png" alt="Cover of the book Context Engineering on Databricks: Decide what your agents see, and measure the difference, by Fernando De Nitto" width="420">

# Context Engineering on Databricks: book code

**Notebooks, data generator, question bank and saved results of the book**<br>
by [Fernando De Nitto](https://medium.com/@fernandodenitto)

![Runs on Databricks Free Edition](https://img.shields.io/badge/runs%20on-Databricks%20Free%20Edition-FF3621)
![Exam guide: 29 July 2026](https://img.shields.io/badge/exam%20guide-29%20July%202026-742C80)
![16 chapters](https://img.shields.io/badge/chapters-16-742C80)
![License: MIT](https://img.shields.io/badge/license-MIT-1B3139)

</div>

This is the code of *Context Engineering on Databricks: Decide what your agents see, and measure the difference*. The book
is in preparation for 2027, and the link goes here when it is on sale. You can use the repository on its own too: every
chapter folder has a README, and the experiments have their hypotheses and results next to the code.

You start from a working agent for **Lakeshore Outfitters**, a fictional outdoor-gear shop, change one part of its context
at a time, and measure what happens. In the final test, on 64 questions no chapter had used, the first agent gets 34 right
and the agent with the book's choices 53. It is one run, with one model, on invented data.

## How to use it

1. In your Databricks workspace: **Workspace** > your home folder > **Create** > **Git folder**.
2. Paste the URL of this repository, provider **GitHub**.
3. Run `setup/00-setup` first, then follow the chapters. The other notebooks in `setup/` are optional.

Choose serverless compute with **environment version 5** in the notebook's Environment panel.

Run the notebooks from where they are: they look for the shared files in this folder tree.

## Chapters

| Chapter | You build or test |
|---|---|
| 1 [What the Model Sees](chapters/01-what-the-model-sees) | Take a request apart, token by token |
| 2 [The Workbench](chapters/02-the-workbench) | The shop, the baseline agent, its trace |
| 3 [Measuring a Context Change](chapters/03-measuring-a-context-change) | Paired questions, intervals, how many you need |
| 4 [Budget, Order and Degradation](chapters/04-budget-order-and-degradation) | What longer context does to the answers |
| 5 [Instructions and Examples](chapters/05-instructions-and-examples) | Four ways to repair a prompt, prompt versions |
| 6 [Data as Context](chapters/06-data-as-context) | Comments, keys and metric views in Unity Catalog |
| 7 [Curating Genie Agents](chapters/07-curating-genie-agents) | A Genie Agent, improved step by step and benchmarked |
| 8 [Chunks](chapters/08-chunks) | Ways to cut documents, compared |
| 9 [Retrieval Signal](chapters/09-retrieval-signal) | Words, vectors, fusion, dates, and when to say no |
| 10 [Up Front or Just in Time](chapters/10-up-front-or-just-in-time) | Paste a table or give a tool |
| 11 [Tools, MCP and Skills](chapters/11-tools-mcp-and-skills) | Tool count against overlapping descriptions |
| 12 [Memory](chapters/12-memory) | Write, replace, recall and delete facts |
| 13 [Compaction](chapters/13-compaction) | Shorten a history without losing what matters |
| 14 [Several Agents, Long Tasks](chapters/14-several-agents-long-tasks) | What a handoff has to carry |
| 15 [Governing Context](chapters/15-governing-context) | Planted text, filters, masks, redaction |
| 16 [Cost, Caching and Capstone](chapters/16-cost-caching-and-capstone) | The bill, the cache, and the final test |

## Layout

| Folder | Content |
|---|---|
| `setup/` | `00-setup` creates every table the chapters read; two optional notebooks: search index, PDF text |
| `datagen/` | the data generator: standard library only, same seed, same data |
| `questions/` | the question bank: 399 questions, each with the SQL that computes its answer |
| `shared/` | the toolbox: model calls, safe SQL, scoring, statistics, experiments |
| `chapters/` | one folder per chapter |
| `tests/` | tests that run on your computer, without a workspace |

In the chapter folders, `HYPOTHESIS.md` holds the plan of an experiment with its dated changes, and `results/` the saved
answers. The answers to the final questions are there too: rehearse with the other questions first.

## What the setup creates

A catalog called `lakeshore_context`. Delete it with `DROP CATALOG lakeshore_context CASCADE` when you are done:
this also deletes the answers of your experiments. If you may not create a catalog, the schemas go in `workspace`
with the prefix `lakeshore_context_`.

The notebooks run SQL that a model wrote. `shared/ctxlab/sql.py` lets only single `SELECT` statements through. It is
a guard for a workspace with invented data, not a security boundary for a real one.

All data is invented. Lakeshore Outfitters is a fictional outdoor-gear shop.

The code is under the [MIT license](LICENSE). The text and the figures of the book are not part of it.

This is an independent publication, not affiliated with, endorsed or sponsored by Databricks, Inc. Databricks is a
trademark of Databricks, Inc.
