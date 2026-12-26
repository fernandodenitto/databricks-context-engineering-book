# Chapter 14: several agents, long tasks

> **Not yet run.** The code passes its tests with a fake model. No result exists yet.

| File | Content |
|---|---|
| `HYPOTHESIS.md` | what we expect and how we will judge it, written before the first run |
| `14-several-agents-long-tasks.py` | Experiment 7: the same first stage, then the second stage in several arms |
| `restock_jobs.py` | makes the jobs, their records, their questions and their truth |
| `team_arms.py` | the arms: what the second agent receives |
| `ch14_analysis.py` | the result tables and the rule of the pilot |
| `ch14_design.py` | token estimate and power; needs no model |
| `handoff_examples.py` | three rehearsals with scripted models: a contradiction, a flooded orchestrator, a restart |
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

| Leg | Steps | Tokens per job | Pilot, 4 jobs | Full run, 30 jobs | One record at a time: steps | Tokens per job |
|---|---|---|---|---|---|---|
| Stage 1, once for all arms | 3 | 3,154 | 12,616 | 94,620 | 8 | 8,523 |
| dependent `one_agent` | 2 | 3,703 | 14,812 | 111,090 | 2 | 4,035 |
| dependent `task_only` | 3 | 4,005 | 16,020 | 120,150 | 9 | 12,106 |
| dependent `summary` | 2 | 4,281 | 17,124 | 128,430 | 2 | 4,353 |
| dependent `notes` | 2 | 4,365 | 17,460 | 130,950 | 2 | 4,437 |
| separable `one_agent` | 3 | 6,159 | 24,636 | 184,770 | 9 | 20,058 |
| separable `task_only` | 3 | 4,102 | 16,408 | 123,060 | 9 | 12,398 |
| **All** | | **29,769** | **119,076** | **893,070** | | **65,910** |

Reading in groups, pilot and full run take about 1.01 million tokens, or 1.15 million with a second pilot. The cap is 1,500,000
for everything whose name starts with `ch14-`. The pilot measures the real cost, and the full run has as many jobs as the rest
pays for. Reading one record at a time, that would be 18 jobs. This is below the minimum of 20, so the full run would not start.

## Limits

- The jobs are small, invented and all built the same way. Nothing here speaks about work that does not fit in one window.
- Code divides the job and writes the task messages. A model that plans may do it worse or better.
- One handoff per job. Errors that grow over a chain of agents are not tested.
- One model does everything, once per job.
- Tokens of a request that timed out and was sent again are not counted.
