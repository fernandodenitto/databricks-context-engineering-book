# Experiment of Chapter 14: written before the first run

Written on 26 December 2026, before any model had seen a job of this experiment.
Changed once since then, also before the first run: the last section says what, and it wins over the text above it.

## Question

An agent has done the first half of a job. Who does the second half best, and at what price: the same agent, or a new
one? And if it is a new one, what must it be given? The answer may depend on whether the second half needs the first.

## Task

Lakeshore Outfitters buys stock. Stage 1 is always the same kind of work: read six offers and the terms of the
suppliers, and choose one by a written rule. The cheapest offer never passes. Stage 2 exists in two versions:

| Version | Stage 2 | What it needs from stage 1 |
|---|---|---|
| `dependent` | complete order A, with the supplier that stage 1 chose | the choice, its terms, and why others failed |
| `separable` | complete order B, another product with other suppliers; its supplier is given | nothing |

Both versions ask the same questions and need the same kind of reading. Five points per job count: units in full
cases, arrival date, price, warehouse, second choice. The supplier itself is asked too, but not counted, because the
separable text contains it. Code compares each answer with the truth. A test computes the truth again from the texts.

## Arms

One agent does stage 1. Its conversation is then copied to every arm, so all arms start from the same words.

| Arm | Who does stage 2 | What it gets | Versions |
|---|---|---|---|
| `one_agent` | the same agent | its whole conversation | both |
| `task_only` | a new agent | the text of both stages, nothing of the work | both |
| `summary` | a new agent | also a free summary, at most 100 words | dependent |
| `notes` | a new agent | also notes under five headings, at most 100 words | dependent |

The model that did the work does not write the handoff in the same conversation. A separate call reads the conversation
and the next task, and writes. Both handoffs come from the same model, with the same limit and the same frame around
them. All agents have the same instructions, tool, records and limit of 12 steps.

## What we did to keep the comparison fair

- **No arm is cut off from the answer.** `task_only` can read every record again. It is told what stage 1 was, and that
  the result is not attached. Many real task messages say less, so this arm is kinder than practice.
- **The limit of steps does not decide.** A reader that opens one record at a time needs 9 steps in `task_only`.
- **The budget is not equal, it is reported.** Quality and tokens of the whole job stand side by side, with the first
  stage and the call that writes the handoff. A second table counts runs above a given budget as wrong.
- **Code splits the job.** Nobody tests here whether a model divides work well, or writes good task messages. A real
  orchestrator can do worse than this design.

What the design cannot see: whether several agents win when the work does not fit in one window. A whole job here has
a few thousand tokens. The usual argument for several agents, separate windows for much reading, is not tested.

## Hypotheses

1. **Dependent: `notes` answers more points right than `task_only`.** This is the only test.
2. **Dependent: `one_agent` and `notes` are close.**
3. **Separable: `one_agent` and `task_only` are close, and `task_only` uses fewer tokens.**

The plan of the book said that one agent loses on separable tasks. With jobs this small we do not expect a loss in
quality, only in tokens, because the agent sends its old conversation again with every step. We write down the weaker claim.

`summary` against `notes` is not tested. Published differences between the two forms are a few points (KC and Budathoki,
arXiv 2606.02875), and this run sees about 25. The arm stays because it shows what free text leaves out.

## Smallest difference that matters

20 points: one of the five points of a job.

## Tests

- Hypothesis 1: sign-flip on whole jobs, two-sided, 5%. One test, so no correction.
- Hypotheses 2 and 3: "close" means that the whole 95% interval lies within 20 points of zero. A large p-value is not
  enough. Whole jobs are drawn again.
- Tokens are compared as means per job, with no test.

Also recorded: jobs in which the second agent worked with another supplier than the first had chosen, unfinished runs,
steps, and whether stage 1 was right. A wrong stage 1 stays in the data: passing an error on is a cost of a handoff.

## Sizes

- **Pilot:** 4 jobs, 36 legs. It tests nothing.
- **Full run:** up to 30 other jobs, 270 legs, one model (`config.MODEL`), one repetition.

Rule after the pilot, in this order:

1. Stage 1 wrong in more than one job of five, or `one_agent` below 70% on dependent jobs: the task is unclear or too hard
   with everything in sight. Repair it. No full run.
2. `task_only` at 95% or more on dependent jobs: the bare agent finds everything again, and there is no room for a gain
   in quality. New pilot at level `harder`, nine suppliers per order. If it stays there, no full run. The result is then
   "with small records a new agent repeats the work and pays for it in tokens", with the tokens of both pilots.
3. The remaining budget pays for fewer than 20 jobs: no full run, the pilot is reported as a description. This happens if the
   model reads its records one at a time, although it is asked to read several per call.
