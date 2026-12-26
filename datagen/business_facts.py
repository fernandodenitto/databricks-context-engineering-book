"""What somebody at Lakeshore Outfitters has to tell you before you can query the raw tables.

The same facts, written three times, once for each place a model can read them:

1. FACTS          plain sentences, to paste in a prompt
2. COMMENTS       on the tables and columns of the schema `documented`
3. METRIC_VIEWS   names, comments and formulas of four metric views

The experiment of Chapter 6 compares the places. That is fair only if no place has a fact the others lack. Every fact
has an id, and FACT_MARKS says which words prove that it is there. `tests/test_equal_facts.py` looks for
them in the prompt of each arm, and looks for sentences that belong to no fact. What the metric views
cannot say is written down in NOT_IN_METRIC_VIEWS, with the reason.
"""

FACTS = {
    "status": "ord_hdr.sts is the order status: S = settled (paid), H = on hold, C = cancelled, "
              "F = payment failed. Only settled orders are sales: count revenue, discounts, units sold "
              "and buyers on settled orders only.",
    "utc": "ord_hdr.ord_ts and rfd.rfd_ts are in UTC. Business days and months are in America/Denver time.",
    "ticket_clock": "tkt.opn_ts is in UTC too.",
    "discount": "ord_ln.prc is the price of one unit in dollars before the discount. ord_ln.dsc is the "
                "discount in percent, 0 to 100. Gross revenue is the sum of qty * prc * (1 - dsc / 100).",
    "net": "Net revenue is gross revenue minus refunds. \"Revenue\" with no other word means net revenue. "
           "Figures by product or category are always gross: refunds belong to an order, not to a product.",
    "refund_date": "A refund lowers the net revenue of the day its order was placed, not of the day the "
                   "refund was issued.",
    "cents": "rfd.rf_amt is in cents.",
    "reason": "rfd.rsn is the refund reason: DM = damaged, WI = wrong item, TS = too small, "
              "TL = too large, CM = changed mind.",
    "codes": "ord_hdr.chn is the sales channel: W = website, S = store, P = phone. ord_hdr.pay_mt is the "
             "payment method: CC = credit card, PP = PayPal, GC = gift card, BT = bank transfer.",
    "segment": "cst.seg is the customer segment: R = retail, B = business.",
    "int_date": "cst.sgn_dt is the sign-up date as an integer, yyyymmdd.",
    "state": "cst.stt is the two-letter code of the US state, cst.cty is the city.",
    "discontinued": "prd.dsc_fl is 1 for a discontinued product and 0 for one we still sell. It has "
                    "nothing to do with discounts.",
    "decoy": "sales_export is a frozen copy made on 2 April 2026 with old definitions. Do not use it.",
    "rows": "cst has one row per customer. ord_hdr has one row per order, in any status. ord_ln has one row "
            "per product on an order.",
    "one_refund": "An order has at most one refund in rfd.",
    "other_rows": "prd has one row per product, tkt one per support ticket, rvw one per product review.",
    "joins": "Joins: ord_hdr.cst_id, tkt.cst_id and rvw.cst_id to cst; ord_ln.ord_id, rfd.ord_id and tkt.ord_id "
             "to ord_hdr; ord_ln.prd_id and rvw.prd_id to prd.",
    "list_price": "prd.prc is the list price in dollars.",
    "rating": "rvw.rtg is a number of stars, 1 to 5.",
}

