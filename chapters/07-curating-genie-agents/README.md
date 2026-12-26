# Chapter 7: curating Genie Agents

**Run on 26 December 2026** on Databricks Free Edition, 42 questions per step, one repetition. The answers are in
`results/`. Each step keeps what the earlier ones added, except `metric views`.

| Step | Right by our scorer | Good by Genie's judge |
|---|---|---|
| `names` | 13 | 13 |
| `data` | 14 | 14 |
| `metadata` | 16 | 16 |
| `expressions` | 39 | 39 |
| `examples` | 39 | 39 |
| `text` | 34 | 33 |
| `text again`, the same agent a second time | 36 | 36 |
| `metric views`, on top of `metadata` only | 34 | 34 |

After the correction for six tests, two differences are significant: `metadata` to `expressions`, and `names` to `text`.

These are corrected verdicts. The first scoring counted every query that ended with a semicolon as wrong. See the last
section of `HYPOTHESIS.md` and `results/first-scoring/`.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect of each step and how we will judge it, written before the first run |
| `curation.py` | the context of the agent: which data, expressions, examples, text, and the configuration of each step |
| `genie_client.py` | the calls to the Genie API: create, replace, read back, run a benchmark, read its results |
| `07-curating-genie-agents.py` | the notebook: it creates the agent, applies the steps, runs the benchmark after each |

## Run it

1. Run `setup/00-setup`.
2. Run `07-curating-genie-agents`. Each execution does two steps (`max_runs`) and saves them. Run it again for the
   next two. Four executions complete the plan. If one stops halfway, run it again: it picks up the benchmark run
   it had started and does not ask those questions twice.
3. Set `max_runs` to 0 to see the saved results without asking anything.

You need a pro or serverless SQL warehouse, and the partner-powered AI features must be on. The notebook takes the
first warehouse it finds; put another id in `warehouse_id` if you want.

To look at a step in the interface, open **Genie Agents** and the agent **Lakeshore curation lab**. It holds the last
step that ran. Do not edit it between two steps: the next step replaces everything.

## Cost

Genie is paid by its own meter, not by tokens you can count. The unit here is a question to Genie.

| | Questions to Genie |
|---|---|
| One step | 42 |
| The six steps | 252 |
| The repeated last step | 42 |
| The step with metric views | 42 |
| Everything | 336 |

On top of that comes the SQL warehouse, for the queries of Genie and for the reference queries of the benchmark.
The scorer runs Genie's queries once more on the compute of the notebook. The documentation gives no limit for Genie on
Free Edition. If the workspace reaches its daily limit, the finished steps stay. The step that was running is picked
up later, unless the platform cancelled its run. Then its 42 questions are asked again.

Fewer questions: set `questions` to 21, one per template. It halves the cost, and the run then detects only very large
differences. Use another `experiment` name for it.

## Limits

- The benchmark API is in Beta. The notebook asks for Chat mode. Agent mode, the default in the interface, is not
  tested here. The Python SDK (0.180.0) has no argument for the mode, so the notebook sends that request itself.
- The steps are cumulative, in one order. See `HYPOTHESIS.md`.
- `dev` questions only. They come from templates, over invented data that fits its documentation unusually well.

Delete the agent when you are done: open its menu in **Genie Agents**, or call `w.genie.trash_space(...)`.
