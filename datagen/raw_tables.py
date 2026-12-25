"""The same shop as a source system would store it: the tables the model has to query.

What makes them hard, and all of it is common in real databases:

- short column names (`sts`, `dsc`, `chn`) and codes instead of words
- `C` means cancelled, not completed; `dsc` is a percentage; `dsc_fl` is not about discounts
- refunds are in cents, everything else is in dollars
- timestamps are in UTC, but the business day is in Denver; one date is an integer, yyyymmdd
- `sales_export` has friendly names and wrong numbers: a frozen copy nobody deleted
"""

STATUS = {"settled": "S", "on_hold": "H", "cancelled": "C", "payment_failed": "F"}
PAYMENT = {"credit_card": "CC", "paypal": "PP", "gift_card": "GC", "bank_transfer": "BT"}
CHANNEL = {"web": "W", "store": "S", "phone": "P"}
SEGMENT = {"retail": "R", "business": "B"}
REASON = {"damaged": "DM", "wrong_item": "WI", "too_small": "TS", "too_large": "TL",
          "changed_mind": "CM"}
EXPORT_DATE = "2026-04-02"        # the day somebody made `sales_export`

# Column types, in the order the model sees them.
SCHEMAS = {
    "cst": "cst_id STRING, fnm STRING, lnm STRING, eml STRING, sgn_dt INT, cty STRING, stt STRING, "
           "seg STRING",
    "prd": "prd_id STRING, prd_nm STRING, cat STRING, prc DECIMAL(10,2), dsc_fl INT",
    "ord_hdr": "ord_id STRING, cst_id STRING, ord_ts TIMESTAMP, sts STRING, pay_mt STRING, chn STRING",
    "ord_ln": "ord_id STRING, ln_no INT, prd_id STRING, qty INT, prc DECIMAL(10,2), dsc INT",
    "rfd": "rfd_id STRING, ord_id STRING, rfd_ts TIMESTAMP, rf_amt BIGINT, rsn STRING",
    "tkt": "tkt_id STRING, cst_id STRING, ord_id STRING, opn_ts TIMESTAMP, chn STRING, sbj STRING, "
           "bdy STRING",
    "rvw": "rvw_id STRING, prd_id STRING, cst_id STRING, rvw_dt DATE, rtg INT, txt STRING",
    "sales_export": "order_id STRING, order_date DATE, customer_id STRING, status STRING, "
                    "total_amount DECIMAL(12,2)",
}


def make_export(shop):
    """The stale decoy: orders up to 1 April, UTC dates, and totals without the discounts."""
    before_discount = {}
    for line in shop["order_lines"]:
        before_discount[line["order_id"]] = (before_discount.get(line["order_id"], 0)
                                             + line["quantity"] * line["unit_price"])
    return [(o["order_id"], o["order_ts_utc"].date(), o["customer_id"],
             "completed" if o["status"] == "settled" else o["status"], before_discount[o["order_id"]])
            for o in shop["orders"] if o["order_ts_utc"].date().isoformat() < EXPORT_DATE]


def make_raw_tables(shop):
    """{table: list of tuples}, in the column order of SCHEMAS."""
    return {
        "cst": [(c["customer_id"], c["first_name"], c["last_name"], c["email"],
                 int(c["signup_date"].strftime("%Y%m%d")), c["city"], c["state"],
                 SEGMENT[c["segment"]]) for c in shop["customers"]],
        "prd": [(p["product_id"], p["product_name"], p["category"], p["list_price"],
                 int(p["is_discontinued"])) for p in shop["products"]],
        "ord_hdr": [(o["order_id"], o["customer_id"], o["order_ts_utc"], STATUS[o["status"]],
                     PAYMENT[o["payment_method"]], CHANNEL[o["channel"]]) for o in shop["orders"]],
        "ord_ln": [(n["order_id"], n["line_number"], n["product_id"], n["quantity"],
                    n["unit_price"], n["discount_pct"]) for n in shop["order_lines"]],
        "rfd": [(r["refund_id"], r["order_id"], r["refund_ts_utc"], round(r["amount"] * 100),
                 REASON[r["reason"]]) for r in shop["refunds"]],
        "tkt": [(t["ticket_id"], t["customer_id"], t["order_id"], t["opened_ts_utc"], t["channel"],
                 t["subject"], t["body"]) for t in shop["tickets"]],
        "rvw": [(r["review_id"], r["product_id"], r["customer_id"], r["review_date"], r["rating"],
                 r["review_text"]) for r in shop["reviews"]],
        "sales_export": make_export(shop),
    }
