"""A second, independent answer for every `dev` question, written against the raw tables.

The truth queries read the clean tables. These read what the model reads, with the documented facts.
If both agree, the truth is right and the question can be answered from the raw tables.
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
         "phone": "P", "web": "W", "store": "S"}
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
    "top_product_units": "SELECT prd_nm FROM sales JOIN ord_ln USING (ord_id) JOIN prd USING (prd_id) "
                         "WHERE strftime(day, '%Y-%m') = '{m}' GROUP BY 1 ORDER BY SUM(qty) DESC LIMIT 1",
    "top_customer": "SELECT cst_id FROM sales JOIN cst USING (cst_id) WHERE stt = '{s}' "
                    "GROUP BY 1 ORDER BY SUM(net) DESC LIMIT 1",
    "signups_who_bought": "SELECT COUNT(*) FROM cst WHERE sgn_dt // 100 = {m_int} AND cst_id IN "
                          "(SELECT cst_id FROM sales)",
    "top_three_cities": "SELECT cty FROM sales JOIN cst USING (cst_id) WHERE strftime(day, '%Y-%m') = '{m}' "
                        "GROUP BY 1 ORDER BY SUM(gross) DESC LIMIT 3",
    "discounts_given": "SELECT SUM(off) FROM sales WHERE strftime(day, '%Y-%m') = '{m}'",
}


def test_two_ways_to_every_dev_truth():
    split = bank.split_of_templates()
    dev = {t for t, s in split.items() if s == "dev" and bank.TEMPLATES[t][3]}
    assert dev == set(SECOND)
    for template in dev:
        _, _, _, truth_sql, params = bank.TEMPLATES[template]
        for p in params:
            values = {**p, **{f"{k}_int": v.replace("-", "") for k, v in p.items() if k in "abm"}}
            values.update({k: CODES[v] for k, v in p.items() if k in ("st", "ch")})
            CON.execute("SET search_path = 'raw'")
            second = CON.execute(SECOND[template].format(**values)).fetchall()
            truth = run(CON, "shop", truth_sql.format(**p))
            assert is_correct(truth, second, ordered=template in bank.ORDERED), (template, p, truth, second)
