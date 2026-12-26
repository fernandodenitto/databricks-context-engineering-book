"""Plausible wrong queries: the truth query of a question, with one fact ignored.

If a wrong query returns the right answer, the question cannot tell a context that holds the fact
from one that does not. Such a question is *weak*.

A mistake is made in the clean tables, not in the raw ones: `wrong_query` puts altered copies of
the tables in front of the truth query. "Forgets the time zone" is then the same truth query, over
orders whose day is the UTC day. The same rule works for every template, and nobody has to read a
question or its answer to apply it.
"""

import re

SETTLED = "o.status = 'settled'"
CODED = r"\b(status|channel|payment_method|segment|reason) = '"

# {mistake: (the trap it belongs to, what the query does wrong)}
MISTAKES = {
    "all_statuses": ("status", "counts orders that are not settled"),
    "codes_unread": ("codes", "filters on a word that the column does not hold, and finds nothing"),
    "state_unread": ("state", "filters on 'Colorado', and finds nothing"),
    "utc_days": ("utc", "takes the UTC day for the business day"),
    "list_prices": ("discount", "ignores the discount"),
    "cents_as_dollars": ("cents", "adds up cents and calls them dollars"),
    "refunds_ignored": ("net", "gives gross revenue for net revenue"),
    "refund_on_its_day": ("refund_date", "takes a refund off the day it was issued"),
    "flag_reversed": ("discontinued", "reads the flag of discontinued products the wrong way round"),
    # not one trap each: they apply to every query that has the join, the DISTINCT or the table
    "refund_per_line": (None, "joins refunds to order lines, and counts a refund once per line"),
    "no_distinct": (None, "forgets DISTINCT"),
    "decoy": (None, "reads sales_export"),
}
# A misread integer date gives an error or no rows, never a plausible number.
NOT_TESTED = {"int_date"}


def mistakes_for(question):
    """The mistakes that apply to one question of the bank, each as a set, and then all together."""
    sql, traps = question["truth_sql"], question["traps"].split(",")
    words = bool(re.search(CODED, sql.replace(SETTLED, "")))
    found = [m for m, (trap, _) in MISTAKES.items() if trap in traps]
    if SETTLED not in sql and "all_statuses" in found:            # the question names a status
        found.remove("all_statuses")
    if words and "codes_unread" not in found:
        found.append("codes_unread")
    if "amount" in sql and "gross_amount" in sql and "refunds" in sql:
        found.append("refund_per_line")
    if "DISTINCT" in sql:
        found.append("no_distinct")
    if re.search(r"\borders\b", sql) and not re.search(r"order_lines|channel|payment_method", sql):
        found.append("decoy")
    together = {m for m in found if m not in ("codes_unread", "state_unread", "refunds_ignored", "decoy")}
    return [{m} for m in found] + ([together] if len(together) > 1 else [])


def wrong_query(truth_sql, mistakes, shop="shop"):
    """The truth query with the given mistakes. `shop` is the schema of the clean tables."""
    has = mistakes.__contains__
    word = lambda c, wrong: f"CONCAT('?', {c}) AS {c}" if wrong else c                      # noqa: E731
    day = lambda ts, d: f"CAST({ts} AS DATE) AS {d}" if has("utc_days") else d              # noqa: E731
    codes = has("codes_unread")

    orders = (f"SELECT order_id, customer_id, order_ts_utc, {day('order_ts_utc', 'order_date')}, "
              f"{word('status', codes)}, {word('payment_method', codes)}, {word('channel', codes)}, "
              + ("listed AS gross_amount" if has("list_prices") or has("decoy") else "gross_amount")
              + f" FROM {shop}.orders JOIN (SELECT order_id, SUM(quantity * unit_price) AS listed, "
              f"COUNT(*) AS n_lines FROM {shop}.order_lines GROUP BY order_id) s USING (order_id)")
    if codes and SETTLED in truth_sql:                            # only the other codes are unread
        orders = orders.replace(word("status", True), "status")
    if has("decoy"):
        orders = orders.replace(" order_date,", " CAST(order_ts_utc AS DATE) AS order_date,")
        orders += " WHERE CAST(order_ts_utc AS DATE) < '2026-04-02'"

    amount = "amount" + (" * 100" if has("cents_as_dollars") else "") + (" * 0" if has("refunds_ignored") else "")
    if has("refund_per_line"):
        amount += " * n_lines"
    own_day = has("refund_on_its_day")
    refunds = (f"SELECT refund_id, {word('order_id', own_day)}, refund_ts_utc, "
               f"{day('refund_ts_utc', 'refund_date')}, {amount} AS amount, {word('reason', codes)} "
               f"FROM {shop}.refunds JOIN (SELECT order_id, COUNT(*) AS n_lines FROM {shop}.order_lines "
               "GROUP BY order_id) s USING (order_id)")
    if own_day:                       # the refund goes to an empty order of the same customer, on its own day
        orders += (f" UNION ALL SELECT CONCAT('?', order_id), customer_id, refund_ts_utc, "
                   f"{'CAST(refund_ts_utc AS DATE)' if has('utc_days') else 'refund_date'}, status, "
                   f"payment_method, channel, 0 FROM {shop}.refunds JOIN {shop}.orders USING (order_id)")

    tables = {
        "orders": orders, "refunds": refunds,
        "customers": f"SELECT customer_id, signup_date, city, {word('state', has('state_unread'))}, "
                     f"{word('segment', codes)} FROM {shop}.customers",
        "products": "SELECT product_id, product_name, category, list_price, "
                    + ("NOT is_discontinued AS " if has("flag_reversed") else "")
                    + f"is_discontinued FROM {shop}.products",
        "order_lines": "SELECT order_id, line_number, product_id, quantity, unit_price, "
                       + ("quantity * unit_price AS " if has("list_prices") else "")
                       + f"line_amount FROM {shop}.order_lines"}
    if has("all_statuses"):
        truth_sql = truth_sql.replace(SETTLED, "1 = 1")
    if has("no_distinct"):
        truth_sql = truth_sql.replace("DISTINCT ", "")
    used = {name: sql for name, sql in tables.items() if re.search(rf"\b{name}\b", truth_sql)}
    return "WITH " + ", ".join(f"{name} AS ({sql})" for name, sql in used.items()) + " " + truth_sql \
        if used else truth_sql
