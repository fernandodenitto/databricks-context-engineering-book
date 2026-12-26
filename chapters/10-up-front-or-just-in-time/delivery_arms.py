"""One small table, delivered in two ways, and the questions about it.

    python chapters/10-up-front-or-just-in-time/delivery_arms.py
"""

import pathlib
import re
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / folder) for folder in ("shared", "datagen")]

import shop  # noqa: E402
from ctxlab.agent import Agent, Tool, ToolError  # noqa: E402
from ctxlab.models import ModelUnavailable  # noqa: E402
from ctxlab.sql import _code_only, run_read_only  # noqa: E402
from ctxlab.tools import text_parameter  # noqa: E402

TABLE = "units_by_month"
COLUMNS = "product_name STRING, category STRING, month STRING, units INT"
MONTHS = [f"2026-0{m}" for m in range(1, 7)]
MAX_TOKENS, MAX_STEPS = 2000, 4

ABOUT = """## Tables
TABLE units_by_month: units sold per product and month, settled orders only. One row for
every product and month from 2026-01 to 2026-06.
  product_name STRING  such as Ridgeline 2P Tent
  category STRING      Apparel, Camping, Footwear, Gear, Hiking or Water
  month STRING         such as 2026-03
  units INT            units sold in that month"""

TASK = """You answer questions about the sales of Lakeshore Outfitters, a gear shop in Denver.
Use only the table units_by_month.
End with one line: ANSWER: and then only the number or the name."""


def table_rows():
    """120 rows: 20 products and 6 months."""
    data, sold = shop.generate_shop(), Counter()
    orders = {o["order_id"]: o for o in data["orders"]}
    for line in data["order_lines"]:
        order = orders[line["order_id"]]
        if order["status"] == "settled":
            sold[line["product_id"], f"{order['order_date']:%Y-%m}"] += line["quantity"]
    return [(name, category, month, sold[pid, month])
            for pid, name, category, _, _ in shop.PRODUCTS for month in MONTHS]


# ------------------------------------------------------------------------------- the two arms
def as_csv(rows):
    """The rows as text, with a header."""
    header = [c.split(" ")[0] for c in COLUMNS.split(", ")]
    return "\n".join(",".join(str(v) for v in row) for row in [header, *rows])


def pasted_table(model, rows):
    """All rows are in the instructions. There is no tool and one model call."""
    text = "\n\n".join([TASK, ABOUT, "The whole table:\n" + as_csv(rows)])
    return Agent(model, text, [], max_steps=1,
                 max_tokens=MAX_TOKENS, temperature=0)


def query_tool(model, run_query):
    """The same description and no rows. The model asks for what it needs."""
    tool = Tool("run_sql",
                "Run one read-only Databricks SQL SELECT on units_by_month.",
                text_parameter("query", "One SELECT statement"), run_query)
    return Agent(model, "\n\n".join([TASK, ABOUT]), [tool], max_steps=MAX_STEPS,
                 max_tokens=MAX_TOKENS, temperature=0)


def tables_in(code):
    """Every name after FROM or JOIN, also in a list with commas."""
    one = r"[\w.]+(?:\s+(?:AS\s+)?(?!JOIN\b)\w+)?"
    lists = re.findall(rf"\b(?:FROM|JOIN)\s+({one}(?:\s*,\s*{one})*)", code, re.IGNORECASE)
    return [item.split()[0] for names in lists for item in names.split(",")]


def make_query(spark, schema):
    """The function behind the tool. It reads one table and no other."""
    def run_sql(query):
        query = query.strip().rstrip("; \n")
        code = _code_only(query.replace("`", ""))
        own = {n.lower() for n in re.findall(r"(\w+)\s+AS\s*\(", code, re.IGNORECASE)} | {TABLE}
        for name in tables_in(code):
            if name.lower() not in own:
                raise ToolError(f"There is no table {name}. Read only {TABLE}.")
        try:
            found = run_read_only(spark, query, schema, max_rows=121)
        except Exception as error:
            if "daily limit" in str(error):              # the day is over: no failure of this arm
                raise ModelUnavailable(str(error)[:300]) from error
            raise
        return {"rows": [list(row) for row in found]}
    return run_sql


# --------------------------------------------------------------------------------- questions
def questions(rows):
    """Sixteen questions with their answers: eight read one cell, eight need several."""
    units = {(name, month): n for name, _, month, n in rows}
    category = {name: c for name, c, _, _ in rows}
    names = list(category)

    def total(c, months):
        return sum(units[n, m] for n in names if category[n] == c for m in months)

    asked = [("lookup", f"How many units of the {names[p]} were sold in {MONTHS[m]}?",
              units[names[p], MONTHS[m]]) for p, m in
             ((0, 2), (4, 4), (7, 1), (9, 5), (11, 3), (14, 0), (17, 4), (19, 2))]
    for c, month in (("Camping", 4), ("Apparel", 2)):
        asked.append(("several", f"How many units of the category {c} were sold in {MONTHS[month]}?",
                      total(c, [MONTHS[month]])))
    for p in (2, 12):
        asked.append(("several", f"How many units of the {names[p]} were sold from 2026-01 to 2026-06?",
                      sum(units[names[p], m] for m in MONTHS)))
    for month in (3, 5):
        best = max(names, key=lambda n: units[n, MONTHS[month]])
        asked.append(("several", f"Which product sold the most units in {MONTHS[month]}?", best))
    for c in ("Gear", "Hiking"):
        asked.append(("several", f"How many units of the category {c} were sold from 2026-04 to 2026-06?",
                      total(c, MONTHS[3:])))
    return [{"question_id": f"D{n:02d}", "kind": kind, "question": text, "truth": truth}
            for n, (kind, text, truth) in enumerate(asked, 1)]


if __name__ == "__main__":
    from ctxlab import delivery
    rows = table_rows()
    pasted, tool = pasted_table(None, rows), query_tool(None, None)
    for q in questions(rows):
        print(q["question_id"], q["kind"], q["question"], "->", q["truth"])
    print("characters of the rows:", len(as_csv(rows)))
    for name, agent in (("pasted_table", pasted), ("query_tool", tool)):
        print(name, "first prompt, characters / 4:", len(agent.instructions) // 4,
              " largest per question:", delivery.largest(agent, "x" * 70, MAX_TOKENS))
