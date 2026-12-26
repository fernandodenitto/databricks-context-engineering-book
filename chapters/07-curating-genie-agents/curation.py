"""The context of one Genie Agent, in steps. No call to a workspace happens in this file.

Each step adds one kind of context to the step before it. `build_space(step, ...)` returns the whole
configuration of the agent at that step: what the API calls `serialized_space`, version 2.
"""

import json
import re

# ---------------------------------------------------------------- which data
QUESTIONS_NEED = ["cst", "ord_hdr", "ord_ln", "prd", "rfd", "rvw", "tkt"]
EVERYTHING = sorted([*QUESTIONS_NEED, "sales_export"])
HIDDEN = {"cst": ["eml", "fnm", "lnm"], "tkt": ["bdy", "sbj"], "rvw": ["txt"]}

# Columns whose values users type in their questions. The same in every step.
MATCHED = {"cst": ["cty", "stt"], "ord_hdr": ["chn", "sts"],
           "prd": ["cat", "prd_nm"]}

# ---------------------------------------------------------------- SQL expressions
FILTERS = [
    {"display_name": "settled orders", "sql": "ord_hdr.sts = 'S'",
     "synonyms": ["sales", "paid orders"],
     "instruction": "Use for revenue, discounts, units sold and buyers."},
]
FIELDS = [
    {"alias": "order_day", "display_name": "order day",
     "sql": "to_date(from_utc_timestamp(ord_hdr.ord_ts, 'America/Denver'))",
     "synonyms": ["business day", "date of the order"],
     "instruction": "Use for any day, week or month of an order."},
    {"alias": "refund_day", "display_name": "refund day",
     "sql": "to_date(from_utc_timestamp(rfd.rfd_ts, 'America/Denver'))",
     "synonyms": ["day the refund was issued"]},
    {"alias": "signup_day", "display_name": "sign-up day",
     "sql": "to_date(CAST(cst.sgn_dt AS STRING), 'yyyyMMdd')",
     "synonyms": ["registration date"]},
]
MEASURES = [
    {"alias": "gross_revenue", "display_name": "gross revenue",
     "sql": "SUM(ord_ln.qty * ord_ln.prc * (1 - ord_ln.dsc / 100))",
     "synonyms": ["sales before refunds"],
     "instruction": "Settled orders only."},
    {"alias": "discount_given", "display_name": "discount given",
     "sql": "SUM(ord_ln.qty * ord_ln.prc * ord_ln.dsc / 100)",
     "instruction": "Settled orders only."},
    {"alias": "refunded_dollars", "display_name": "refunded dollars",
     "sql": "SUM(rfd.rf_amt) / 100",
     "instruction": "Never in the same SELECT as a sum over ord_ln: one "
                    "refund would count once per order line."},
]
REFUND_JOIN = {
    "left": "rfd", "right": "ord_hdr", "on": "ord_id",
    "instruction": "To subtract refunds from revenue, first sum ord_ln per "
                   "ord_id, then LEFT JOIN rfd to that result.",
}

