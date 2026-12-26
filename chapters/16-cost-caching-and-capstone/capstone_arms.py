"""The two agents of the capstone, and two ablations.

    baseline         the agent of Chapter 2, with a rule for the answer line, and temperature 0
    improved         the same agent, with the choices in choices.json
    without_facts    `improved` without the business facts
    without_rules    `improved` without the rules of work

Model, tools, steps, options and answer line are the same in all four. `improved` is built from the file, so a
changed entry changes the agent. `setup` records the values, also those that no prompt shows, and the notebook refuses to
mix answers of two setups.
"""

import json
import pathlib

import business_facts
from ctxlab import config, notebook, ranking, tools
from ctxlab.agent import Agent

FILE = pathlib.Path(__file__).with_name("choices.json")
TODAY = "2026-06-30"                       # the last day of the shop's data
OPTIONS = {"max_tokens": 4000, "temperature": 0.0}

ANSWER_LINE = """- End with one more line: ANSWER: and then only the value. Write numbers in digits.
- If neither the tables nor the documents hold the answer, write ANSWER: NOT IN THE SOURCES"""

WORK_RULES = """## How to work
- First decide where the answer is: in a document, in the tables, or in both.
- If a rule of the shop decides which rows count, find the rule in the documents
  before you write the query.
- Let run_sql do the arithmetic.
- Before you answer, check that the passage or the columns speak about the thing the
  question asks for. Something similar is not an answer."""

HOW_TO_QUERY = """Query a metric view like a table. Wrap every measure in MEASURE() and group by the dimensions you
select. Do not put MEASURE() inside another aggregate. Example:
SELECT order_month, MEASURE(net_revenue) FROM sales_metrics GROUP BY order_month"""


# --------------------------------------------------------------------------------- the file
def load(path=FILE):
    """{name: entry}. A wrong value, or a decision without evidence, stops here."""
    entries = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    for e in entries:
        if e["value"] not in e["options"]:
            raise ValueError(f"{e['name']}: {e['value']!r} is not one of {e['options']}")
        if e["status"] not in ("open", "decided"):
            raise ValueError(f"{e['name']}: the status is open or decided, not {e['status']!r}")
        if e["status"] == "decided" and not e["evidence"]:
            raise ValueError(f"{e['name']}: decided without evidence")
    return {e["name"]: e for e in entries}


def still_open(choices):
    """The deciding entries that no result supports yet. The final run needs an empty list."""
    return [e["name"] for e in choices.values() if e["deciding"] and e["status"] == "open"]


# --------------------------------------------------------------------------------- the parts
def data_text(spark, places, facts):
    """(schema for run_sql, what the instructions say about the data)."""
    bare, documented = places.name("bare"), places.name("documented")
    if facts == "comments":
        return documented, tools.table_list(spark, documented, comments=True)
    if facts == "metric_views":
        views = [notebook.describe(spark, f"{documented}.{v}") for v in business_facts.METRIC_VIEWS]
        return documented, "\n\n".join([tools.table_list(spark, documented),
                                        *map(notebook.metric_view_as_text, views), HOW_TO_QUERY])
    parts = [tools.table_list(spark, bare)]
    if facts == "pasted_facts":
        parts.append(business_facts.glossary())
    return bare, "\n\n".join(parts)


def document_search(spark, knowledge, by_meaning, how, old, k=3):
    """The search of `improved`. `by_meaning` must return all chunks, closest first."""
    rows = spark.sql(f"SELECT c.chunk_id, c.chunk_text, d.updated_date, d.superseded_on FROM {knowledge}.chunks c "
                     f"JOIN {knowledge}.documents d ON d.doc_id = c.doc_id ORDER BY c.chunk_id").collect()
    chunks = [dict(zip(("chunk_id", "text", "updated_date", "superseded_on"), tuple(r))) for r in rows]
    if old == "hidden":
        chunks = [c for c in chunks if ranking.valid_on(c, TODAY)]
    allowed, by_words = {c["chunk_id"] for c in chunks}, ranking.keyword_search(chunks)

    def search(query):
        found = [c for c in by_meaning(query) if c["chunk_id"] in allowed]
        if how == "both":
            found = ranking.fuse(found[:20], by_words(query)[:20])
        return found[:k]
    return search


# --------------------------------------------------------------------------------- the arms
def arms(spark, places, by_meaning, choices):
    """{arm: a function that puts a fresh agent around a model}. Nothing here calls a model."""
    knowledge = places.name("knowledge")

    def agent(facts, rules, search, how, old):
        schema, data = data_text(spark, places, facts)
        parts = [tools.INSTRUCTIONS + "\n" + ANSWER_LINE, WORK_RULES if rules == "rules" else None, data]
        text, kit = "\n\n".join(p for p in parts if p), tools.make_tools(spark, schema, search)

        def around(model):
            made = Agent(model, text, kit, max_steps=6, **OPTIONS)
            made.setup = {"data_facts": facts, "work_rules": rules, "ranking": how, "old_documents": old}
            return made
        return around

    value = {name: entry["value"] for name, entry in choices.items()}
    facts, rules = value["data_facts"], value["work_rules"]
    how, old = value["ranking"], value["old_documents"]
    better = (document_search(spark, knowledge, by_meaning, how, old), how, old)
    out = {"baseline": agent("none", "none", lambda query: by_meaning(query)[:3], "meaning", "searchable"),
           "improved": agent(facts, rules, *better)}
    if facts != "none":
        out["without_facts"] = agent("none", rules, *better)
    if rules != "none":
        out["without_rules"] = agent(facts, "none", *better)
    return out


KINDS = {"baseline": ("data", "policy", "both", "none"), "improved": ("data", "policy", "both", "none"),
         "without_facts": ("data", "both"), "without_rules": ("both", "none")}