4. Otherwise the full run, with as many jobs as the budget pays for. The number follows from tokens alone, never from results.

The level changes at most once. Pilot answers never enter the full run.

## What the full run can detect

Simulated with the test above, 30 jobs of five points. The points of a job share one supplier, so they tend to fail together.
That matters more than anything else in this table:

| Points that differ | Move as a block | 10 points | 15 | 20 | 25 | 30 | Two equal arms shown close |
|---|---|---|---|---|---|---|---|
| 30% | 30% of the time | 44% | 80% | 98% | 100% | 100% | 100% |
| 40% | 60% of the time | 22% | 46% | 70% | 88% | 96% | 82% |
| 40% | always | 11% | 19% | 31% | 49% | 69% | 28% |

The last column assumes that equal arms differ in half as many points as the first column says.

With 20 jobs, the fewest we accept, the middle line reads 18%, 32%, 50%, 70%, 86%, and 60% for equal arms.

So the run sees about 25 points if the points of a job move together often, and more than 30 if they always do. An effect of
10 points stays invisible.

## Changes before the first run

26 December 2026, after an independent check, before any model had seen a job. Question, hypotheses, arms, margin and tests
are unchanged.

- **Three records per order instead of eight.** `suppliers A` holds the terms of all suppliers of order A, sorted by id. Before,
  each supplier was a record of its own. A model that opened them one by one would have made a job cost 65,900 tokens
  instead of 29,800, and the full run would never have started. Now it costs 34,500 instead of 25,000. The facts are the same.
- **The limit of steps.** At level `harder`, a reader of single records needed all 12 steps in `task_only`, and one mistake would have
  ended the run. Now it needs 4 steps at both levels, and the limit of 12 decides nothing.
- **The pilot has 6 jobs, 54 legs**, not 4 jobs, 36 legs. With 4, a single wrong first stage meant "repair the task". A model that is
  right 9 times in 10 would have failed that rule in 34% of the pilots. With 6 jobs it is 11%. The rule itself stays.
- **The price** is now asked "before any discount". The records mention a discount for early payment.
- **Scoring.** A town in a phrase ("Pueblo, fee $51") is right, and so is an id with a remark in brackets. Two ids or towns
  outside brackets stay wrong.
- **What the writer of a handoff sees.** It reads the next task, so it knows the five questions. It can work out four of the answers and
  put them in the note, in both arms. Hypothesis 1 therefore tests the best case, a handoff written for a known task. The five
  headings do not name the questions.
- **Length.** Nobody enforces 100 words. The table now shows the mean length of the handoffs, and how many came back cut or empty.
  If `notes` is much longer than `summary`, the two cannot be compared.
- **One first stage per job.** All arms share its luck. It does not enter their differences directly, but a wrong choice reaches
  `one_agent`, `summary` and `notes` and not `task_only`. Each job has another first stage, so this is part of the spread between jobs that
  the test uses. The run says nothing about how much two first stages of the same job differ.
- **Fewer tokens for `task_only` on separable jobs** follows from the design: it sends less with every request. The run measures how much.
- **Tokens.** Pilot 150,264, full run 751,320, together 0.90 million, or 1.24 million if records are read one at a time. With a second
  pilot (168,456) and the full run at level `harder`, about 1.16 million. Read one at a time, the budget then pays for about 27 of the
  30 jobs. The cap stays at 1,500,000.
- **Power** was computed again with other code: an exact sign-flip test and 8,000 simulated runs per value. No value of the
  table differs by more than 4 points, and none of the conclusions changes.

## Correction after the full run, 26 December 2026

**The fault.** Our reader knew only lines with a number, `1 = S29`. In 16 of the 180 second stages of the full run the agent wrote
its six answers in the right order, one per line, without the numbers. All of them were scored as wrong, and all 80 points are
right. The pilot had three such replies. It was found by checking every wrong answer against the records.

**The repair.** A reply without any numbered line and with exactly six lines is now read in order. This rule was made after the
answers were seen. The table shows how many replies had no numbers. Records, truths, prompts, arms and tests are unchanged.
`results/first-scoring/` holds the old tables.

**What follows for the rule of the pilot.** With the repaired reader `task_only` has 100% on the dependent jobs of the pilot. Rule 2
then says: no room for a gain, new pilot at level `harder`. So **the full run at level `standard` should not have started.** It is
reported as what it is, a run on jobs that the bare agent can redo by itself.

**What we do now, written before any call at level `harder`.** We make the pilot that rule 2 asks for: 6 jobs, 54 legs, nine suppliers
per order, about 170,000 tokens. About 417,000 of the 1.5 million tokens are left. After this pilot they pay for fewer than 20 jobs,
so by rule 3 there is no second full run, whatever the pilot shows. The pilot is reported as a description.
