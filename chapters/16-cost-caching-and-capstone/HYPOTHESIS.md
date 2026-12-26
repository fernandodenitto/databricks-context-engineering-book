# The capstone: written before the first run

Written on 26 December 2026. No model has seen a final question. Fingerprint of the 64 final questions: `0564fcab11e8`.
Three deciding entries of `choices.json` are open, because their experiments have not run.

## Question

Does an agent that takes over the choices of this book answer more questions right than the agent of Chapter 2? What does
a right answer then cost?

## Arms

| Arm | Data description | Rules of work | Search | Questions |
|---|---|---|---|---|
| `baseline` | names and types | none | three closest passages by meaning | all 64 |
| `improved` | from `choices.json` | from `choices.json` | from `choices.json`; outdated documents hidden | all 64 |
| `without_facts` | names and types | as `improved` | as `improved` | data, both: 36 |
| `without_rules` | as `improved` | none | as `improved` | both, none: 24 |

Model, four tools, six steps, temperature 0, 4,000 tokens per reply and the rule for the answer line are the same everywhere.
So `baseline` is the agent of Chapter 2 plus that rule, at temperature 0 (Chapter 2 leaves it at 0.7). If a choice falls to `none`, its ablation is dropped.

## Questions

64 from 46 templates: 24 data, 16 policy, 12 that need a rule from a document and rows, 12 without an answer in the shop's
sources. No template of the bank and no question of an earlier chapter is used again. A few policy questions ask about a sentence that
an earlier chapter also asked about, in other words: five of them are among the passages of Chapter 9, whose questions decide
`ranking`. Truths of `data` and `both` come from SQL over the clean tables. A second query over
the raw tables gives the same values. Every policy truth names the sentence that proves it. No question of the first and third
kind is weak: none of the plausible wrong queries of `questions/mistakes.py` gives the right answer.

## The one test

1. **`improved` answers more of the 64 questions right than `baseline`.** Exact McNemar test, two-sided, 0.05, **and** the 95% interval
   that draws whole templates leaves out zero. Both, or it does not count.

**Smallest difference that matters: 15 points**, about ten questions.

Described without a test: dollars per right answer of `improved` divided by those of `baseline`, with an interval that draws
templates; each kind of question alone; both ablations; questions given up although they have an answer; the main comparison
without the 4 questions that the outdated policy D09 answers wrongly.

## What we expect

- Most of the gain on `data`, where codes, cents and the time zone matter. The raw tables were made cryptic by us, so **that facts
  help there is almost built in**. The capstone can show how much the whole package brings and costs, not that facts are useful.
- Little or no gain on `policy`: one passage answers each question, and both agents search.
- `improved` uses about 1.5 times the tokens, by estimate about 1.3 times the dollars. So it needs 1.3 times the right answers to
  be as cheap per right answer.
- On `none` the rules may help, or make the agent give up on questions that have an answer. Both are counted.

## What the run can detect

From `ch16_design.py`. The last columns are simulated with the test and the interval, and half of the questions change together
with their template. "Changed" is the share of questions with a different result in the two arms.

| Run | Changed | Exact test alone, 80% power | 15 points | 20 | 25 | 30 |
|---|---|---|---|---|---|---|
| 64 questions | 30% | 20 points | 49% | 77% | 96% | 100% |
| | 40% | 23 points | 39% | 62% | 86% | 97% |
| | 50% | 26 points | 31% | 53% | 77% | 90% |
| 32 questions, one day | 30% | 27 points | 24% | 41% | 69% | 96% |
| | 40% | 32 points | 18% | 33% | 55% | 76% |
| | 50% | 36 points | 15% | 28% | 46% | 63% |

So the full run sees 25 points reliably, and **a true difference of 15 points, the smallest that matters, will be missed more often
than found**. More questions would need more templates, not more questions per template. The one-day version sees only very large
differences.

## Rules

- `final` and `one_day` refuse to start while a deciding entry of `choices.json` is open. An entry is closed only by the rule written in
  it, and `evidence` then says which result closed it. The rules were written today too, before the
  full runs, but with the pilot of Chapter 6 known (30 questions, metric views highest).
- The final questions choose nothing. After the first final answer, no prompt, tool, choice or question changes. If a bug
  forces a change, all answers are asked again and the change is dated here.
- One repetition. Nothing is asked again because the answer was wrong. No answer line, a cut answer, the step limit and a
  request that the platform refuses in the middle of a run are wrong.
- Scoring is code and the same for both: one value, with the unit if the agent likes. Two values, or one with "or", "not" or "at
  least", are wrong. A refusal counts only without a guess beside it.
- `final` or `one_day`, not both. The notebook refuses the second, refuses ablations before the main comparison is complete, and shows
  no score of an incomplete run. It also refuses to go on when a prompt or a choice has changed since the first answer. After a bug, the
  run gets a new name in the notebook, and the reason is dated here.
- The test is read once, when all 128 answers are there. The ablations run after that and change nothing in it.
- A result that does not count is written as "we cannot tell", never as "no difference".

## Changes before the first run

26 December 2026, after an independent check. No model had seen a final question, and no result of another chapter had closed an entry.

- **Three questions replaced.** "What does the freight delivery of a kayak cost?" could be answered with "nothing", because
  standard shipping is free over $75. The days of expedited delivery and of a kayak's delivery had been asked in Chapters 15 and 3. The new
  ones are about two sentences on kayak safety and about the staff of the warehouse. All 36 truths of `data` and `both` were computed
  a third time, in plain Python without SQL, and agree. The fingerprint was `6f38ae51bd75`.
- **Scoring.** "Cold water", "the original gift card", a narrow space inside a number and the long hyphen in a date were counted as wrong.
  "At least 18", "not 18" and "not in the sources, but probably 5" were counted as right.
- **Limit of tokens 1,200,000, before 950,000.** The estimate of 903,000 and the reserve of 60,000 did not fit into the old one: the
  ablations would have stopped before their end.
- **A change of `ranking` or `old_documents` was invisible.** Old answers would have been mixed with new ones. Both are now part of
  what the runner compares.
- **Refusals added**, as the rules say: two runs, early ablations, changes in the middle. Scores of a half-finished run are no longer
  printed. The ablations are printed without a p-value.

The arms, the test, the smallest difference that matters and the rules in `choices.json` are unchanged.

## What it cannot show

- The same person wrote the shop, the tables, the facts, the rules of work and the final questions, and knew the four kinds when writing
  the rules. A stranger's questions would be a harder test.
- One model, one invented shop, questions of one turn. Memory, compaction, several agents, long prompts and planted text have
  nothing to act on here.
- `improved` changes several things at once. The two ablations say what the package loses without one part, on 36 and 24 questions:
  a description, far too small for a test.
- Dollars count model tokens at list price. Vectors for the queries, the SQL warehouse and the storage of the tables are left out.