# ---------------------------------------------------------------- example SQL
NET_PER_ORDER = """WITH per_order AS (
  SELECT ord_id, SUM(qty * prc * (1 - dsc / 100)) AS gross
  FROM {schema}.ord_ln
  GROUP BY ord_id
)
"""
DAY = "to_date(from_utc_timestamp({column}, 'America/Denver'))"
ORDER_DAY, REFUND_DAY = DAY.format(column="h.ord_ts"), DAY.format(column="r.rfd_ts")
EXAMPLES = [
    {"question": "Net revenue per state between two dates",
     "guidance": "Any question about revenue with no other word, or net "
                 "revenue, for any grouping of orders or customers.",
     "parameters": [
         ("first_day", "DATE", "First business day, included", "2026-04-01"),
         ("last_day", "DATE", "Last business day, included", "2026-04-30")],
     "sql": NET_PER_ORDER + f"""SELECT c.stt AS state,
       SUM(p.gross - COALESCE(r.rf_amt, 0) / 100) AS net_revenue
FROM {{schema}}.ord_hdr h
JOIN per_order p ON p.ord_id = h.ord_id
JOIN {{schema}}.cst c ON c.cst_id = h.cst_id
LEFT JOIN {{schema}}.rfd r ON r.ord_id = h.ord_id
WHERE h.sts = 'S'
  AND {ORDER_DAY}
      BETWEEN :first_day AND :last_day
GROUP BY c.stt
ORDER BY net_revenue DESC"""},
    {"question": "Which products sold on all three channels in January 2026?",
     "guidance": "Products or categories compared across sales channels.",
     "sql": f"""SELECT p.prd_nm AS product
FROM {{schema}}.ord_ln l
JOIN {{schema}}.ord_hdr h ON h.ord_id = l.ord_id
JOIN {{schema}}.prd p ON p.prd_id = l.prd_id
WHERE h.sts = 'S'
  AND date_format({ORDER_DAY}, 'yyyy-MM') = '2026-01'
GROUP BY p.prd_nm
HAVING COUNT(DISTINCT h.chn) = 3
ORDER BY product"""},
    {"question": "How many days pass on average between an order and its refund, by reason?",
     "guidance": "Time between two events that are stored in UTC.",
     "sql": f"""SELECT r.rsn AS reason,
       ROUND(AVG(datediff({REFUND_DAY},
                          {ORDER_DAY})), 1) AS days
FROM {{schema}}.rfd r
JOIN {{schema}}.ord_hdr h ON h.ord_id = r.ord_id
GROUP BY r.rsn
ORDER BY r.rsn"""},
    {"question": "What is the share of payment failures by payment method?",
     "guidance": "A share of all orders: do not filter on settled orders.",
     "sql": """SELECT pay_mt AS payment_method,
       ROUND(100 * COUNT_IF(sts = 'F') / COUNT(*), 1) AS failed_percent
FROM {schema}.ord_hdr
GROUP BY pay_mt
ORDER BY pay_mt"""},
    {"question": "How many customers of each segment signed up per quarter?",
     "guidance": "Sign-up dates are integers and must be converted.",
     "sql": """SELECT date_trunc('QUARTER', to_date(CAST(sgn_dt AS STRING), 'yyyyMMdd')) AS quarter,
       seg AS segment, COUNT(*) AS customers
FROM {schema}.cst
GROUP BY ALL
ORDER BY quarter, segment"""},
]

# ---------------------------------------------------------------- text, last
TEXT = """Purpose: answers for the managers of Lakeshore Outfitters in Denver.

Formatting
- Amounts are US dollars. Show two decimals and the dollar sign.
- Return only the columns that the question asks for.

Clarification
- When users ask how sales are going without naming a period, ask one question
  before you write SQL. Example: "Which month or dates should I look at?"
"""

# Shown to users on the start page of the agent. The same in every step.
SAMPLE_QUESTIONS = ["What was net revenue last month?", "Which cities buy the most?",
                    "How many orders are on hold?"]

STEPS = ["names", "data", "metadata", "expressions", "examples", "text"]
REPEAT = "text again"                  # the last step, unchanged, run a second time
VIEWS = "metric views"                 # a side road: `metadata` plus the four metric views
RUNS = [*STEPS, REPEAT, VIEWS]
TESTED = [*zip(STEPS, STEPS[1:]), ("names", "text")]
LOOKED_AT = [("text", REPEAT), ("metadata", VIEWS), ("expressions", VIEWS)]
METRIC_VIEWS = ["customer_metrics", "product_metrics", "refund_metrics", "sales_metrics"]


def make_id(group, number):
    """32 hexadecimal digits. The same group and number always give the same id."""
    return f"{group:016x}{number:016x}"


def table_source(schema, table, hidden):
    """One table: which columns to hide, and whose values Genie should know."""
    columns = [{"column_name": c, "exclude": True} for c in hidden]
    columns += [{"column_name": c, "enable_format_assistance": True,
                 "enable_entity_matching": True} for c in MATCHED.get(table, [])]
    source = {"identifier": f"{schema}.{table}"}
    if columns:
        source["column_configs"] = sorted(columns, key=lambda c: c["column_name"])
    return source


