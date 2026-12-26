"""Experiment of Chapter 12: which memories enter the prompt, what a run costs, and what it can detect.

    python chapters/12-memory/memory_arms.py          tokens per arm and power, without any model

An arm is a rule that picks some of a customer's memories. Everything else in the prompt is equal.
"""

import math
import pathlib
import random
import re
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / f) for f in ("shared", "datagen", "questions")]

import customer_memories  # noqa: E402
from ctxlab import measuring, text_experiment  # noqa: E402
from ctxlab.memory_store import as_element  # noqa: E402
from ctxlab.search import cosine  # noqa: E402

PILOT, FULL = range(1, 7), range(101, 141)               # numbers of customers, never mixed
ARMS = ("none", "semantic_3", "semantic_10", "semantic_30", "current_10", "structured")
FULL_ARMS = ARMS[1:]                                      # `none` runs in the pilot only
TOKEN_BUDGET = 1_400_000                                 # chat calls; the embeddings come on top
MAX_TOKENS = 4000

RULES = """You help the support staff of Lakeshore Outfitters, a gear shop in Denver, with one customer.
Answer the question from the notes under Memory. They come from earlier conversations.
- Each note starts with the day it was saved. If two notes disagree, the newer one counts.
- If the notes do not hold the answer, the answer is: not known
- Reply with one line, the number of the question and the value, such as: 1 = green"""

TOPIC_RULES = """You decide which notes about a customer are needed to answer a question.
The notes are filed under these topics:
{topics}
Name the topic that holds the answer, or up to three if you are unsure.
Reply with one line, such as: 1 = jacket_size, color"""


# ----------------------------------------------------------------------------- the choice
def by_meaning(question, memories, vectors, k):
    """The k memories whose vectors are closest to the question."""
    asked = vectors[question["question"]]

    def order(m):
        return -cosine(asked, vectors[m["text"]]), m["memory_id"]
    return sorted(memories, key=order)[:k]


def choose(arm, question, memories, vectors, topics):
    """The memories that one arm puts in the prompt, oldest first."""
    current = [m for m in memories if m["superseded_on"] is None]
    if arm == "none":
        found = []
    elif arm == "structured":
        named = topics[question["question_id"]]
        found = [m for m in current if m["topic"] in named]
    else:
        pool, k = arm.split("_")
        source = memories if pool == "semantic" else current
        found = by_meaning(question, source, vectors, int(k))
    return sorted(found, key=lambda m: m["memory_id"])


# ---------------------------------------------------------------------------- the prompts
def prompt(question, memories):
    return [{"role": "system", "content": f"{RULES}\n\n{as_element(memories)}"},
            {"role": "user", "content": f"1. {question['question']}"}]


def topic_tasks(customers):
    """One call per question: which topics does it need? The answers feed the arm `structured`."""
    listed = "\n".join(f"- {t}: {about}" for t, about in customer_memories.TOPICS.items())
    rules = TOPIC_RULES.format(topics=listed)
    return [_task(q, {"topics": [{"role": "system", "content": rules},
                                 {"role": "user", "content": f"1. {q['question']}"}]}, right_topic(q))
            for c in customers for q in c["questions"]]


def tasks(customers, vectors, topics):
    """One call per question and arm."""
    return [_task(q, {arm: prompt(q, choose(arm, q, c["memories"], vectors, topics)) for arm in ARMS}, q["truth"])
            for c in customers for q in c["questions"]]


def _task(question, prompts, truth):
    """The form that `text_experiment` expects. `position` carries the wording of the question."""
    return {"task_id": question["question_id"], "prompts": prompts,
            "questions": [{"question_id": question["question_id"], "kind": question["kind"],
                           "position": question["template"], "truth": truth}]}


def right_topic(question):
    """The topic that holds the answer. It is known from the wording of the question."""
    name = question["template"]
    return name if name in customer_memories.FACTS else name.split("_")[0]


def read_topics(rows):
    """{question_id: topics the model named}. Unknown names are dropped, at most three stay."""
    return {r["question_id"]: [t for t in dict.fromkeys(re.findall(r"[a-z_]+", (answer_of(r) or "").lower()))
                               if t in customer_memories.TOPICS][:3] for r in rows}


