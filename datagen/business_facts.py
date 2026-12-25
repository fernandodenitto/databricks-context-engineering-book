"""What somebody at Lakeshore Outfitters has to tell you before you can query the raw tables.

The same facts, written three times, once for each place a model can read them:

1. FACTS          plain sentences, to paste in a prompt
2. COMMENTS       on the tables and columns of the schema `documented`
3. METRIC_VIEWS   names, comments and formulas of four metric views

Experiment 2 compares the places. That is fair only if no place has a fact the others lack, so a
test checks FACT_MARKS: for each fact, words that must appear in each of the three.
"""

FACTS = {
    "status": "ord_hdr.sts is the order status: S = settled (paid), H = on hold, C = cancelled, "
              "F = payment failed. Only settled orders are sales: count revenue, discounts, units sold "
              "and buyers on settled orders only.",
    "utc": "ord_hdr.ord_ts, rfd.rfd_ts and tkt.opn_ts are in UTC. Business days and months are in "
           "America/Denver time.",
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
        "ord_ts": "When the order was placed, in UTC. Business days and months are in America/Denver time.",
        "sts": "Order status: S = settled (paid), H = on hold, C = cancelled, F = payment failed. Only "
               "settled orders are sales: count revenue, discounts, units sold and buyers on settled "
               "orders only.",
        "pay_mt": "Payment method: CC = credit card, PP = PayPal, GC = gift card, BT = bank transfer.",
        "chn": "Sales channel: W = website, S = store, P = phone."}),
    "ord_ln": ("Order lines, one row per product on an order. Gross revenue is the sum of "
               "qty * prc * (1 - dsc / 100). Figures by product or category are always gross: refunds "
               "belong to an order, not to a product.", {
                   "prc": "Price of one unit in dollars, before the discount.",
                   "dsc": "Discount in percent, 0 to 100."}),
    "rfd": ("Refunds, at most one per order. Net revenue is gross revenue minus refunds, and \"revenue\" "
            "with no other word means net revenue. A refund lowers the net revenue of the day its order "
            "was placed, not of the day the refund was issued.", {
                "rfd_ts": "When the refund was issued, in UTC. Business days are in America/Denver time.",
                "rf_amt": "Amount refunded, in cents.",
                "rsn": "Reason: DM = damaged, WI = wrong item, TS = too small, TL = too large, "
                       "CM = changed mind."}),
    "tkt": ("Support tickets, one row each.", {
        "opn_ts": "When the ticket was opened, in UTC. Business days are in America/Denver time."}),
    "rvw": ("Product reviews, one row each.", {"rtg": "Stars, 1 to 5."}),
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
    comment: Business day the order was placed, America/Denver time (the tables store UTC)
  - name: order_month
    expr: date_trunc('MONTH', order_date)
    comment: First day of the business month the order was placed
  - name: status
    expr: status
    comment: settled (paid), on_hold, cancelled or payment_failed. Only settled orders are sales
  - name: channel
    expr: channel
    comment: web, store or phone
  - name: customer_id
    expr: customer_id
  - name: segment
    expr: segment
    comment: retail or business
  - name: state
    expr: state
    comment: US state of the customer, two-letter code
  - name: city
    expr: city"""

# {name}: YAML 1.1. "{schema}" becomes the full name of the schema `documented`.
METRIC_VIEWS = {
    "sales_metrics": f"""version: 1.1
comment: Orders and revenue. Use it instead of sales_export, a frozen copy of 2 April 2026 with old definitions.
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
    comment: credit_card, paypal, gift_card or bank_transfer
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
    comment: Dollars after discounts and before refunds, settled orders only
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
    comment: Settled orders with a full or partial refund
  - name: buyers
    expr: COUNT(DISTINCT customer_id) FILTER (WHERE status = 'settled')
    comment: Different customers with at least one settled order
""",
    "product_metrics": f"""version: 1.1
comment: Sales by product and category. Always gross, because refunds belong to an order and not to a product.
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
    comment: True if we no longer sell the product. Nothing to do with discounts{_ORDER_DIMENSIONS}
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
    comment: Business day the refund was issued, America/Denver time (the tables store UTC)
  - name: refund_month
    expr: date_trunc('MONTH', refund_date)
    comment: First day of the business month the refund was issued
  - name: reason
    expr: reason
    comment: damaged, wrong_item, too_small, too_large or changed_mind
  - name: state
    expr: state
    comment: US state of the customer, two-letter code
measures:
  - name: refunds_issued
    expr: COUNT(1)
  - name: refund_amount
    expr: SUM(amount)
    comment: Dollars refunded (the table stores cents)
""",
    "customer_metrics": f"""version: 1.1
comment: Customers, with or without orders.
source: |
  SELECT c.cst_id AS customer_id, {_SIGNUP_DAY} AS signup_date, {_SEGMENT} AS segment,
         c.stt AS state, c.cty AS city
  FROM {{schema}}.cst c
dimensions:
  - name: signup_date
    expr: signup_date
    comment: Day the customer signed up, as a date (the table stores an integer, yyyymmdd)
  - name: segment
    expr: segment
    comment: retail or business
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

# Words that prove a fact is there: (in FACTS, in COMMENTS, in METRIC_VIEWS).
FACT_MARKS = {
    "status": ("Only settled orders are sales", "Only settled orders are sales", "Only settled orders are sales"),
    "utc": ("America/Denver", "America/Denver", "America/Denver"),
    "discount": ("discount in percent", "Discount in percent", "after discounts"),
    "net": ("no other word means net", "no other word means net", "no other word means this"),
    "refund_date": ("not of the day the refund was issued", "not of the day the refund was issued",
                    "not on the day it was issued"),
    "cents": ("in cents", "in cents", "cents"),
    "reason": ("wrong item", "wrong item", "wrong_item"),
    "codes": ("W = website", "W = website", "web, store or phone"),
    "segment": ("B = business", "B = business", "retail or business"),
    "int_date": ("yyyymmdd", "yyyymmdd", "yyyymmdd"),
    "state": ("two-letter code", "two-letter code", "two-letter code"),
    "discontinued": ("nothing to do with discounts", "Nothing to do with discounts",
                     "Nothing to do with discounts"),
    "decoy": ("frozen copy", "Frozen copy", "frozen copy"),
}


def glossary():
    """The facts as a block of text for a prompt."""
    return "Facts about the data:\n" + "\n".join(f"- {fact}" for fact in FACTS.values())
