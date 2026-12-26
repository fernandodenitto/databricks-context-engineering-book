# Databricks Context Engineering

Code for the book *Databricks Context Engineering* by Fernando De Nitto. Volume 5 of a series on Databricks.

> **In preparation.** The notebooks are added chapter by chapter, after each one has run on Databricks Free Edition.

You start from a working agent, change one part of its context at a time, and measure what happens.

## How to use it

1. In your Databricks workspace: **Workspace** > your home folder > **Create** > **Git folder**.
2. Paste the URL of this repository, provider **GitHub**.
3. Run `setup/00-setup` first, then follow the chapters. The other notebooks in `setup/` are optional.

Choose serverless compute with **environment version 5** in the notebook's Environment panel.

Run the notebooks from where they are: they look for the shared files in this folder tree.

## Layout

| Folder | Content |
|---|---|
| `setup/` | `00-setup` creates every table the chapters read; two optional notebooks: search index, PDF text |
| `datagen/` | the data generator: standard library only, same seed, same data |
| `questions/` | the question bank: 399 questions, each with the SQL that computes its answer |
| `shared/` | the toolbox: model calls, safe SQL, scoring, statistics, experiments |
| `chapters/` | one folder per chapter |
| `tests/` | tests that run on your computer, without a workspace |

## What the setup creates

A catalog called `lakeshore_context`. Delete it with `DROP CATALOG lakeshore_context CASCADE` when you are done:
this also deletes the answers of your experiments. If you may not create a catalog, the schemas go in `workspace`
with the prefix `lakeshore_context_`.

The notebooks run SQL that a model wrote. `shared/ctxlab/sql.py` lets only single `SELECT` statements through. It is
a guard for a workspace with invented data, not a security boundary for a real one.

All data is invented. Lakeshore Outfitters is a fictional outdoor-gear shop.

This is an independent publication, not affiliated with, endorsed or sponsored by Databricks, Inc. Databricks is a
trademark of Databricks, Inc.