def of_these_prompts(rows, tasks):
    """The saved rows that answer the prompts as they are now. Answers to an older prompt do not count."""
    now = {(t["task_id"], arm): text_experiment.hash_of(p) for t in tasks for arm, p in t["prompts"].items()}
    return [r for r in rows if now.get((r["task_id"], r["arm"])) == r["prompt_hash"]]


# ---------------------------------------------------------------------------- the scoring
NUMBERS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven")
SAME = {**{word: str(n) for n, word in enumerate(NUMBERS, 1)}, "grey": "gray", "e mail": "email", "sms": "text message",
        "campervan": "camper van", "xl": "extra large"}
DECLINED = (r"not (?:known|stated|recorded|mentioned|specified|given|available|in the notes)\b|unknown\b|"
            r"no (?:information|notes?)\b|(?:do|does) not (?:say|hold|mention|contain|show|state)\b")
REMARK = r"\s*\((?![^)]*\bor\b)[^)]*\)\W*$"                               # brackets at the end
ASIDE = (r"[,;.]\s*(?:it |they |and )?(?:previously|formerly|earlier|before|was|were|used to|no longer|not|instead of)"
         r"\b.*$")


def answer_of(row):
    """The answer of a call. There is one question per call, so a reply of one line may lack the `1 =`."""
    lines = [line for line in (row.get("reply") or "").splitlines() if line.strip()]
    return row["answer"] or (lines[0].strip(" *`.") if len(lines) == 1 and row["status"] != "cut" else None)


def plain(text):
    """One spelling: lower case, spaces for hyphens, digits for numbers."""
    text = " ".join(text.translate(text_experiment.PLAIN).lower().replace("-", " ").split())
    return re.sub(r"\b(?:" + "|".join(SAME) + r")\b", lambda m: SAME[m[0]], text)


def outcome(question, answer):
    """right, stale (a value that used to be true), declined, other (a wrong value) or missing.

    A remark after the value does not count: `44 (before: 43)` is 44, `not known (a friend wears 38)` is declined.
    Only arms that show old notes and notes about relatives tempt a model to such remarks.

    Two answers count since the correction in HYPOTHESIS.md: the new camp food together with the old one, because a
    person can need both, and the place of the right trip when the question is where the customer slept."""
    if not answer:
        return "missing"
    text = re.sub(r"\d{4}-\d{2}-\d{2}", " ", answer.translate(text_experiment.PLAIN))     # the date of a note
    text = plain(re.sub(ASIDE, "", re.sub(REMARK, "", text), flags=re.IGNORECASE | re.DOTALL))
    named = set()
    for value in sorted(question["vocabulary"], key=len, reverse=True):   # "extra large" before "large"
        pattern = rf"(?<!\w){re.escape(plain(value))}(?!\w)"
        if re.search(pattern, text):
            named.add(value)
            text = re.sub(pattern, " ", text)
    if re.match(rf"\W*(?:{DECLINED})", text) or not named and re.search(rf"\b(?:{DECLINED})", text):
        found = "declined"
    elif not named:
        place = plain(question.get("place", ""))
        found = question["truth"] if place and re.fullmatch(rf"\W*(?:(?:at|in) )?{place}\W*", text) else "other"
    elif question.get("template") == "food" and named == {question["truth"], *question["stale"]} and " or " not in text:
        found = question["truth"]
    else:
        found = named.pop() if len(named) == 1 else "other"
    if found == question["truth"] or (found == "declined" and question["truth"] == "not known"):
        return "right"
    return "stale" if found in question["stale"] else "declined" if found == "declined" else "other"


def score(rows, customers):
    """The saved rows with `outcome`, and `right` and `stale` as 0 or 1."""
    questions = {q["question_id"]: q for c in customers for q in c["questions"]}
    scored = []
    for row in rows:
        result = outcome(questions[row["question_id"]], answer_of(row))
        scored.append({**row, "outcome": result, "right": result == "right", "stale": result == "stale"})
    return scored