# {table: (table comment, {column: comment})}
COMMENTS = {
    "cst": ("Customers, one row each.", {
        "sgn_dt": "Sign-up date as an integer, yyyymmdd.",
        "cty": "City.", "stt": "US state, two-letter code.",
        "seg": "Customer segment: R = retail, B = business."}),
    "prd": ("Products, one row each.", {
        "prc": "List price in dollars.",
        "dsc_fl": "1 = discontinued, 0 = still sold. Nothing to do with discounts."}),
    "ord_hdr": ("Orders, one row each, in any status.", {
        "cst_id": "Joins to cst.",
        "ord_ts": "When the order was placed, in UTC. Business days and months are in America/Denver time.",
        "sts": "Order status: S = settled (paid), H = on hold, C = cancelled, F = payment failed. Only "
               "settled orders are sales: count revenue, discounts, units sold and buyers on settled "
               "orders only.",
        "pay_mt": "Payment method: CC = credit card, PP = PayPal, GC = gift card, BT = bank transfer.",
        "chn": "Sales channel: W = website, S = store, P = phone."}),
    "ord_ln": ("Order lines, one row per product on an order. Gross revenue is the sum of "
               "qty * prc * (1 - dsc / 100). Figures by product or category are always gross: refunds "
               "belong to an order, not to a product.", {
                   "ord_id": "Joins to ord_hdr.", "prd_id": "Joins to prd.",
                   "prc": "Price of one unit in dollars, before the discount.",
                   "dsc": "Discount in percent, 0 to 100."}),
    "rfd": ("Refunds, at most one per order. Net revenue is gross revenue minus refunds, and \"revenue\" "
            "with no other word means net revenue. A refund lowers the net revenue of the day its order "
            "was placed, not of the day the refund was issued.", {
                "ord_id": "Joins to ord_hdr.",
                "rfd_ts": "When the refund was issued, in UTC. Business days are in America/Denver time.",
                "rf_amt": "Amount refunded, in cents.",
                "rsn": "Reason: DM = damaged, WI = wrong item, TS = too small, TL = too large, "
                       "CM = changed mind."}),
    "tkt": ("Support tickets, one row each.", {
        "cst_id": "Joins to cst.", "ord_id": "Joins to ord_hdr.",
        "opn_ts": "When the ticket was opened, in UTC. Business days are in America/Denver time."}),
    "rvw": ("Product reviews, one row each.", {
        "prd_id": "Joins to prd.", "cst_id": "Joins to cst.", "rtg": "Stars, 1 to 5."}),
    "sales_export": ("Frozen copy made on 2 April 2026 with old definitions. Do not use it.", {}),
}

PRIMARY_KEYS = {"cst": ["cst_id"], "prd": ["prd_id"], "ord_hdr": ["ord_id"], "ord_ln": ["ord_id", "ln_no"],
                "rfd": ["rfd_id"], "tkt": ["tkt_id"], "rvw": ["rvw_id"]}
FOREIGN_KEYS = {"ord_hdr": {"cst_id": "cst"}, "ord_ln": {"ord_id": "ord_hdr", "prd_id": "prd"},
                "rfd": {"ord_id": "ord_hdr"}, "tkt": {"cst_id": "cst", "ord_id": "ord_hdr"},
                "rvw": {"prd_id": "prd", "cst_id": "cst"}}

_STATUS = "CASE o.sts WHEN 'S' THEN 'settled' WHEN 'H' THEN 'on_hold' WHEN 'C' THEN 'cancelled' " \
          "ELSE 'payment_failed' END"
_CHANNEL = "CASE o.chn WHEN 'W' THEN 'web' WHEN 'S' THEN 'store' ELSE 'phone' END"
_SEGMENT = "CASE c.seg WHEN 'B' THEN 'business' ELSE 'retail' END"
_ORDER_DAY = "to_date(from_utc_timestamp(o.ord_ts, 'America/Denver'))"
_SIGNUP_DAY = "to_date(CAST(c.sgn_dt AS STRING), 'yyyyMMdd')"

_ORDER_DIMENSIONS = f"""
  - name: order_date
    expr: order_date
    comment: Business day the order was placed, America/Denver time (ord_hdr.ord_ts is in UTC)
  - name: order_month
    expr: date_trunc('MONTH', order_date)
    comment: First day of the business month the order was placed
  - name: status
    expr: status
    comment: settled (paid), on_hold, cancelled or payment_failed (S, H, C, F in ord_hdr.sts). Only settled orders are sales
  - name: channel
    expr: channel
    comment: web, store or phone (W, S, P in ord_hdr.chn)
  - name: customer_id
    expr: customer_id
  - name: segment
    expr: segment
    comment: retail or business (R, B in cst.seg)
  - name: state
    expr: state
    comment: US state of the customer, two-letter code (cst.stt)
  - name: city
    expr: city
    comment: City of the customer (cst.cty)"""

