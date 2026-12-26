# Chapter 3: Measuring a Context Change

How far apart two equal prompts can look, the paired test, the number of questions, clustered
intervals, checking a judge, and runs in MLflow.

| File | What it is |
|---|---|
| `03-measuring-a-context-change.py` | The notebook, in seven parts |
| `pilot-verdicts.csv` | The pilot of Chapter 6 as it was in December 2026: 502 answers, right or wrong, without the answer text |
| `judge_cases.py` | Forty answers with a known verdict, written to test a judge |
| `plan-template.md` | The plan to fill in before an experiment |

The functions are in `shared/ctxlab/stats.py`, `measuring.py` and `judge.py`. Their tests are in
`tests/test_measuring.py`.

## How to run it

**In a workspace.** Open the notebook from the Git folder and run it from top to bottom on serverless
compute. It needs no table and no setup notebook.

**On a computer.** Install `mlflow` 3.19.0 and run the file with Python 3.12 from the root of the
repository. The runs go to a temporary folder. Part 7 is skipped.

    python chapters/03-measuring-a-context-change/03-measuring-a-context-change.py

## Tokens

| Part | Model calls | Tokens |
|---|---|---|
| 1 to 6 | none | 0 |
| 7, only with the widget `ask_judge` set to `yes` | 80 verdicts of a judge | not measured; about 80,000 if a verdict takes 1,000 |

The 1,000 tokens per verdict are an assumption. Part 7 ran on 26 December 2026: with one conditional rule the judge passed 10 of 30
good answers, with a rule per answer 25 of 30. It failed all 10 bad answers both ways.