def outcomes(rows, *keys):
    """Counts of each outcome per arm, or per any other keys."""
    table = []
    for values, members in sorted(text_experiment.group(rows, *(keys or ("arm",))).items()):
        count = Counter(r["outcome"] for r in members)
        table.append({**dict(zip(keys or ("arm",), values)), "answers": len(members),
                      "right_percent": round(100 * count["right"] / len(members), 1),
                      **{o: count[o] for o in ("right", "stale", "declined", "other", "missing")},
                      "prompt_tokens": round(sum(r["prompt_tokens"] for r in members) / len(members)),
                      "completion_tokens": round(sum(r["completion_tokens"] for r in members) / len(members))})
    return table


# ------------------------------------------------------------------- the search, on its own
def reach(customers, vectors, ks=(1, 3, 10, 30)):
    """For each kind and k: the share of questions whose needed memories are all found, and the
    share where an old version comes along. No chat model takes part."""
    table = []
    for kind in customer_memories.KINDS:
        if kind == "not_known":
            continue
        line = {"kind": kind}
        for k in ks:
            complete = old = total = 0
            for customer in customers:
                for q in (q for q in customer["questions"] if q["kind"] == kind):
                    found = by_meaning(q, customer["memories"], vectors, k)
                    complete += set(q["needs"]) <= {m["memory_id"] for m in found}
                    old += any(m["superseded_on"] and m["topic"] == q["template"] for m in found)
                    total += 1
            line[f"all_{k}"] = round(100 * complete / total)
            if kind == "updated":
                line[f"old_{k}"] = round(100 * old / total)
        table.append(line)
    return table


def covered(customers, vectors, k=10):
    """Questions whose needed memories are all among the first k. For these a longer list adds
    nothing but company: a loss can only come from the extra memories. A question that no memory
    answers needs none, so it always counts."""
    return {q["question_id"] for c in customers for q in c["questions"]
            if set(q["needs"]) <= {m["memory_id"] for m in by_meaning(q, c["memories"], vectors, k)}}


# --------------------------------------------------------------------------- the four tests
def compare(rows, enough):
    """One line per hypothesis. `enough` comes from `covered`. The unit is the wording of a question."""
    tests = [("1 too little", "semantic_3", "semantic_10", "right", rows),
             ("2 too much", "semantic_10", "semantic_30", "right", [r for r in rows if r["question_id"] in enough]),
             ("3 stale", "semantic_10", "current_10", "stale", [r for r in rows if r["kind"] == "updated"]),
             ("4 lookup", "current_10", "structured", "right", rows)]
    table = []
    for name, a, b, measure, part in tests:
        table += [{"test": name, "measure": measure, **line}
                  for line in text_experiment.compare(part, [(a, b)], measure, cluster="position")]
    return text_experiment.holm(table, [(a, b) for _, a, b, _, _ in tests])


def best_scores(customers, vectors):
    """[(kind, similarity of the best memory)]: could a threshold tell when nothing is known?"""
    found = []
    for customer in customers:
        for q in customer["questions"]:
            best = by_meaning(q, customer["memories"], vectors, 1)[0]
            found.append((q["kind"], round(cosine(vectors[q["question"]], vectors[best["text"]]), 3)))
    return found


def texts_to_embed(customers):
    """Every sentence and question, each once."""
    return list(dict.fromkeys([m["text"] for c in customers for m in c["memories"]]
                              + [q["question"] for c in customers for q in c["questions"]]))


def word_vectors(texts):
    """A stand-in for an embedding model, for rehearsals: one place per word, rare words count more.
    It finds the same words. It does not find the same meaning."""
    split = {t: re.findall(r"[a-z0-9]+", t.lower()) for t in texts}
    seen = Counter(w for words in split.values() for w in set(words))
    place = {w: i for i, w in enumerate(sorted(seen))}
    vectors = {}
    for text, words in split.items():
        vectors[text] = [0.0] * len(place)
        for word in words:
            vectors[text][place[word]] = 1 + math.log(len(texts) / seen[word])
    return vectors


