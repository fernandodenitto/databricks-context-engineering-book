# Chapter 11: tools, MCP and skills

> **Run on 26 December 2026** on Databricks Free Edition: the pilot (20 requests) and the full run (120 requests per arm).
> Tables and every choice are in `results/`.

| Arm, full run | Right tool first | Prompt tokens |
|---|---|---|
| `clear_5` | 100% | 382 |
| `clear_20` | 100% | 1,113 |
| `clear_60` | 99% | 2,554 |
| `overlap_20` | 68% | 1,083 |
| `few_clear` | 91% | 373 |

Overlap costs 32 points (95% interval 19 to 45), length almost nothing. The search missed the right tool in 11 of 120
requests, and the model never chose right without it.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect and how we will judge it, written before the first run |
| `11-tools-mcp-and-skills.py` | Experiment of Chapter 11: which tool does the model choose first? |
| `tool_catalog.py` | sixty tools; twenty of them with two names and two texts |
| `tool_requests.py` | 140 requests, each with its right tool |
| `tool_arms.py` | the list of tools for every arm |
| `ch11_design.py` | token estimate and power, without a model |
| `loading_cost.py` | what a run pays for tools: all at the start, or a search first |
| `skills/` | two small skills for the agent of the shop |

In `shared/ctxlab/`: `tool_experiment.py` runs and scores, `tool_overlap.py` finds tools that sound alike,
`skills.py` reads skills and loads one on demand.

## Run it

1. You need the right to create the schema `lab`. The notebook reads no table of the setup.
2. Run the notebook with its defaults: the pilot. Read the wrong choices and the advice it prints.
3. Set `stage` to `full` and run it again. When the daily limit stops it, run it again the next day.

Answers go in `lab.tool_choices`, one row per call. Vectors go in `lab.tool_vectors`.

## Token estimate

From `python chapters/11-tools-mcp-and-skills/ch11_design.py`, with 200 tokens assumed per answer:

| Arm | Prompt, one call | Pilot, 20 requests | Full run, 120 requests |
|---|---|---|---|
| `clear_5` | 464 | 13,280 | 79,680 |
| `clear_20` | 1,745 | 38,900 | 233,400 |
| `clear_60` | 4,697 | 97,940 | 587,640 |
| `overlap_20` | 1,737 | 38,740 | 232,440 |
| `few_clear` | 476 | 13,520 | 81,120 |
| **All** | | **202,380** | **1,214,280** |

Together 1,416,660 tokens.

Characters divided by four, on the JSON of the tools. A model may see a shorter form, so this is more likely too high
than too low. Not counted: the embeddings (25 short calls for both stages) and one call that tests a list of 60 tools.

The cap is 1,500,000, and the notebook stops before it. If the pilot has to be repeated, the cap can cut the
last dozen requests of the full run, in every arm.

## Limits

- One model, invented tools, short requests with one right tool. Real requests are often less clear.
- Only the first choice counts. An agent that sees an error can correct itself; here it cannot.
- Every list holds the siblings of the right tool. A list of unrelated tools would be easier.
- The overlapping texts keep one hint per tool. Without it no choice would be right, and nothing could be measured.
- Similar names, overlapping texts and missing facts come together. Their shares cannot be told apart.