# {name}: YAML 1.1. "{schema}" becomes the full name of the schema `documented`.
METRIC_VIEWS = {
    "sales_metrics": f"""version: 1.1
comment: Orders and revenue. One row of the source is one order, with at most one refund. Use it instead of sales_export, a frozen copy of 2 April 2026 with old definitions.
source: |
  SELECT o.ord_id AS order_id, o.cst_id AS customer_id, {_ORDER_DAY} AS order_date,
         {_STATUS} AS status, {_CHANNEL} AS channel,
         CASE o.pay_mt WHEN 'CC' THEN 'credit_card' WHEN 'PP' THEN 'paypal' WHEN 'GC' THEN 'gift_card'
              ELSE 'bank_transfer' END AS payment_method,
         {_SEGMENT} AS segment, c.stt AS state, c.cty AS city, {_SIGNUP_DAY} AS signup_date,
         l.gross, l.discount, r.ord_id AS refunded_order, COALESCE(r.rf_amt, 0) / 100 AS refund
  FROM {{schema}}.ord_hdr o
  JOIN {{schema}}.cst c ON c.cst_id = o.cst_id
  JOIN (SELECT ord_id, SUM(qty * prc * (1 - dsc / 100)) AS gross, SUM(qty * prc * dsc / 100) AS discount
        FROM {{schema}}.ord_ln GROUP BY ord_id) l ON l.ord_id = o.ord_id
  LEFT JOIN {{schema}}.rfd r ON r.ord_id = o.ord_id
dimensions:{_ORDER_DIMENSIONS}
  - name: payment_method
    expr: payment_method
    comment: credit_card, paypal, gift_card or bank_transfer (CC, PP, GC, BT in ord_hdr.pay_mt)
  - name: signup_date
    expr: signup_date
    comment: Day the customer signed up, as a date
measures:
  - name: orders
    expr: COUNT(1)
    comment: Orders placed, in any status
  - name: settled_orders
    expr: COUNT(1) FILTER (WHERE status = 'settled')
    comment: Orders that are sales
  - name: gross_revenue
    expr: SUM(gross) FILTER (WHERE status = 'settled')
    comment: Dollars after discounts and before refunds, settled orders only. The sum of qty * prc * (1 - dsc / 100), where dsc is a percentage
  - name: refunds_on_orders
    expr: SUM(refund) FILTER (WHERE status = 'settled')
    comment: Dollars refunded, counted on the day the order was placed
  - name: net_revenue
    expr: SUM(gross - refund) FILTER (WHERE status = 'settled')
    comment: Gross revenue minus refunds, in dollars. Revenue with no other word means this. A refund counts on the day the order was placed, not on the day it was issued
  - name: discount_given
    expr: SUM(discount) FILTER (WHERE status = 'settled')
    comment: Dollars of discount on settled orders
  - name: refunded_orders
    expr: COUNT(refunded_order) FILTER (WHERE status = 'settled')
    comment: Settled orders with a refund
  - name: buyers
    expr: COUNT(DISTINCT customer_id) FILTER (WHERE status = 'settled')
    comment: Different customers with at least one settled order
""",
    "product_metrics": f"""version: 1.1
comment: Sales by product and category. One row of the source is one product on an order. Always gross, because refunds belong to an order and not to a product.
source: |
  SELECT o.ord_id AS order_id, o.cst_id AS customer_id, {_ORDER_DAY} AS order_date,
         {_STATUS} AS status, {_CHANNEL} AS channel, {_SEGMENT} AS segment, c.stt AS state, c.cty AS city,
         p.prd_nm AS product_name, p.cat AS category, p.dsc_fl = 1 AS is_discontinued,
         l.qty AS quantity, l.qty * l.prc * (1 - l.dsc / 100) AS gross
  FROM {{schema}}.ord_ln l
  JOIN {{schema}}.ord_hdr o ON o.ord_id = l.ord_id
  JOIN {{schema}}.cst c ON c.cst_id = o.cst_id
  JOIN {{schema}}.prd p ON p.prd_id = l.prd_id
dimensions:
  - name: product_name
    expr: product_name
  - name: category
    expr: category
  - name: is_discontinued
    expr: is_discontinued
    comment: True if we no longer sell the product (1 in prd.dsc_fl). Nothing to do with discounts{_ORDER_DIMENSIONS}
measures:
  - name: units_sold
    expr: SUM(quantity) FILTER (WHERE status = 'settled')
    comment: Units on settled orders
  - name: gross_revenue
    expr: SUM(gross) FILTER (WHERE status = 'settled')
    comment: Dollars after discounts and before refunds, settled orders only
  - name: buyers
    expr: COUNT(DISTINCT customer_id) FILTER (WHERE status = 'settled')
    comment: Different customers with a settled order for the product
""",
    "refund_metrics": f"""version: 1.1
comment: Refunds by the day they were issued. For net revenue use sales_metrics.
source: |
  SELECT to_date(from_utc_timestamp(r.rfd_ts, 'America/Denver')) AS refund_date,
         CASE r.rsn WHEN 'DM' THEN 'damaged' WHEN 'WI' THEN 'wrong_item' WHEN 'TS' THEN 'too_small'
              WHEN 'TL' THEN 'too_large' ELSE 'changed_mind' END AS reason,
         c.stt AS state, r.rf_amt / 100 AS amount
  FROM {{schema}}.rfd r
  JOIN {{schema}}.ord_hdr o ON o.ord_id = r.ord_id
  JOIN {{schema}}.cst c ON c.cst_id = o.cst_id
dimensions:
  - name: refund_date
    expr: refund_date
    comment: Business day the refund was issued, America/Denver time (rfd.rfd_ts is in UTC)
  - name: refund_month
    expr: date_trunc('MONTH', refund_date)
    comment: First day of the business month the refund was issued
  - name: reason
    expr: reason
    comment: damaged, wrong_item, too_small, too_large or changed_mind (DM, WI, TS, TL, CM in rfd.rsn)
  - name: state
    expr: state
    comment: US state of the customer, two-letter code
measures:
  - name: refunds_issued
    expr: COUNT(1)
  - name: refund_amount
    expr: SUM(amount)
    comment: Dollars refunded (rfd.rf_amt is in cents)
""",
    "customer_metrics": f"""version: 1.1
comment: Customers, one row each, with or without orders.
source: |
  SELECT c.cst_id AS customer_id, {_SIGNUP_DAY} AS signup_date, {_SEGMENT} AS segment,
         c.stt AS state, c.cty AS city
  FROM {{schema}}.cst c
dimensions:
  - name: signup_date
    expr: signup_date
    comment: Day the customer signed up, as a date (cst.sgn_dt is an integer, yyyymmdd)
  - name: segment
    expr: segment
    comment: retail or business (R, B in cst.seg)
  - name: state
    expr: state
    comment: US state, two-letter code
  - name: city
    expr: city
  - name: customer_id
    expr: customer_id
measures:
  - name: customers
    expr: COUNT(1)
""",
}

