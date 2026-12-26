# Chapter 11: tools, MCP and skills

> **Not yet run.** The code passes its tests with a fake model. No result exists yet.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect and how we will judge it, written before the first run |
| `11-tools-mcp-and-skills.py` | Experiment 4: which tool does the model choose first? |
| `tool_catalog.py` | sixty tools; twenty of them with two names and two texts |
| `tool_requests.py` | one hundred requests, each with its right tool |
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

| Arm | Prompt, one call | Pilot, 20 requests | Full run, 80 requests |
|---|---|---|---|
| `clear_5` | 464 | 13,280 | 53,120 |
| `clear_20` | 1,746 | 38,920 | 155,680 |
| `clear_60` | 4,698 | 97,960 | 391,840 |
| `overlap_5` | 463 | - | 53,040 |
| `overlap_20` | 1,738 | 38,760 | 155,040 |
| `names_20` | 1,738 | - | 155,040 |
| `texts_20` | 1,745 | - | 155,600 |
| `few_clear` | 476 | 13,520 | 54,080 |
| `few_overlap` | 474 | - | 53,920 |
| **All** | | **202,440** | **1,227,360** |

Together 1,429,800 tokens.

Characters divided by four, on the JSON of the tools. A model may see a shorter form, so this is more likely too high
than too low. Not counted: the embeddings (23 short calls for both stages) and one call that tests a list of 60 tools.

The cap is 1,500,000, and the notebook stops before it. If the pilot has to be repeated, the cap can cut the
describing arms of the full run. The arms of the three tests go first.

## Limits

- One model, invented tools, short requests with one right tool. Real requests are often less clear.
- Only the first choice counts. An agent that sees an error can correct itself; here it cannot.
- Every list holds the siblings of the right tool. A list of unrelated tools would be easier.
- The overlapping texts keep one hint per tool. Without it no choice would be right, and nothing could be measured.
