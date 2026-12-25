# Databricks Context Engineering

Code for the book *Databricks Context Engineering* by Fernando De Nitto. Volume 5 of a series on Databricks.

> **In preparation.** The notebooks are added chapter by chapter, after each one has run on Databricks Free Edition.

You start from a working agent, change one part of its context at a time, and measure what happens.

## How to use it

1. In your Databricks workspace: **Workspace** > your home folder > **Create** > **Git folder**.
2. Paste the URL of this repository, provider **GitHub**.
3. Run the notebook in `setup/` first, then follow the chapters.

Run the notebooks from where they are: they look for the shared files in this folder tree.

## Layout

| Folder | Content |
|---|---|
| `setup/` | one notebook that creates every object the chapters read |
| `datagen/` | the data generator: standard library only, same seed, same data |
| `chapters/` | one folder per chapter |

All data is invented. Lakeshore Outfitters is a fictional outdoor-gear shop.

This is an independent publication, not affiliated with, endorsed or sponsored by Databricks, Inc. Databricks is a
trademark of Databricks, Inc.
