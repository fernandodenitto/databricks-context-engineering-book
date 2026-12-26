"""The four tools of the baseline agent, and the agent itself.

    agent = baseline_agent(spark, places)

Two tools run a query that somebody wrote (`order_status`, `customer_history`). One lets the model
write the query (`run_sql`). One searches the documents (`search_documents`).
"""

import re

from . import config, notebook, search as searching
from .agent import Agent, Tool, ToolError
from .models import Model
from .sql import NotAllowed, _code_only, run_read_only

TABLES = ("cst", "prd", "ord_hdr", "ord_ln", "rfd", "tkt", "rvw", "sales_export")
HIDDEN = re.compile(r"(?:\b|_)(?:shop|lab)\s*\.", re.IGNORECASE)     # the solutions and the saved answers

INSTRUCTIONS = """You assist the staff of Lakeshore Outfitters, a gear shop in Denver.
You answer questions about orders, customers, sales and shop policies.
- Use the tools for every fact about the shop. Do not answer from memory.
- If the tools do not give you the answer, say so.
- Answer in one to three sentences."""

# ------------------------------------------------------------------------- two fixed queries
ORDER_SQL = """
SELECT o.ord_id, o.cst_id,
       to_date(from_utc_timestamp(o.ord_ts, 'America/Denver')) AS placed_on,
       CASE o.chn WHEN 'W' THEN 'web' WHEN 'S' THEN 'store' ELSE 'phone' END AS channel,
       CASE o.sts WHEN 'S' THEN 'settled' WHEN 'H' THEN 'on hold'
                  WHEN 'C' THEN 'cancelled' ELSE 'payment failed' END AS status,
       ROUND(SUM(l.qty * l.prc * (1 - l.dsc / 100)), 2) AS total,
       ROUND(COALESCE(MAX(r.rf_amt), 0) / 100, 2) AS refunded,
       array_join(sort_array(collect_list(concat(l.qty, ' x ', p.prd_nm))), ', ')
         AS items
FROM ord_hdr o
JOIN ord_ln l ON l.ord_id = o.ord_id
JOIN prd p ON p.prd_id = l.prd_id
LEFT JOIN rfd r ON r.ord_id = o.ord_id
WHERE {where}
GROUP BY o.ord_id, o.cst_id, o.ord_ts, o.sts, o.chn
ORDER BY o.ord_ts DESC, o.ord_id
"""
ORDER_FIELDS = ("order_id", "customer_id", "placed_on", "channel", "status",
                "total_dollars", "refunded_dollars", "items")

CUSTOMER_SQL = "SELECT cst_id, fnm, lnm, cty, stt FROM cst WHERE cst_id = '{id}'"
CUSTOMER_FIELDS = ("customer_id", "first_name", "last_name", "city", "state")

TICKET_SQL = """
SELECT tkt_id, ord_id, to_date(from_utc_timestamp(opn_ts, 'America/Denver')) AS opened_on, sbj
FROM tkt WHERE cst_id = '{id}' ORDER BY opn_ts DESC, tkt_id
"""
TICKET_FIELDS = ("ticket_id", "order_id", "opened_on", "subject")


def check_id(value, letter, digits, example):
    """The id in capitals. Nothing else may enter a query: see the f-strings below."""
    value = str(value).strip().upper()
    if not re.fullmatch(rf"{letter}\d{{{digits}}}", value):
        raise ToolError(f"{value[:40]!r} is not a valid id. An id looks like {example}.")
    return value


# ------------------------------------------------------------------------------------ tools
def text_parameter(name, about):
    """The JSON schema of a tool with one text argument."""
    return {"type": "object", "properties": {name: {"type": "string", "description": about}},
            "required": [name]}


def make_tools(spark, schema, search):
    """The four tools. `schema` is where the SQL runs, `search` a function from ctxlab.search."""
    search = searching.traced(search)

    def rows(sql, fields, max_rows=100):
        return [dict(zip(fields, row)) for row in run_read_only(spark, sql, schema, max_rows)]

    def search_documents(query):
        return [{"chunk_id": f["chunk_id"], "text": f["text"]}
                for f in search(query)]

    def run_sql(query):
        query = query.strip().rstrip("; \n")           # models like to end with a semicolon
        if HIDDEN.search(_code_only(query.replace("`", ""))):
            raise ToolError("Use only the tables in your instructions, without a schema name.")
        try:
            found = run_read_only(spark, query, schema, max_rows=101)      # one more, to know if there are more
        except NotAllowed as error:
            raise ToolError(f"Refused: {error}. Send one SELECT statement that only reads.")
        return {"rows": [list(row) for row in found[:100]],
                "note": "Only the first 100 rows." if len(found) > 100 else "All rows."}

    def order_status(order_id):
        order_id = check_id(order_id, "O", 6, "O000382")
        found = rows(ORDER_SQL.format(where=f"o.ord_id = '{order_id}'"), ORDER_FIELDS)
        return found[0] if found else f"There is no order {order_id}."

    def customer_history(customer_id):
        customer_id = check_id(customer_id, "C", 5, "C00012")
        customer = rows(CUSTOMER_SQL.format(id=customer_id), CUSTOMER_FIELDS)
        if not customer:
            return f"There is no customer {customer_id}."
        return {**customer[0],
                "orders": rows(ORDER_SQL.format(where=f"o.cst_id = '{customer_id}'"), ORDER_FIELDS),
                "tickets": rows(TICKET_SQL.format(id=customer_id), TICKET_FIELDS)}

    return [
        Tool("search_documents",
             "Search the shop's policies and gear guides: returns, refunds, shipping, "
             "warranty, price match, rewards, care, fitting, safety. Returns the three "
             "closest passages.",
             text_parameter("query", "What to look for, in a few words"),
             search_documents),
        Tool("run_sql",
             "Run one read-only Databricks SQL SELECT on the shop's tables. For "
             "counts, totals and rankings over many orders, customers or products.",
             text_parameter("query", "One SELECT statement"), run_sql),
        Tool("order_status",
             "Look up one order: date, channel, status, total, refund and items.",
             text_parameter("order_id", "O and six digits, such as O000382"),
             order_status),
        Tool("customer_history",
             "Look up one customer: city, orders and support tickets, newest first.",
             text_parameter("customer_id", "C and five digits, such as C00012"),
             customer_history),
    ]


# ------------------------------------------------------------------------------- the baseline
def table_list(spark, schema, comments=False):
    """The tables for the instructions: names and types, and the comments if you ask for them."""
    described = [notebook.describe(spark, f"{schema}.{table}") for table in TABLES]
    return "\n\n".join(["## Tables\nrun_sql can read these tables.",
                        *(notebook.table_as_text(t, comments) for t in described)])


def baseline_agent(spark, places, model=None, search=None, max_steps=6):
    """The agent every later chapter starts from. It sees no table comments."""
    schema, knowledge = places.name("bare"), places.name("knowledge")
    if search is None:
        search = searching.python_search(spark, Model(config.EMBEDDING_SERVICE), knowledge)
    return Agent(model or Model(config.MODEL),
                 INSTRUCTIONS + "\n\n" + table_list(spark, schema),
                 make_tools(spark, schema, search), max_steps)
