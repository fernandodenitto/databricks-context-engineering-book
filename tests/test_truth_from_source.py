"""A second, independent answer for every `dev` question and every template added after the pilot,
written against the raw tables.

The truth queries read the clean tables. These read what the model reads, with the documented facts.
If both agree, the truth is right and the question can be answered from the raw tables. A failure
on a `heldout` template prints its name and nothing else.
"""

from local_shop import connect, run

import bank
from ctxlab.scoring import is_correct

CON = connect()
DAY = "CAST(ord_ts AT TIME ZONE 'UTC' AT TIME ZONE 'America/Denver' AS DATE)"
CON.execute("SET search_path = 'raw'")
CON.execute(f"""CREATE VIEW raw.sales AS
  SELECT h.ord_id, h.cst_id, h.chn, {DAY} AS day, g.gross, g.off, g.gross - COALESCE(f.rf_amt, 0) / 100.0 AS net
  FROM raw.ord_hdr h
  JOIN (SELECT ord_id, SUM(qty * prc * (100 - dsc)) / 100.0 AS gross, SUM(qty * prc * dsc) / 100.0 AS off
        FROM raw.ord_ln GROUP BY 1) g USING (ord_id)
  LEFT JOIN raw.rfd f USING (ord_id) WHERE h.sts = 'S'""")

CODES = {"cancelled": "C", "on_hold": "H", "payment_failed": "F", "settled": "S",
         "phone": "P", "web": "W", "store": "S", "business": "B", "retail": "R"}
