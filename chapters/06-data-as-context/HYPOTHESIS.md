# Experiment of Chapter 6: written before the first run

Written on 26 December 2026, before any model had answered any question of the bank.

## Question

A model writes SQL over tables with short names and codes. Does it help to give it the business facts,
and does it matter where they are: in column comments, in metric views, or pasted in the prompt?

## Arms

Every arm has the same instructions, the same table and column names and types, and the same questions.

| Arm | What is added |
|---|---|
| `schema_only` | nothing |
| `comments` | the comments on tables and columns, as stored in Unity Catalog |
| `metric_views` | four metric views: names, dimensions, measures, their comments, and how to query them |
| `pasted_facts` | the same facts as plain sentences |
| `placebo` | text about tent care and boots, as long as the pasted facts |

## Hypotheses

1. `comments`, `metric_views` and `pasted_facts` each beat `schema_only`.
2. `placebo` does not beat `schema_only`: more text alone does not help.
3. The place does not matter: `comments` and `metric_views` differ from `pasted_facts` by less than the
   smallest difference that matters.

## Smallest difference that matters

15 points for facts against no facts. 10 points between two places.

## Outcome

A question counts as right for an arm if more than half of its repetitions are right. On a question the
data cannot answer, the right answer is a refusal. The scorer compares the rows of the model's query
with the rows of the truth query (rules in `shared/ctxlab/scoring.py`).

Also reported: accuracy over all answers, questions right in every repetition, use of `sales_export`,
refusals, prompt tokens, seconds.

## Tests

Exact McNemar on the questions where two arms disagree. The interval of the difference draws whole
templates, because questions from one template are not independent. Seven comparisons per model:
the four other arms against `schema_only`, the two other places against `pasted_facts`, and `comments`
against `metric_views`. The full run corrects for them with Holm's method.

## The pilot

30 questions of the `dev` split, two models, three repetitions, temperature 0.7. The pilot does not test
the hypotheses. It gives the share of questions that change result between two arms, and from that the
size of the full run. If an arm is at 0% or 100%, it cannot do that job, and the text says so.

The questions of the split `heldout` are not used.

---

# Changes after the pilot, before the full run

Written on 26 December 2026, after the pilot (502 answers, 508,136 tokens) and before any answer of the full
run. Everything above is as it was before the first run. The three hypotheses, the smallest differences that
matter, the outcome and the arms have not changed. No model has answered a `heldout` question so far.

The code of the pilot is commit `8f10368`. Its answers are in `results/pilot-answers.csv`, under the experiment
name `ch06-pilot` in the workspace. The full run is called `ch06-full`. The two are never added together.

## The facts were not equal

| Change | Why |
|---|---|
| Pasted facts now also say: one row per what, at most one refund per order, which columns join, list price in dollars, stars from 1 to 5 | The first two, the price and the stars were in the comments only |
| Comments now say which columns join | The keys were in the catalog, but the prompt never showed them |
| Metric views now give the source column and its codes next to each word (`settled ... S ... in ord_hdr.sts`), the formula of gross revenue, and one row per what | A question the views do not cover sends the model to the raw tables. There it lacked facts that the other two arms had |
| Every fact has an id. `tests/test_equal_facts.py` looks for it in the prompt of each arm, and fails on a sentence without an id | The old test compared words in lists, and could not see a fact that only one list had |

What is still different, on purpose: the metric views do not say how tickets are timed, what one row of
products, tickets and reviews is, how tables join, that list prices are in dollars, and how ratings are counted
(`NOT_IN_METRIC_VIEWS` in `datagen/business_facts.py`, with reasons). No question of the bank is labelled as
needing one of them. The views also do more than state facts: they join, filter and convert. A result for them is a
result for the whole package.

The placebo has a fixed number of words, 465, estimated to be as many tokens as the longer facts.

## The questions

