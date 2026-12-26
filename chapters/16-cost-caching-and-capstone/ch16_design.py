"""The cost and the reach of the capstone, computed before any call.

    python chapters/16-cost-caching-and-capstone/ch16_design.py

The agents are built for real, from the generator instead of a workspace. How often a model calls a tool and how much it
writes are assumptions, printed with the result. Characters divided by four are tokens.
"""

import json
import pathlib
import random
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / f) for f in ("shared", "datagen", "questions")] + [str(pathlib.Path(__file__).parent)]

import business_facts  # noqa: E402
import capstone_arms  # noqa: E402
import final_set  # noqa: E402
import raw_tables  # noqa: E402
import texts  # noqa: E402
from ctxlab import config, measuring, stats  # noqa: E402

TOKEN_BUDGET, RESERVE = 1_200_000, 60_000
PATH = {"data": ["sql", "sql"], "policy": ["search"], "both": ["search", "sql", "sql"],
        "none": ["search", "sql"]}                             # assumed tool calls, one repaired query included
WRITES = {"request": 250, "answer": 350}                       # assumed tokens per reply, reasoning included
SQL_RESULT = 60                                                # assumed tokens of a query result


class PaperSpark:
    """Answers the three statements that building an agent needs."""

    def sql(self, text):
        self.text = text
        return self

    def collect(self):
        text = self.text
        if text == "SHOW CATALOGS":
            return [(config.CATALOG,)]
        if text.startswith("DESCRIBE"):
            schema, table = text.split()[3].split(".")[1:]
            if table in business_facts.METRIC_VIEWS:           # the YAML is about as long as its description
                return [(json.dumps({"table_name": table, "columns": [], "comment": business_facts.METRIC_VIEWS[table]}),)]
            about, notes = business_facts.COMMENTS[table] if schema == "documented" else (None, {})
            columns = [c.split(" ") for c in raw_tables.SCHEMAS[table].split(", ")]
            return [(json.dumps({"table_name": table, "comment": about, "columns": [
                {"name": n, "type": {"name": t.split("(")[0]}, "comment": notes.get(n)} for n, t in columns]}),)]
        documents = {d["doc_id"]: d for d in texts.document_rows()}
        return [(c["chunk_id"], c["chunk_text"], documents[c["doc_id"]]["updated_date"],
                 documents[c["doc_id"]]["superseded_on"]) for c in texts.chunk_rows()]


def words_in_common(query):
    """A stand-in for the search by meaning: all chunks, those with more words of the query first."""
    wanted = set(query.lower().split())
    chunks = [{"chunk_id": c["chunk_id"], "text": c["chunk_text"]} for c in texts.chunk_rows()]
    return sorted(chunks, key=lambda c: -len(wanted & set(c["text"].lower().split())))


def tokens_of(agent, q):
    """(prompt tokens, output tokens) of one question, all calls together."""
    specs = json.dumps([t.spec() for t in agent.tools.values()])
    prompt = (len(agent.instructions) + len(specs) + len(q["question"])) / 4
    total = 0
    for step in PATH[q["kind"]]:
        total += prompt
        if step == "search":
            found = agent.tools["search_documents"].function(query=q["question"])
            prompt += len(json.dumps(found, ensure_ascii=False)) / 4
        else:
            prompt += SQL_RESULT
        prompt += WRITES["request"] / 2                        # the arguments go back in, the reasoning does not
    calls = len(PATH[q["kind"]])
    return round(total + prompt), calls * WRITES["request"] + WRITES["answer"]


def estimate(questions):
    """{arm: {answers, prompt, output}} for these questions."""
    spark = PaperSpark()
    made = capstone_arms.arms(spark, config.Places(spark), words_in_common, capstone_arms.load())
    out = {}
    for arm, make in made.items():
        used = [tokens_of(make(None), q) for q in questions if q["kind"] in capstone_arms.KINDS[arm]]
        out[arm] = {"answers": len(used), "prompt": sum(u[0] for u in used), "output": sum(u[1] for u in used)}
    return out


def power(templates, changed, difference, together=0.5, runs=1000, seed=3):
    """The chance that the test AND the interval of templates both see a true difference.

    `templates` are their sizes. `together` is the share of questions that change as their template does."""
    rng, found = random.Random(seed), 0
    gain, loss = (changed + difference) / 2, (changed - difference) / 2
    outcome = lambda: rng.choices((1, -1, 0), (gain, loss, 1 - changed))[0]            # noqa: E731
    for run in range(runs):
        changes, clusters = [], []
        for number, size in enumerate(templates):
            common = outcome()
            changes += [common if rng.random() < together else outcome() for _ in range(size)]
            clusters += [number] * size
        a, b = [c == -1 for c in changes], [c == 1 for c in changes]
        if stats.mcnemar_exact(*stats.discordant(a, b)) < 0.05:
            found += stats.cluster_bootstrap(a, b, clusters, draws=300, seed=run)[1] > 0
    return found / runs


def sizes(questions):
    """How many questions each template has."""
    names = [q["template_id"] for q in questions]
    return [names.count(n) for n in dict.fromkeys(names)]


STAGES = {"final": ("baseline", "improved"), "ablations": ("without_facts", "without_rules"),
          "one_day": ("baseline", "improved")}


def questions_of(stage):
    return final_set.one_day() if stage == "one_day" else final_set.final_questions()


if __name__ == "__main__":
    print("final questions, fingerprint", final_set.fingerprint(final_set.final_questions()))
    for stage, wanted in STAGES.items():
        lines = {a: v for a, v in estimate(questions_of(stage)).items() if a in wanted}
        print(f"\n{stage}: {sum(v['prompt'] + v['output'] for v in lines.values()):,} tokens")
        for arm, v in lines.items():
            print(f"  {arm:15}{v['answers']:4} answers {v['prompt']:9,} in {v['output']:8,} out"
                  f"{(v['prompt'] + v['output']) / v['answers']:8,.0f} per answer")
    print("\nresults that differ   exact test sees   chance to see 15, 20, 25, 30 points, templates counted")
    for stage in ("final", "one_day"):
        for changed in (0.30, 0.40, 0.50):
            chances = [power(sizes(questions_of(stage)), changed, d) for d in (0.15, 0.20, 0.25, 0.30)]
            print(f"  {stage:9}{changed:5.0%}"
                  f"{measuring.smallest_difference(len(questions_of(stage)), changed):10} points      ",
                  "  ".join(f"{c:4.0%}" for c in chances))