def snippet(number, entry):
    """A filter, field or measure in the form of the API: every text is a list of strings."""
    out = {"id": make_id(3, number), "sql": [entry["sql"]], "display_name": entry["display_name"]}
    if "alias" in entry:
        out["alias"] = entry["alias"]
    if "synonyms" in entry:
        out["synonyms"] = entry["synonyms"]
    if "instruction" in entry:
        out["instruction"] = [entry["instruction"]]
    return out


def expressions(schema):
    """The step `expressions`: SQL snippets, and the one join that needs a warning."""
    first_field, first_measure = len(FILTERS), len(FILTERS) + len(FIELDS)
    j = REFUND_JOIN
    join = {"id": make_id(2, 0),
            "left": {"identifier": f"{schema}.{j['left']}", "alias": j["left"]},
            "right": {"identifier": f"{schema}.{j['right']}", "alias": j["right"]},
            "sql": [f"`{j['left']}`.`{j['on']}` = `{j['right']}`.`{j['on']}`",
                    "--rt=FROM_RELATIONSHIP_TYPE_MANY_TO_ONE--"],
            "instruction": [j["instruction"]]}
    return {"join_specs": [join], "sql_snippets": {
        "filters": [snippet(n, e) for n, e in enumerate(FILTERS)],
        "expressions": [snippet(n, e) for n, e in enumerate(FIELDS, first_field)],
        "measures": [snippet(n, e) for n, e in enumerate(MEASURES, first_measure)]}}


def example(number, entry, schema):
    """An example query. Its question should read like something a user types."""
    out = {"id": make_id(4, number), "question": [entry["question"]],
           "sql": [entry["sql"].replace("{schema}", schema)],
           "usage_guidance": [entry["guidance"]]}
    if "parameters" in entry:
        out["parameters"] = [{"name": n, "type_hint": t, "description": [d],
                              "default_value": {"values": [v]}} for n, t, d, v in entry["parameters"]]
    return out


def with_schema(sql, schema, tables):
    """Put the full name in front of each table that follows FROM or JOIN."""
    names = "|".join(tables)
    return re.sub(rf"\b(FROM|JOIN) ({names})\b", rf"\1 {schema}.\2", sql)


def benchmark(number, question, schema, tables):
    """A question of the bank with its reference SQL over the clean tables."""
    sql = with_schema(question["truth_sql"], schema, tables)
    return {"id": make_id(6, number), "question": [question["question"]],
            "answer": [{"format": "SQL", "content": [sql]}]}


def build_space(step, bare, documented, benchmarks=()):
    """The configuration of the agent at one step, everything of the earlier steps included."""
    level = STEPS.index({REPEAT: "text", VIEWS: "metadata"}.get(step, step))
    reached = lambda name: level >= STEPS.index(name)                              # noqa: E731
    schema = documented if reached("metadata") else bare
    tables = QUESTIONS_NEED if reached("data") else EVERYTHING
    hidden = HIDDEN if reached("data") else {}
    instructions = {}
    if reached("expressions"):
        instructions.update(expressions(schema))
    if reached("examples"):
        instructions["example_question_sqls"] = [
            example(n, e, schema) for n, e in enumerate(EXAMPLES)]
    if reached("text"):
        instructions["text_instructions"] = [
            {"id": make_id(5, 0), "content": [TEXT]}]
    sources = {"tables": [table_source(schema, t, hidden.get(t, [])) for t in tables]}
    if step == VIEWS:
        sources["metric_views"] = [{"identifier": f"{documented}.{v}"} for v in METRIC_VIEWS]
    return {
        "version": 2,
        "config": {"sample_questions": [{"id": make_id(1, n), "question": [q]}
                                        for n, q in enumerate(SAMPLE_QUESTIONS)]},
        "data_sources": sources,
        "instructions": instructions,
        "benchmarks": {"questions": list(benchmarks)},
    }