# --------------------------------------------------------------------- the cost and the reach
# Characters per token, counted with the public tokenizer o200k_base: dates make the notes dearer.
RULES_RATIO, NOTES_RATIO = 4.3, 3.1
WRAPPING, OUTPUT_TOKENS = 80, 250                        # assumed; the pilot measures them


def tokens(messages):
    """Estimated prompt tokens of one call."""
    text = "\n".join(m["content"] for m in messages)
    notes = sum(len(line) for line in text.splitlines() if line.startswith("- [20"))
    return (len(text) - notes) / RULES_RATIO + notes / NOTES_RATIO + WRAPPING


def estimate(customers):
    """{arm: estimated prompt tokens of one call}, with the stand-in search and the right topics."""
    vectors = word_vectors(texts_to_embed(customers))
    topics = {q["question_id"]: [right_topic(q)] for c in customers for q in c["questions"]}
    every = tasks(customers, vectors, topics)
    sizes = {arm: sum(tokens(t["prompts"][arm]) for t in every) / len(every) for arm in ARMS}
    asked = topic_tasks(customers)
    return {"topics": sum(tokens(t["prompts"]["topics"]) for t in asked) / len(asked), **sizes}


def power(templates, difference, changed, alpha, together=0.0, runs=400, draws=600, seed=1):
    """Share of simulated full runs in which the sign-flip test finds `difference`.

    `templates` has one entry per question. With `together` above 0, that share of the questions of
    one wording moves as one."""
    rng, found, loses = random.Random(seed), 0, (changed - difference) / 2

    def draw():
        u = rng.random()
        return -1 if u < loses else 1 if u < changed else 0

    for run in range(runs):
        common = {t: draw() for t in sorted(set(templates))}   # sorted: the same result in every run
        moved = [common[t] if rng.random() < together else draw() for t in templates]
        found += sum(moved) > 0 and text_experiment.sign_flip(moved, templates, draws, seed + run) <= alpha
    return found / runs


if __name__ == "__main__":
    customers = [customer_memories.make_customer(n) for n in FULL]
    pilot = [customer_memories.make_customer(n) for n in PILOT]
    sizes, total = estimate(customers), 0
    n_pilot, n_full = (sum(len(c["questions"]) for c in part) for part in (pilot, customers))
    print(f"{'arm':<14}{'prompt':>8}{'pilot':>10}{'full':>12}   (with {OUTPUT_TOKENS} tokens per answer)")
    for arm, size in sizes.items():
        cost = [round((size + OUTPUT_TOKENS) * n) for n in (n_pilot, n_full if arm != "none" else 0)]
        total += sum(cost)
        print(f"{arm:<14}{size:>8,.0f}{cost[0]:>10,}{cost[1]:>12,}")
    texts = texts_to_embed(pilot + customers)
    embedding = round(sum(map(len, texts)) / RULES_RATIO)
    print(f"chat {total:,}, embeddings {embedding:,} for {len(texts):,} texts, together {total + embedding:,}")
    every = [q for c in customers for q in c["questions"]]
    for name, asked, tests in (("all questions (1 and 4)", every, 4),
                               ("two of three questions (2)", [q for i, q in enumerate(every) if i % 3], 4),
                               ("updated facts (3)", [q for q in every if q["kind"] == "updated"], 4)):
        names = [q["template"] for q in asked]
        print(f"\n{name}: {len(names)} questions, {len(set(names))} wordings. Power at 5% / at 5%/{tests}")
        for together in (0.0, 0.3):
            for changed in (0.2, 0.3):
                line = [f"{100 * d:.0f} points: {power(names, d, changed, 0.05, together):.0%} / "
                        f"{power(names, d, changed, 0.05 / tests, together):.0%}" for d in (0.10, 0.15, 0.20)]
                print(f"  changed {changed:.0%}, moving together {together:.0%}:  " + "   ".join(line))
        print("  if independent, detected with 80% power:",
              {changed: measuring.smallest_difference(len(names), changed) for changed in (0.1, 0.2, 0.3)})
