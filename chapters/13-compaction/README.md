# Chapter 13: compaction

> **Run on 26 December 2026** on Databricks Free Edition: the pilot (4 cases) and the full run (24 cases). Answers and
> tables are in `results/`. After the pilot we departed from the letter of one rule. `HYPOTHESIS.md` says which and why.

| Arm, full run | Requests obeyed, of 120 | Prompt tokens of the final call |
|---|---|---|
| `full` | 75% | 9,069 |
| `cleared` | 70% | 1,688 |
| `summary` | 69% | 1,138 |
| `headed` | 82% | 1,090 |
| `pinned` | 88% | 1,212 |
| `last_turns` | 1% | 712 |

The pinned list gains 19 points over the plain summary (95% interval 11 to 28, corrected p 0.002). The loss from `full` to
`summary` is not shown. Making a summary or a list costs about 9,000 to 10,400 tokens once per case, not counted above.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect and how we will judge it, written before the first run |
| `13-compaction.py` | Experiment of Chapter 13: the same case in six contexts |
| `support_cases.py` | makes the conversations, the questions and their truth; scores an answer |
| `compaction_arms.py` | the six contexts; the pilot uses five |
| `ch13_analysis.py` | the result tables and the rule of the pilot |
| `ch13_design.py` | token estimate, scores without understanding, power; needs no model |
| `../../shared/ctxlab/compaction.py` | sliding window, clearing, summary, pinned list: usable in your own agent |

## Run it

1. Run `setup/00-setup`, or at least have the right to create the schema `lab`. The notebook reads no table of the setup.
2. Run the notebook with its defaults: the pilot. Read the advice it prints, one summary and one list.
   If the platform refuses the old tool messages, set `tool_messages` to `text` and run it again: summaries and lists are reused.
3. Set `stage` to `full` and run it again. When the daily limit stops it, run it again the next day.

Replies go in `lab.text_answers`: thirteen rows per final call, one row per summary or list.

## Token estimate

From `python chapters/13-compaction/ch13_design.py` (two to three minutes, because of the simulations). Answer sizes are assumptions; the
pilot measures them.

| Call | Prompt | Answer | Pilot, 4 cases | Full run, 24 cases |
|---|---|---|---|---|
| Write the summary | 8,954 | 900 | 39,416 | 236,496 |
| Write the summary with a heading | 9,012 | 900 | | 237,888 |
| Write the list | 334 | 600 | 3,736 | 22,416 |
| `full` | 9,568 | 1,800 | 45,472 | 272,832 |
| `cleared` | 2,105 | 1,800 | 15,620 | 93,720 |
| `summary` | 1,111 | 1,800 | 11,644 | 69,864 |
| `headed` | 1,111 | 1,800 | | 69,864 |
| `pinned` | 1,149 | 1,800 | 11,796 | 70,776 |
| `last_turns` | 861 | 1,800 | 10,644 | 63,864 |
| **All** | | | **138,328** | **1,137,720** |

Together 1,276,048 tokens, 1,414,376 with a second pilot. The cap is 1,500,000, and the notebook stops before it.

The prompt sizes come from characters: 2.3 per token for tool results, 4.3 for the other text, measured with the public
tokenizer `o200k_base`. The model may count a little differently.

## Limits

- One model writes the summary, the list and the decisions. The cases are invented and all built the same way.
- The conversations have about 8,400 tokens. The studies of compaction use about 100,000.
- Thirteen points share a call, and the last message reminds the assistant that earlier requests hold. A real user does
  not. The levels are therefore too good; the differences between arms are what the experiment is about.
- `pinned` gets one more call and a slightly longer context than `summary`. Its prompt names requests, the summary's does
  not. `headed` names them without a second call. That comparison is described, not tested.
- One compaction per case. Repeated compaction, a summary of a summary, is not tested.