# ---------------------------------------------------------------- the documented rules
def problems(space):
    """What the API would refuse, according to its documentation. An empty list is good."""
    found = []
    sources, rules = space["data_sources"], space.get("instructions", {})
    tables = sources.get("tables", []) + sources.get("metric_views", [])
    snippets = [s for group in rules.get("sql_snippets", {}).values() for s in group]
    listed = [e for key in ("text_instructions", "example_question_sqls", "sql_functions", "join_specs")
              for e in rules.get(key, [])]
    asked = space["config"]["sample_questions"] + space["benchmarks"]["questions"]
    for name, ids in (("instruction", [e["id"] for e in listed + snippets]), ("question", [e["id"] for e in asked])):
        if len(ids) != len(set(ids)):
            found.append(f"two {name} entries share an id")
        if any(not re.fullmatch("[0-9a-f]{32}", i) for i in ids):
            found.append(f"one {name} id is not 32 lowercase hexadecimal digits")
    for t in tables:
        columns = [c["column_name"] for c in t.get("column_configs", [])]
        if columns != sorted(set(columns)):
            found.append(f"columns of {t['identifier']} are not sorted or not unique")
        if t["identifier"].count(".") != 2:
            found.append(f"{t['identifier']} is not a three-level name")
    for kind in ("tables", "metric_views"):
        names = [t["identifier"] for t in sources.get(kind, [])]
        if names != sorted(names):
            found.append(f"{kind} are not sorted")
    lists = [e for e in rules.values() if isinstance(e, list)]
    lists += rules.get("sql_snippets", {}).values()
    for entries in [*lists, space["config"]["sample_questions"], space["benchmarks"]["questions"]]:
        if [e["id"] for e in entries] != sorted(e["id"] for e in entries):
            found.append("a list is not sorted by id")
    if any(len(j["sql"]) != 2 for j in rules.get("join_specs", [])):
        found.append("a join needs a condition and a relationship type")
    if len(tables) > 50:
        found.append("more than 50 tables")
    counted = [e for key in ("text_instructions", "example_question_sqls", "sql_functions")
               for e in rules.get(key, [])]
    if len(counted) > 100:
        found.append("more than 100 instructions")
    if len(rules.get("text_instructions", [])) > 1:
        found.append("more than one block of text")
    if len(space["benchmarks"]["questions"]) > 500:
        found.append("more than 500 benchmark questions")
    return found


def count_parts(space):
    """How much of each kind of context a configuration holds."""
    sources, rules = space.get("data_sources", {}), space.get("instructions", {})
    tables = sources.get("tables", [])
    return {
        "tables": len(tables), "views": len(sources.get("metric_views", [])),
        "hidden": sum(bool(c.get("exclude")) for t in tables for c in t.get("column_configs", [])),
        "joins": len(rules.get("join_specs", [])),
        "exprs": sum(len(group) for group in rules.get("sql_snippets", {}).values()),
        "examples": len(rules.get("example_question_sqls", [])),
        "text": len(rules.get("text_instructions", [])),
        "asked": len(space.get("benchmarks", {}).get("questions", [])),
    }


def compare(sent, stored):
    """What the platform changed: ({kind: (sent, stored)}, how many joins it added on its own).

    The documentation says that Genie saves primary and foreign keys as joins. Those are no error.
    Neither is a metric view that comes back in the list of tables, as long as every name is there."""
    before, after = count_parts(sent), count_parts(stored)
    names = [{t["identifier"] for kind in ("tables", "metric_views")
              for t in s.get("data_sources", {}).get(kind, [])} for s in (sent, stored)]
    if names[0] == names[1]:           # the platform lists metric views among the tables
        after["tables"], after["views"] = before["tables"], before["views"]
    ids = [{j["id"] for j in s.get("instructions", {}).get("join_specs", [])} for s in (sent, stored)]
    added = len(ids[1] - ids[0])
    after["joins"] -= added
    return {k: (before[k], after[k]) for k in before if before[k] != after[k]}, added


def plain(value):
    """A cell without the make-up of numbers: `$1,234.50` becomes `1234.50`. The rest stays as it is.

    The text of the agent asks for a dollar sign. A right amount must not count as wrong because of it."""
    found = isinstance(value, str) and re.fullmatch(r"(-?)\$?(\d[\d,]*(?:\.\d+)?) ?%?", value.strip())
    return found[1] + found[2].replace(",", "") if found else value


def serialize(space):
    """The JSON text the API expects. Raises an error if a documented rule is broken."""
    if found := problems(space):
        raise ValueError("; ".join(found))
    return json.dumps(space)