# What the metric views do not say: {fact: why}. No question of the bank depends on one of them.
NOT_IN_METRIC_VIEWS = {
    "ticket_clock": "no metric view reads the support tickets",
    "other_rows": "no metric view has one row per product, ticket or review",
    "joins": "the views perform the joins between orders, customers, products and refunds, and do not "
             "describe them; no view reads tickets or reviews",
    "list_price": "no metric view has the list price",
    "rating": "no metric view reads the reviews",
}

# Words that prove a fact is there, all of them: {fact: (in FACTS, in COMMENTS, in METRIC_VIEWS)}.
FACT_MARKS = {
    "status": (("ord_hdr.sts", "S = settled (paid)", "H = on hold", "C = cancelled", "F = payment failed",
                "Only settled orders are sales", "revenue, discounts, units sold and buyers"),
               ("S = settled (paid)", "H = on hold", "C = cancelled", "F = payment failed",
                "Only settled orders are sales", "revenue, discounts, units sold and buyers"),
               ("settled (paid), on_hold, cancelled or payment_failed (S, H, C, F in ord_hdr.sts)",
                "Only settled orders are sales", "before refunds, settled orders only",
                "discount on settled orders", "Units on settled orders", "at least one settled order",
                "Orders that are sales", "customers with a settled order")),
    "utc": (("ord_hdr.ord_ts and rfd.rfd_ts are in UTC", "days and months are in America/Denver"),
            ("When the order was placed, in UTC", "Business days and months are in America/Denver",
             "When the refund was issued, in UTC", "Business days are in America/Denver"),
            ("ord_hdr.ord_ts is in UTC", "rfd.rfd_ts is in UTC", "placed, America/Denver time",
             "issued, America/Denver time", "First day of the business month")),
    "ticket_clock": (("tkt.opn_ts is in UTC",), ("ticket was opened, in UTC",), ()),
    "discount": (("ord_ln.prc", "before the discount", "discount in percent", "qty * prc * (1 - dsc / 100)"),
                 ("before the discount", "Discount in percent", "qty * prc * (1 - dsc / 100)"),
                 ("after discounts", "dsc is a percentage", "qty * prc * (1 - dsc / 100)")),
    "net": (("gross revenue minus refunds", "no other word means net", "always gross: refunds belong to an order"),
            ("gross revenue minus refunds", "no other word means net", "always gross: refunds belong to an order"),
            ("Gross revenue minus refunds", "no other word means this",
             "Always gross, because refunds belong to an order")),
    "refund_date": (("not of the day the refund was issued",), ("not of the day the refund was issued",),
                    ("not on the day it was issued", "counted on the day the order was placed")),
    "cents": (("rfd.rf_amt is in cents",), ("refunded, in cents",), ("rfd.rf_amt is in cents",)),
    "reason": (("DM = damaged", "WI = wrong item", "TS = too small", "TL = too large", "CM = changed mind"),
               ("DM = damaged", "WI = wrong item", "TS = too small", "TL = too large", "CM = changed mind"),
               ("damaged, wrong_item, too_small, too_large or changed_mind (DM, WI, TS, TL, CM in rfd.rsn)",)),
    "codes": (("W = website, S = store, P = phone", "CC = credit card, PP = PayPal, GC = gift card, BT = bank transfer"),
              ("W = website, S = store, P = phone", "CC = credit card, PP = PayPal, GC = gift card, BT = bank transfer"),
              ("web, store or phone (W, S, P in ord_hdr.chn)",
               "credit_card, paypal, gift_card or bank_transfer (CC, PP, GC, BT in ord_hdr.pay_mt)")),
    "segment": (("R = retail, B = business",), ("R = retail, B = business",), ("retail or business (R, B in cst.seg)",)),
    "int_date": (("yyyymmdd",), ("yyyymmdd",), ("cst.sgn_dt is an integer, yyyymmdd",)),
    "state": (("two-letter code", "cst.cty is the city"), ("two-letter code", "City."),
              ("two-letter code", "(cst.stt)", "(cst.cty)")),
    "discontinued": (("prd.dsc_fl is 1 for a discontinued", "nothing to do with discounts"),
                     ("1 = discontinued", "Nothing to do with discounts"),
                     ("no longer sell the product (1 in prd.dsc_fl)", "Nothing to do with discounts")),
    "decoy": (("frozen copy", "2 April 2026", "Do not use it"), ("Frozen copy", "2 April 2026", "Do not use it"),
              ("instead of sales_export, a frozen copy", "2 April 2026")),
    "rows": (("one row per customer", "one row per order, in any status", "one row per product on an order"),
             ("Customers, one row each", "Orders, one row each, in any status", "one row per product on an order"),
             ("Customers, one row each", "One row of the source is one order", "Orders placed, in any status",
              "one product on an order")),
    "one_refund": (("at most one refund",), ("at most one per order",), ("at most one refund",)),
    "other_rows": (("prd has one row per product, tkt one per support ticket, rvw one per product review",),
                   ("Products, one row each", "Support tickets, one row each", "Product reviews, one row each"), ()),
    "joins": (("ord_hdr.cst_id, tkt.cst_id and rvw.cst_id to cst", "ord_ln.ord_id, rfd.ord_id and tkt.ord_id to ord_hdr",
               "ord_ln.prd_id and rvw.prd_id to prd"),
              ("Joins to cst.", "Joins to ord_hdr.", "Joins to prd."), ()),
    "list_price": (("list price in dollars",), ("List price in dollars",), ()),
    "rating": (("stars, 1 to 5",), ("Stars, 1 to 5",), ()),
}


def glossary():
    """The facts as a block of text for a prompt."""
    return "Facts about the data:\n" + "\n".join(f"- {fact}" for fact in FACTS.values())
