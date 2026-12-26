# Chapter 14: several agents, long tasks

> **Run on 26 December 2026** on Databricks Free Edition: a pilot (6 jobs), the full run (30 jobs, five points each) and a
> pilot at level `harder` (6 jobs). Tables, and every leg with its messages, are in `results/`.

| Arm | Full run, right | Full run, tokens per job | Pilot `harder`, right | Tokens per job |
|---|---|---|---|---|
| Dependent, `one_agent` | 98.7% | 6,600 | 100% | 7,882 |
| Dependent, `task_only` | 98.7% | 5,592 | 100% | 6,592 |
| Dependent, `summary` | 98.7% | 7,898 | 100% | 9,616 |
| Dependent, `notes` | 99.3% | 8,241 | 93.3% | 9,130 |
| Separable, `one_agent` | 100% | 7,021 | 100% | 8,620 |
| Separable, `task_only` | 98.7% | 5,864 | 96.7% | 7,974 |

With records this small a new agent reads them again and gets the same quality. The handoffs only add tokens. These are
corrected scores: the first reader counted 16 right replies without line numbers as wrong, and with the right reader the rule
of the first pilot would not have started the full run. See the last section of `HYPOTHESIS.md` and `results/first-scoring/`.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect and how we will judge it, written before the first run |
| `14-several-agents-long-tasks.py` | Experiment of Chapter 14: the same first stage, then the second stage in several arms |
| `restock_jobs.py` | makes the jobs, their records, their questions and their truth |
| `team_arms.py` | the arms: what the second agent receives |
| `ch14_analysis.py` | the result tables and the rule of the pilot |
| `ch14_design.py` | token estimate and power; needs no model |
| `handoff_examples.py` | three rehearsals with scripted models: a contradiction, a flooded orchestrator, a restart. Here each supplier is a record of its own |
| `../../shared/ctxlab/handoff.py` | summary, notes, task message, sub-agent as a tool, reports: usable in your own agent |
| `../../shared/ctxlab/long_task.py` | steps with dependencies and a checkpoint file |
| `../../shared/ctxlab/team_experiment.py` | runs the legs, saves them, resumes |

## Run it

1. Have the right to create the schema `lab`, or run `setup/00-setup`. The notebook reads no table of the setup.
2. Run the notebook with its defaults: the pilot. Read the two handoffs it prints, the wrong answers and the advice.
3. Follow the advice: `stage` = `full`, or `level` = `harder`. When the daily limit stops it, run it again the next day.

The runs go in `lab.team_runs`, one row per leg: a first stage, a handoff or a second stage. A leg broken off by the daily
limit is saved with its tokens and started again.

## Token estimate

From `python chapters/14-several-agents-long-tasks/ch14_design.py` (about a minute, because of the simulations). A stand-in
reads what each arm lacks and answers right. The size of a reply is assumed: 200 tokens for a request, 900 for an answer, 600
for a handoff. The cost of a job depends most on how many records the model reads at a time.

| Leg | Steps | Tokens per job | Pilot, 6 jobs | Full run, 30 jobs | One record at a time: steps | Tokens per job |
|---|---|---|---|---|---|---|
| Stage 1, once for all arms | 2 | 2,449 | 14,694 | 73,470 | 3 | 3,141 |
| dependent `one_agent` | 2 | 3,613 | 21,678 | 108,390 | 2 | 3,679 |
| dependent `task_only` | 2 | 2,988 | 17,928 | 89,640 | 4 | 5,362 |
| dependent `summary` | 2 | 4,273 | 25,638 | 128,190 | 2 | 4,288 |
| dependent `notes` | 2 | 4,357 | 26,142 | 130,710 | 2 | 4,372 |
| separable `one_agent` | 2 | 4,311 | 25,866 | 129,330 | 4 | 8,143 |
| separable `task_only` | 2 | 3,053 | 18,318 | 91,590 | 4 | 5,493 |
| **All** | | **25,044** | **150,264** | **751,320** | | **34,478** |

Reading in groups, pilot and full run take about 0.90 million tokens. If the model reads one record at a time it is 1.24 million.
With a second pilot, the full run is at level `harder` too: about 1.16 million, and one record at a time the budget pays for about 27
jobs. The cap is 1,500,000 for everything whose name starts with
`ch14-`. The pilot measures the real cost, and the full run has as many jobs as the rest pays for. The full run does not start if that
is fewer than 20 jobs. Without a second pilot, this happens above about 57,000 tokens per job.

## Limits

- The jobs are small, invented and all built the same way. Nothing here speaks about work that does not fit in one window.
- Code divides the job and writes the task messages. A model that plans may do it worse or better.
- One handoff per job. Errors that grow over a chain of agents are not tested.
- One model does everything, once per job.
- The writer of a handoff sees the next task with its questions. A handoff for unknown questions may do worse.
- Tokens of a request that timed out and was sent again are not counted.
