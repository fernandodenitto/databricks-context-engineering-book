# Experiment 3: written before the first run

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
