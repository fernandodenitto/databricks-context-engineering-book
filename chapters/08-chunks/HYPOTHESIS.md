# Experiment of Chapter 8: written before the first run

Written on 26 December 2026, before any embedding model had seen these documents.

To test the code we ran it once with word counts in place of embeddings. With that stand-in the arms with small
chunks had a lower nDCG@10, and a higher or similar recall in a fixed number of words. We had seen this when we
wrote the hypotheses. It is not a result: it says nothing about an embedding model.

## Question

The same documents are cut in different ways. Which cut lets a search find the text that answers a question? Does
cutting at headings beat a fixed size? Does overlap help?

## Documents and labels

The nine documents of the setup are too short: the longest has 366 words, so a chunk of usual size holds a whole
document. `datagen/long_documents.py` makes 40 longer ones, 70,696 words in all: workshop manuals (many short
sections), trip handbooks (sections longer than a chunk), supply agreements (short clauses), meeting notes (no headings).

352 questions: 320 ask for one fact, 32 compare a fact in two documents. A label is the place of the fact in the source
document, first and last character. It knows nothing about chunks.

## Arms

Every chunk gets the title of its document in front, in every arm. No chunk has more than 400 words, about 500 tokens.

| Arm | How it cuts | Chunks | Mean words |
|---|---|---|---|
| `fixed` | every 400 words | 198 | 357 |
| `fixed_overlap` | the same, and repeats the last 60 words (15%) | 221 | 369 |
| `fixed_matched` | every 158 words, the mean size of `headings` | 470 | 150 |
| `headings` | at every heading; a longer section into paragraph groups | 448 | 158 |
| `paragraphs` | whole paragraphs, joined up to 400 words | 214 | 330 |

`fixed_matched` is a control. `headings` makes smaller chunks than `fixed`, so a difference between those two could come
from the size alone. `headings` against `fixed_matched` compares the places of the cuts at about equal size.

## Hypotheses

1. `headings` beats `fixed`.
2. `fixed_overlap` differs from `fixed` by less than the smallest difference that matters.
3. `headings` beats `fixed_matched`: the place of the cut matters, not only the size.
4. `paragraphs` beats `fixed`.

## Smallest difference that matters

0.05 of nDCG@10.

## Outcome

nDCG@10. A chunk earns the share of the labelled text it holds and that no better-ranked chunk has shown. The best
possible order is the same for all arms: each label whole, in the first places.

Also reported, without a test:

- recall@10: share of the labelled text in the first ten chunks;
- `whole`: share of the labels that sit unbroken in one of the first ten chunks;
- `recall_budget`: share of the labelled text in the best chunks that fit in 1,200 words. Ten chunks of 400 words are
  more than twice the text of ten chunks of 158. If this measure and nDCG@10 disagree, the text says so and
  names no winner;
- chunks stored, and all measures per family of documents.

## Tests

Four comparisons of nDCG@10, one per hypothesis, corrected with Holm's method. The test is a sign-flip test on the 32
kinds of question, because questions of one kind share their wording. The interval draws whole kinds again.
Hypothesis 2 holds only if the whole interval lies within 0.05 of zero.

## Sizes

- **Pilot:** 60 questions. It tests nothing. It gives the spread of the differences and shows whether an arm is at the
  floor or the ceiling.
- **Full run:** the other 292 questions. It uses the same vectors, so it costs no further call.

The number of questions is fixed. If the pilot shows a spread that hides 0.05, the run is made, and the text gives the
difference it could see.

## What the full run can detect

With 80% power, one comparison at 5%, if the standard deviation of the paired differences is 0.30: 0.05 if the
questions are independent, 0.06 if the kinds cost a design effect of 1.5. At the hardest step of Holm's method: 0.06 and
0.07. The 0.30 is an assumption. The notebook computes these numbers again from the pilot.

In the meeting notes `headings` and `paragraphs` cut in the same places, because there are no headings.

---

# Changes before the first run

Written on 26 December 2026. Nothing has run: no embedding model has seen these documents. The text above stays as it
was written. Where the two differ, this section counts. The changes come from counting words and from two searches
without a model, described below. The stand-in with word counts played no part in them.

## What was wrong

- **nDCG@10 favors large chunks.** A document has about five chunks of 400 words or eleven small ones. A search that
  finds the right document and then guesses got 0.62 with `fixed` and 0.41 with `headings`. Hypothesis 1 would have
  started 0.2 behind.
- **recall@10 was at its ceiling:** the same guessing search got 1.00 in the three arms with large chunks.
- 30 chunks of `headings` held only the title of a document.
- `fixed_matched` had the size of `headings` overall, but in no single family.
- No fact was longer than the overlap, so overlap protected all of them.
- Later pieces of a long section had lost their heading, and 50 chunks of `paragraphs` ended with the next heading.

## Outcome that decides