**Weak questions.** A question is weak if a plausible wrong query returns the right answer. `questions/mistakes.py`
makes the wrong queries from the truth query by rule: no status filter, the UTC day, cents read as dollars, no
discount, refunds ignored or taken off the wrong day, a refund counted once per line, no `DISTINCT`, an unread
code, and the stale table. Each is tried alone, then the ones that can go together all at once.

`dev`, changed by hand after seeing the pilot:

- `orders_on_day-2` is out, and 7 March is new. January is out of `net_revenue_month`, `revenue_channel_month`
  and `discounts_given`. Numbers of removed questions are not used again.
- `top_product_units`, `top_customer`, `top_three_cities` and `signups_who_bought` are replaced by
  `top_product_with_units`, `customers_over_amount`, `top_cities_with_revenue` and `signups_with_orders`.
- `customers_with_tickets` is now `medium`: it needs the state codes. The question is the same.

**Harder questions.** One arm got 30 of 30 in the pilot. We wrote 18 new templates with longer chains, ratios and
comparisons over time. All 18 were written before a random draw gave 6 to `dev` and 12 to `heldout`, one third as
before. A second query over the raw tables confirms every truth of the 18.

**What changed in `heldout`:**

- The 35 old templates and their 197 questions are word for word the same. Six of these templates have the extra
  label `state`, and one of them moved from `easy` to `medium` with it. Labels are not used for scoring.
- 12 new templates, 78 questions. Two of them were rewritten after the draw, and one got more parameters, because
  the rule for weak questions rejected most of their questions. We saw question numbers and the kind of mistake,
  not the answers.
- 30 weak questions are left out of the run: 13 old, 17 new. They are listed in `questions/weak.json`. The rule ran
  over all of them in the same way. One template, `top_category_gross`, has no question left. The pilot gave us the
  idea of the rule, but no model result decided which question it removes.

## The design

| | Planned before | Full run |
|---|---|---|
| Questions | not fixed; all 197 of `heldout` would cost 2.0 million tokens per repetition | 91: two from each of 46 templates, one where only one is left |
| Repetitions | three in the pilot | one |
| gpt-oss-120b | five arms | five arms |
| qwen3-next-80b | five arms | `schema_only`, `metric_views`, `pasted_facts` |
| Limit | none | 980,000 tokens, so that pilot and full run stay below 1.5 million |

- **One repetition.** In the pilot 5 of 200 repeated cells changed result. With one repetition, "right in more than
  half of the repetitions" means that the one answer is right.
- **Two questions per template.** Questions of one template rise and fall together, so a third one adds about one
  point of precision and costs 50% more.
- **Two arms less for the second model.** In the pilot its comments and pasted facts gave the same result on all 30
  questions, and its placebo changed one. So hypothesis 1 for comments, and hypothesis 2, rest on one model.

## Tests

Seven comparisons for the first model and three for the second. Holm's correction is applied inside each model.
A difference counts only if the corrected p-value is below 0.05 **and** the interval that draws whole templates
leaves out zero. The second condition is new: McNemar's test alone treats questions of one template as independent.

Hypothesis 3 is supported only if the whole interval lies between -10 and +10 points. An interval that includes
zero and is wider than that means "we cannot tell".

## What this run can detect

`budget.py` computes it with 80% power, from the pilot's share of changed questions and its clustering. The
right-hand column is for the strictest step of Holm's correction.

| Comparison | gpt-oss-120b | qwen3-next-80b | with Holm |
|---|---|---|---|
| no facts against facts, three places | 20 to 27 points | 22 to 24 | 25 to 33 |
| comments against metric views | 21 | not run | 26 |
| pasted facts against comments | 15 | not run | not detectable |
| pasted facts against metric views | the pilot cannot size it (ceiling) | 29 | 34 |

- The pilot saw 27 to 53 points for facts against no facts. Differences of that size will probably show. **A true
  difference of 15 points, our smallest that matters, may well be missed.**
- **Hypothesis 3 will most likely stay open.** Ten points between two places are out of reach.
- These sizes come from 30 easier questions. The full run prints the shares it really saw.
