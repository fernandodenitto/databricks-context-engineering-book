# Chapter 9: written before the first call of a model

Written on 26 December 2026. The results with words alone were known. No vector and no verdict existed.

## Two descriptions, no test

37 questions are too few for a test between search methods: 25 have an answer, and 20 of them are found in the first
three chunks by words alone. So nothing here is "significant" and no winner is declared. We write down what we expect, to
see where we are wrong.

1. **Vectors find more of the questions in other words than words do** (words: 7 of 12 in the first three).
2. **Fusion loses none of the 13 questions in the same words.**
3. **No threshold on the vector score separates the questions with an answer from those without.** For words the best
   threshold takes 29 of 37 decisions right, chosen after seeing the labels.
4. **The judge says MISSING for most of the 12 questions without an answer, and ENOUGH for some of them.**

## How the judge is counted

The truth is whether the labeled sentence is in the three chunks, not whether the question has an answer somewhere. The
table has four cells, and all four are printed. An unreadable verdict is counted apart and never as MISSING.

## What it cannot show

One author, nine short documents, one embedding model, one judge, one repetition.