MONTH = "strftime(day, '%Y-%m') = '{m}'"
LINES = "sales JOIN ord_ln USING (ord_id) JOIN prd USING (prd_id)"
REFUND_DAY = DAY.replace("ord_ts", "rfd_ts")
SECOND = {
    "low_reviews": "SELECT COUNT(*) FROM rvw, prd WHERE rvw.prd_id = prd.prd_id AND cat = '{c}' AND rtg < 3",
    "orders_by_customer": "SELECT COUNT(ord_id) FROM ord_hdr WHERE cst_id = '{id}'",
    "customers_with_tickets": "SELECT COUNT(*) FROM cst WHERE stt = '{s}' AND cst_id IN (SELECT cst_id FROM tkt)",
    "orders_with_status": "SELECT COUNT(*) FROM ord_hdr WHERE sts = '{st}'",
    "status_in_state": "SELECT COUNT(*) FROM ord_hdr WHERE sts = '{st}' AND cst_id IN "
                       "(SELECT cst_id FROM cst WHERE stt = '{s}')",
    "signups_between": "SELECT COUNT(*) FROM cst WHERE sgn_dt >= {a_int} AND sgn_dt <= {b_int}",
    "orders_on_day": f"SELECT COUNT(*) FROM ord_hdr WHERE {DAY} = DATE '{{d}}'",
    "refunds_issued_in_month": f"SELECT COUNT(*) FROM rfd WHERE strftime({DAY.replace('ord_ts', 'rfd_ts')}, "
                               "'%Y-%m') = '{m}'",
    "net_revenue_month": "SELECT SUM(net) FROM sales WHERE strftime(day, '%Y-%m') = '{m}'",
    "revenue_channel_month": "SELECT SUM(net) FROM sales WHERE strftime(day, '%Y-%m') = '{m}' AND chn = '{ch}'",
    "top_product_with_units": f"SELECT prd_nm, SUM(qty) FROM {LINES} WHERE {MONTH} GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
    "customers_over_amount": "WITH t AS (SELECT cst_id, SUM(net) AS n FROM sales GROUP BY 1) "
                             "SELECT COUNT(*) FROM t, cst WHERE t.cst_id = cst.cst_id AND stt = '{s}' AND n > {x}",
    "signups_with_orders": "SELECT COUNT(*) FROM (SELECT cst_id FROM sales JOIN cst USING (cst_id) "
                           "WHERE sgn_dt // 100 = {m_int} GROUP BY 1 HAVING COUNT(*) >= {n}) t",
    "top_cities_with_revenue": f"SELECT cty, SUM(gross) FROM sales JOIN cst USING (cst_id) WHERE {MONTH} "
                               "GROUP BY 1 ORDER BY 2 DESC LIMIT 3",
    "discounts_given": f"SELECT SUM(off) FROM sales WHERE {MONTH}",
    # ------------------------------------------------------------------------ added after the pilot
    "net_share_channel": f"SELECT 100 * SUM(net) FILTER (chn = '{{ch}}') / SUM(net) FROM sales WHERE {MONTH}",
    "refunds_after_days": f"SELECT COUNT(*) FROM rfd JOIN sales USING (ord_id) WHERE {REFUND_DAY} - day > {{n}}",
    "refunds_of_earlier_orders": f"SELECT SUM(rf_amt) / 100.0 FROM rfd JOIN sales USING (ord_id) WHERE "
                                 f"strftime({REFUND_DAY}, '%Y-%m') = '{{m}}' AND day < DATE '{{m}}-01'",
    "second_purchase": "SELECT COUNT(*) FROM cst WHERE strftime((SELECT day FROM sales JOIN ord_hdr h USING "
                       "(ord_id) WHERE sales.cst_id = cst.cst_id ORDER BY h.ord_ts LIMIT 1 OFFSET 1), '%Y-%m') = '{m}'",
    "category_growth": "WITH t AS (SELECT cat, strftime(day, '%Y-%m') AS m, SUM(qty * prc_line * (100 - dsc)) / 100.0 "
                       "AS g FROM (SELECT ord_id, prd_id, qty, prc AS prc_line, dsc FROM ord_ln) l JOIN sales "
                       "USING (ord_id) JOIN prd USING (prd_id) GROUP BY 1, 2) SELECT x.cat, y.g - x.g FROM t x "
                       "JOIN t y USING (cat) WHERE x.m = '{a}' AND y.m = '{b}' ORDER BY 2 DESC LIMIT 1",
    "state_change": "WITH t AS (SELECT strftime(day, '%Y-%m') AS m, SUM(gross) AS g FROM sales JOIN cst USING "
                    "(cst_id) WHERE stt = '{s}' GROUP BY 1) SELECT 100 * (y.g / x.g - 1) FROM t x, t y "
                    "WHERE x.m = '{a}' AND y.m = '{b}'",
    "business_retail_gap": f"SELECT AVG(net) FILTER (seg = 'B') - AVG(net) FILTER (seg = 'R') FROM sales "
                           f"JOIN cst USING (cst_id) WHERE {MONTH}",
    "revenue_new_customers": f"SELECT SUM(net) FROM sales JOIN cst USING (cst_id) WHERE {MONTH} "
                             "AND sgn_dt // 100 = {m_int}",
    "best_day": f"SELECT day, SUM(net) FROM sales WHERE {MONTH} GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
    "revenue_of_returning_buyers": "WITH t AS (SELECT cst_id, SUM(net) FILTER (strftime(day, '%Y-%m') = '{b}') AS n, "
                                   "COUNT(*) FILTER (strftime(day, '%Y-%m') = '{a}') AS k FROM sales GROUP BY 1) "
                                   "SELECT SUM(n) FROM t WHERE k > 0",
    "discount_rate_category": "SELECT 100.0 * SUM(l.qty * l.prc * l.dsc / 100) / SUM(l.qty * l.prc) FROM ord_ln l "
                              "JOIN sales USING (ord_id) JOIN prd ON prd.prd_id = l.prd_id "
                              f"WHERE cat = '{{c}}' AND {MONTH}",
    "orders_many_categories": f"SELECT COUNT(*) FROM sales WHERE {MONTH} AND (SELECT COUNT(DISTINCT cat) FROM "
                              "ord_ln JOIN prd USING (prd_id) WHERE ord_ln.ord_id = sales.ord_id) >= {n}",
    "repeat_buyer_share": f"WITH t AS (SELECT cst_id, COUNT(*) AS k FROM sales WHERE {MONTH} GROUP BY 1) "
                          "SELECT 100.0 * COUNT(*) FILTER (k > 1) / COUNT(*) FROM t",
    "refunded_share_state": "SELECT 100 * (1 - SUM(net) / SUM(gross)) FROM sales JOIN cst USING (cst_id) "
                            "WHERE stt = '{s}'",
    "revenue_per_buyer": "WITH t AS (SELECT cst_id, SUM(net) AS n FROM sales JOIN cst USING (cst_id) "
                         f"WHERE seg = '{{sg}}' AND {MONTH} GROUP BY 1) SELECT AVG(n) FROM t",
    "units_per_order": f"WITH t AS (SELECT ord_id, SUM(qty) AS u FROM sales JOIN ord_ln USING (ord_id) "
                       f"WHERE chn = '{{ch}}' AND {MONTH} GROUP BY 1) SELECT AVG(u) FROM t",
    "value_not_settled": f"SELECT SUM(qty * prc * (100 - dsc)) / 100.0 FROM ord_ln JOIN ord_hdr USING (ord_id) "
                         f"WHERE sts = '{{st}}' AND strftime({DAY}, '%Y-%m') = '{{m}}'",
    "bought_both": f"SELECT COUNT(*) FROM cst WHERE cst_id IN (SELECT cst_id FROM {LINES} WHERE prd_nm = '{{p}}') "
                   f"AND cst_id IN (SELECT cst_id FROM {LINES} WHERE prd_nm = '{{p2}}')",
}


def test_two_ways_to_every_truth():
    split = bank.split_of_templates()
    dev = {t for t, s in split.items() if s == "dev" and bank.TEMPLATES[t][3]}
    assert dev | set(bank.ADDED) == set(SECOND)
    for template in SECOND:
        _, _, _, truth_sql, params = bank.TEMPLATES[template]
        for p in filter(None, params):
            values = {**p, **{f"{k}_int": v.replace("-", "") for k, v in p.items() if k in "abm"}}
            values.update({k: CODES[v] for k, v in p.items() if k in ("st", "ch", "sg")})
            CON.execute("SET search_path = 'raw'")
            second = CON.execute(SECOND[template].format(**values)).fetchall()
            truth = run(CON, "shop", truth_sql.format(**p))
            same = is_correct(truth, second, bank.DECIMALS.get(template, 2), template in bank.ORDERED)
            assert same, (template, p, truth, second) if split[template] == "dev" else template