`recall_800w`: the share of the labelled text in the first 800 words the search returns. All words count, titles and
repeated headings too. The chunk that crosses the line is cut there. So every arm may show the same amount of text.

Two budgets are reported beside it, without a test: 400 and 1,600 words. 800 decides because it is the smallest of the
three with which a perfect search finds everything in every arm (0.99 or more). nDCG@10, recall@10 and `whole` are
reported too and decide nothing.

Beside every score stands the score of the guessing search. All 352 questions:

| Arm | 400 words | **800 words** | 1,600 words | nDCG@10 | recall@10 | Perfect search, 400 | Perfect search, 800 |
|---|---|---|---|---|---|---|---|
| `fixed` | 0.24 | **0.48** | 0.82 | 0.59 | 0.99 | 0.94 | 0.99 |
| `fixed_overlap` | 0.24 | **0.46** | 0.79 | 0.59 | 0.98 | 0.96 | 1.00 |
| `fixed_matched` | 0.23 | **0.47** | 0.81 | 0.41 | 0.83 | 0.98 | 1.00 |
| `headings` | 0.23 | **0.46** | 0.82 | 0.41 | 0.83 | 0.98 | 1.00 |
| `paragraphs` | 0.24 | **0.48** | 0.81 | 0.58 | 0.99 | 0.95 | 1.00 |

If the pilot shows two arms above 0.95 at 800 words, the questions are too easy for this budget. The full run is made
all the same, the deciding budget stays, and the text says that the test could not separate the arms.

## Documents

8 of the 32 kinds of fact are now long, 87 to 109 words, two in each family. 41 of these 80 facts run over two
paragraphs. The overlap is 60 words, so it cannot protect them all. 76,038 words in 40 documents. The sentence with "A
end cap" is corrected.

## Arms

Sizes now count every word of a chunk, title included.

| Arm | Chunks | Mean words | Facts cut | Long facts cut |
|---|---|---|---|---|
| `fixed` | 212 | 363 | 7% | 16% |
| `fixed_overlap` | 237 | 375 | 2% | 7% |
| `fixed_matched` | 424 | 184 | 21% | 56% |
| `headings` | 424 | 185 | 2% | 6% |
| `paragraphs` | 224 | 344 | 3% | 11% |

- `headings`: a title without text joins the first section. Every later piece of a long section repeats the heading.
- `paragraphs`: a heading stays with the paragraph below it.
- `fixed_matched`: the size is chosen per family, so that the mean is that of `headings` in the same family.

| Mean words | Manuals | Agreements | Handbooks | Notes |
|---|---|---|---|---|
| `headings` | 113 | 93 | 289 | 334 |
| `fixed_matched` | 112 | 93 | 289 | 334 |

## Hypotheses and tests

Hypotheses 1, 3 and 4 stay, now about `recall_800w`. They are three tests, corrected with Holm's method.

Hypothesis 2 is not tested for a difference. "Overlap makes no difference that matters" is said only if the whole 95%
interval, drawn over whole kinds of question, lies within the margin. In every other case the numbers only describe.

## Smallest difference that matters

0.10 of `recall_800w`: one more question in ten gets its answer into the same number of words. The old 0.05 belonged to
another measure. A share that is mostly 0 or 1 also spreads more than nDCG, and with 292 questions we could not
see 0.05.

## What the full run can detect

292 questions, 80% power. The spread of the paired differences is an assumption that the pilot replaces. For two
searches that guess independently it is 0.61 to 0.67, and two real searches should disagree less than that.

| Standard deviation | Design effect | One test | Hardest step of Holm | Overlap confirmed if it has no effect |
|---|---|---|---|---|
| 0.30 | 1.5 | 0.06 | 0.07 | 99% |
| **0.40** | **1.5** | **0.08** | **0.09** | **87%** |
| 0.50 | 1.5 | 0.10 | 0.12 | 59% |
| 0.60 | 1.5 | 0.12 | 0.14 | 28% |

The row with 0.40 is the plan. From 0.50 on, the run cannot reliably see 0.10 in all three tests, and the text says so.

## After an independent check, 26 December 2026, still before the first run

One calculation changed. Documents, questions, arms, deciding measure, margin and tests stay as they are.

- **The pilot gives the spread, not the design effect.** The notebook took both from the pilot. The pilot has about two
  questions per kind and the full run nine. The more questions of a kind there are, the more it costs that they move
  together, so the design effect of the pilot is too small for the full run, and with two per kind it is mostly noise.
  Until the full run the notebook now uses the planned 1.5. The full run uses its own.
- **What the checker saw.** To test this, a search by weighted word counts, without a model, ran over the questions. We
  looked only at the spread: standard deviations of 0.37 to 0.52, design effects of 0.7 to 1.9 with the 292 questions.
  `headings` against `fixed` had the largest, about 0.5 and 1.9. With such values one test sees 0.11 and not 0.10, so
  hypothesis 1 may stay open. The number of questions stays, and the text will say what the run could see.
