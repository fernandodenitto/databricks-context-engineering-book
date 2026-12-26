"""The question bank: text-to-SQL questions with an answer that SQL can compute.

A template is one kind of question. It has several wordings and several sets of parameters, and
one truth query over the clean tables in the schema `shop`. The model never sees that schema.

- The truth is computed when an experiment starts, never stored here.
- `traps` names the facts a reader of the raw tables must know. No trap means the column names
  are enough.
- The split is by template: a template is either in `dev` or in `heldout`, never in both. Look at
  `dev` as often as you like. Run `heldout` once, at the end.
- A question is *weak* if a plausible wrong query returns the right answer (see `mistakes.py`). No
  `dev` question is weak. The weak `heldout` questions stay in the bank, listed in `weak.json`, and
  `usable` leaves them out of a run.
"""

import json
import pathlib
import random

MONTHS = {"2026-01": "January 2026", "2026-02": "February 2026", "2026-03": "March 2026",
          "2026-04": "April 2026", "2026-05": "May 2026", "2026-06": "June 2026"}
STATES = {"CO": "Colorado", "WA": "Washington", "OR": "Oregon", "UT": "Utah", "MT": "Montana",
          "ID": "Idaho"}
WORDS = {"web": "on the website", "store": "in the store", "phone": "by phone",
         "credit_card": "credit card", "paypal": "PayPal", "gift_card": "gift card",
         "bank_transfer": "bank transfer", "on_hold": "on hold", "cancelled": "cancelled",
         "payment_failed": "marked as payment failed", "settled": "settled",
         "damaged": "it was damaged", "wrong_item": "it was the wrong item",
         "too_small": "it was too small", "too_large": "it was too large",
         "changed_mind": "the customer changed their mind"}
DAYS = {"2026-02-21": "21 February 2026", "2026-03-14": "14 March 2026", "2026-04-18": "18 April 2026",
        "2026-05-09": "9 May 2026", "2026-05-23": "23 May 2026", "2026-06-13": "13 June 2026",
        "2026-03-07": "7 March 2026"}
PICK_SEED = 7

M = [{"m": m} for m in ("2026-06", "2026-03", "2026-05", "2026-02", "2026-04", "2026-01")]
S = [{"s": s} for s in ("CO", "OR", "MT", "WA", "UT", "ID")]
C = [{"c": c} for c in ("Camping", "Apparel", "Gear", "Hiking", "Footwear", "Water")]
CH = [{"ch": c} for c in ("phone", "web", "store")]
P = [{"p": p} for p in ("Drizzle Rain Shell", "Ridgeline 2P Tent", "Lumen 400 Headlamp",
                        "Cascade Hiking Boots", "Driftline Paddle", "Alpenglow Fleece")]


def mix(*lists):
    """Pair parameter lists position by position; short lists start again."""
    n = max(len(x) for x in lists)
    return [{k: v for part in lists for k, v in part[i % len(part)].items()} for i in range(n)]


ORDERS = "orders o JOIN customers c USING (customer_id)"
LINES = "order_lines l JOIN orders o USING (order_id) JOIN products p USING (product_id)"
IN_MONTH = "date_format(o.order_date, 'yyyy-MM') = '{m}'"
NET = "SUM(o.gross_amount) - SUM(COALESCE(r.amount, 0))"
REFUNDED = "LEFT JOIN refunds r USING (order_id)"
NET_ROW = "(o.gross_amount - COALESCE(r.amount, 0))"
IN_BOTH = "date_format(o.order_date, 'yyyy-MM') IN ('{a}', '{b}')"
SIGNED = "CASE WHEN date_format(o.order_date, 'yyyy-MM') = '{b}' THEN 1 ELSE -1 END"     # {b} minus {a}
TWO_MONTHS = [{"a": a, "b": b, "m1": MONTHS[a], "m2": MONTHS[b]} for a, b in
              (("2026-04", "2026-05"), ("2026-03", "2026-05"), ("2026-02", "2026-04"),
               ("2026-05", "2026-06"), ("2026-02", "2026-03"), ("2026-01", "2026-03"))]

# id: (difficulty, traps, wordings, truth SQL, parameters). None among the parameters is a question
# taken out after the pilot: its number is never used again.
TEMPLATES = {
    # ---------------------------------------------------- the column names are enough
    "customers_in_state": ("medium", ["state"], [
        "How many customers live in {s_name}?", "Count the customers with an address in {s_name}."],
        "SELECT COUNT(*) FROM customers WHERE state = '{s}'", S),
    "average_rating": ("easy", [], [
        "What is the average review rating of the {p}? Round to two decimals.",
        "How many stars does the {p} get on average? Round to two decimals."],
        "SELECT ROUND(AVG(rating), 2) FROM reviews JOIN products USING (product_id) "
        "WHERE product_name = '{p}'", P),
    "low_reviews": ("easy", [], [
        "How many reviews of {c} products gave 2 stars or fewer?",
        "Count the reviews with a rating of 1 or 2 for products in the {c} category."],
        "SELECT COUNT(*) FROM reviews JOIN products USING (product_id) "
        "WHERE category = '{c}' AND rating <= 2", C),
    "orders_by_customer": ("easy", [], [
        "How many orders has customer {id} placed, whatever their status?",
        "Customer {id}: number of orders in total, in any status?"],
        "SELECT COUNT(*) FROM orders WHERE customer_id = '{id}'",
        [{"id": f"C{n:05d}"} for n in (12, 57, 102, 204, 288, 333)]),
    "dearest_product": ("easy", [], [
        "Which {c} product has the highest list price? Give the product name.",
        "Name the most expensive product, by list price, in the {c} category."],
        "SELECT product_name FROM products WHERE category = '{c}' ORDER BY list_price DESC LIMIT 1", C),
    "customers_with_tickets": ("medium", ["state"], [
        "How many different customers from {s_name} have opened a support ticket?",
        "Count the distinct customers in {s_name} who wrote to support at least once."],
        "SELECT COUNT(DISTINCT customer_id) FROM tickets JOIN customers USING (customer_id) "
        "WHERE state = '{s}'", S),
    "orders_with_product": ("easy", [], [
        "How many orders contain the {p}, whatever the order status?",
        "In how many orders, in any status, does the {p} appear?"],
        "SELECT COUNT(DISTINCT order_id) FROM order_lines JOIN products USING (product_id) "
        "WHERE product_name = '{p}'", P),
    "average_list_price": ("easy", [], [
        "What is the average list price of {c} products, in dollars? Round to two decimals.",
        "Average list price in the {c} category, in dollars, rounded to two decimals?"],
        "SELECT ROUND(AVG(list_price), 2) FROM products WHERE category = '{c}'", C),
    "tickets_from_repeat_buyers": ("easy", [], [
        "How many support tickets came from customers who have placed {n} or more orders, in any status?",
        "Count the tickets opened by customers with at least {n} orders of any status."],
        "SELECT COUNT(*) FROM tickets WHERE customer_id IN "
        "(SELECT customer_id FROM orders GROUP BY customer_id HAVING COUNT(*) >= {n})",
        [{"n": n} for n in (10, 12, 8, 14, 9, 11)]),

    # ------------------------------------------------------------ one fact is needed
    "orders_with_status": ("medium", ["status"], [
        "How many orders are {st_name}?", "Count all orders that are {st_name}."],
        "SELECT COUNT(*) FROM orders WHERE status = '{st}'",
        [{"st": s} for s in ("cancelled", "on_hold", "payment_failed", "settled")]),
    "status_in_state": ("medium", ["status", "state"], [
        "How many orders from customers in {s_name} are {st_name}?",
        "Customers in {s_name}: how many of their orders are {st_name}?"],
        f"SELECT COUNT(*) FROM {ORDERS} WHERE c.state = '{{s}}' AND o.status = '{{st}}'",
        mix(S, [{"st": "cancelled"}, {"st": "on_hold"}, {"st": "settled"}])),
    "orders_by_channel": ("medium", ["codes"], [
        "How many orders were placed {ch_name}, whatever their status?",
        "Count the orders customers placed {ch_name}, in any status."],
        "SELECT COUNT(*) FROM orders WHERE channel = '{ch}'", CH),
    "payment_method_in_state": ("medium", ["codes", "state"], [
        "How many orders from {s_name} customers used {pm_name} as the payment method, in any status?",
        "Count the orders, whatever their status, paid by {pm_name} from customers in {s_name}."],
        f"SELECT COUNT(*) FROM {ORDERS} WHERE c.state = '{{s}}' AND o.payment_method = '{{pm}}'",
        mix(S, [{"pm": p} for p in ("gift_card", "bank_transfer", "paypal", "credit_card")])),
    "business_customers": ("medium", ["codes", "state"], [
        "How many business customers do we have in {s_name}?",
        "Count the customers in {s_name} that belong to the business segment."],
        "SELECT COUNT(*) FROM customers WHERE state = '{s}' AND segment = 'business'", S),
    "discontinued_in_category": ("medium", ["discontinued"], [
        "How many {c} products are discontinued?",
        "In the {c} category, how many products do we no longer sell?"],
        "SELECT COUNT(*) FROM products WHERE category = '{c}' AND is_discontinued", C[:4] + C[5:]),
    "refunds_by_reason": ("medium", ["codes"], [
        "How many refunds were given because {rs_name}?",
        "Count the refunds where the reason was that {rs_name}."],
        "SELECT COUNT(*) FROM refunds WHERE reason = '{rs}'",
        [{"rs": r} for r in ("damaged", "too_small", "changed_mind", "wrong_item", "too_large")]),
    "signups_in_month": ("medium", ["int_date"], [
        "How many customers signed up in {m_name}?", "Number of new sign-ups in {m_name}?"],
        "SELECT COUNT(*) FROM customers WHERE date_format(signup_date, 'yyyy-MM') = '{m}'", M[1:]),
    "signups_between": ("medium", ["int_date"], [
        "How many customers signed up from {d1} to {d2}, both days included?",
        "Count the sign-ups between {d1} and {d2}, first and last day included."],
        "SELECT COUNT(*) FROM customers WHERE signup_date BETWEEN '{a}' AND '{b}'",
        [{"a": "2026-01-10", "b": "2026-02-09", "d1": "10 January 2026", "d2": "9 February 2026"},
         {"a": "2026-02-15", "b": "2026-03-15", "d1": "15 February 2026", "d2": "15 March 2026"},
         {"a": "2026-03-20", "b": "2026-05-04", "d1": "20 March 2026", "d2": "4 May 2026"},
         {"a": "2026-04-25", "b": "2026-05-25", "d1": "25 April 2026", "d2": "25 May 2026"}]),
    "orders_placed_in_month": ("medium", ["utc"], [
        "How many orders were placed in {m_name}, whatever their status?",
        "Number of orders placed in {m_name}, in any status?"],
        f"SELECT COUNT(*) FROM orders o WHERE {IN_MONTH}", M),
    "orders_on_day": ("medium", ["utc"], [
        "How many orders were placed on {d_name}, in any status?",
        "Count all orders, whatever their status, placed on {d_name}."],
        "SELECT COUNT(*) FROM orders WHERE order_date = '{d}'", [{"d": d} if d != "2026-03-14" else None for d in DAYS]),
    "refunds_issued_in_month": ("medium", ["utc"], [
        "How many refunds were issued in {m_name}?", "Count the refunds we issued during {m_name}."],
        "SELECT COUNT(*) FROM refunds WHERE date_format(refund_date, 'yyyy-MM') = '{m}'", M[:5]),
    "units_of_product": ("medium", ["status"], [
        "How many units of the {p} have we sold?", "Total units sold of the {p}?"],
        f"SELECT SUM(l.quantity) FROM {LINES} WHERE o.status = 'settled' AND p.product_name = '{{p}}'", P),
    "refund_total": ("medium", ["cents", "state"], [
        "What is the total amount of all refunds on orders from {s_name} customers, in dollars?",
        "How many dollars did we refund, in total, to customers in {s_name}?"],
        "SELECT SUM(amount) FROM refunds JOIN orders USING (order_id) JOIN customers USING (customer_id) "
        "WHERE state = '{s}'", S),

    # --------------------------------------------------------- several facts together
    "gross_revenue_month": ("hard", ["status", "discount", "utc"], [
        "What was gross revenue in {m_name}, in dollars?",
        "Gross revenue for {m_name}, before refunds, in dollars?"],
        f"SELECT SUM(o.gross_amount) FROM orders o WHERE o.status = 'settled' AND {IN_MONTH}", M),
    "net_revenue_month": ("hard", ["status", "discount", "utc", "cents", "net", "refund_date"], [
        "What was net revenue in {m_name}, in dollars?", "Net revenue for {m_name}, in dollars?"],
        f"SELECT {NET} FROM orders o {REFUNDED} WHERE o.status = 'settled' AND {IN_MONTH}", M[:5] + [None]),
    "revenue_channel_month": ("hard", ["status", "discount", "utc", "cents", "net", "refund_date", "codes"], [
        "How much revenue came from orders placed {ch_name} in {m_name}, in dollars?",
        "Revenue in {m_name} from orders placed {ch_name}, in dollars?"],
        f"SELECT {NET} FROM orders o {REFUNDED} WHERE o.status = 'settled' AND o.channel = '{{ch}}' "
        f"AND {IN_MONTH}", mix(M, CH)[:5] + [None]),
    "revenue_state": ("hard", ["status", "discount", "cents", "net", "state"], [
        "What is our total revenue from customers in {s_name}, in dollars?",
        "How much revenue have customers in {s_name} brought in so far, in dollars?"],
        f"SELECT {NET} FROM {ORDERS} {REFUNDED} WHERE o.status = 'settled' AND c.state = '{{s}}'", S),
    "revenue_business": ("hard", ["status", "discount", "utc", "cents", "net", "refund_date", "codes"], [
        "How much revenue did business customers bring in during {m_name}, in dollars?",
        "Revenue from the business segment in {m_name}, in dollars?"],
        f"SELECT {NET} FROM {ORDERS} {REFUNDED} WHERE o.status = 'settled' "
        f"AND c.segment = 'business' AND {IN_MONTH}", M),
    "gross_category": ("hard", ["status", "discount"], [
        "What is the total gross revenue of the {c} category, in dollars?",
        "Gross revenue from {c} products over the whole period, in dollars?"],
        f"SELECT SUM(l.line_amount) FROM {LINES} WHERE o.status = 'settled' AND p.category = '{{c}}'", C),
    "top_product_with_units": ("hard", ["status", "utc"], [
        "Which product sold the most units in {m_name}, and how many? Return the product name and the units.",
        "Name the best-selling product, by units, in {m_name}. Return its name and the units sold."],
        f"SELECT p.product_name, SUM(l.quantity) FROM {LINES} WHERE o.status = 'settled' AND {IN_MONTH} "
        "GROUP BY p.product_name ORDER BY SUM(l.quantity) DESC LIMIT 1", M[:3] + M[4:5]),
    "top_category_gross": ("hard", ["status", "discount", "utc"], [
        "Which category had the {rank} highest gross revenue in {m_name}? Give the category name.",
        "Rank the categories by gross revenue in {m_name}: which one is {rank}?"],
        f"SELECT category FROM (SELECT p.category, ROW_NUMBER() OVER (ORDER BY SUM(l.line_amount) DESC) n "
        f"FROM {LINES} WHERE o.status = 'settled' AND {IN_MONTH} GROUP BY p.category) t WHERE n = {{k}}",
        mix(M[:5], [{"k": 2, "rank": "second"}, {"k": 3, "rank": "third"}])),
    "refund_amount_month": ("hard", ["cents", "utc"], [
        "How much money did we give back in refunds issued in {m_name}, in dollars?",
        "Total amount, in dollars, of the refunds issued in {m_name}?"],
        "SELECT SUM(amount) FROM refunds WHERE date_format(refund_date, 'yyyy-MM') = '{m}'", M[:5]),
    "refund_amount_reason": ("hard", ["cents", "codes"], [
        "How many dollars did we refund because {rs_name}?",
        "Total refunded, in dollars, where the reason was that {rs_name}?"],
        "SELECT SUM(amount) FROM refunds WHERE reason = '{rs}'",
        [{"rs": r} for r in ("wrong_item", "too_large", "damaged", "changed_mind", "too_small")]),
    "average_order_value": ("hard", ["status", "discount", "utc"], [
        "What was the average gross revenue per settled order in {m_name}, in dollars? Round to two decimals.",
        "Gross revenue divided by the number of settled orders, {m_name}, in dollars, two decimals?"],
        f"SELECT ROUND(AVG(o.gross_amount), 2) FROM orders o WHERE o.status = 'settled' AND {IN_MONTH}", M),
    "customers_over_amount": ("hard", ["status", "discount", "cents", "net", "state"], [
        "How many customers in {s_name} have brought in more than {x} dollars of revenue in total?",
        "Count the customers from {s_name} whose total revenue is above {x} dollars."],
        f"SELECT COUNT(*) FROM (SELECT o.customer_id FROM {ORDERS} {REFUNDED} WHERE o.status = 'settled' "
        f"AND c.state = '{{s}}' GROUP BY o.customer_id HAVING {NET} > {{x}}) t",
        mix(S, [{"x": 3000}, {"x": 3000}, {"x": 3000}, {"x": 5000}, {"x": 5000}, {"x": 5000}])),
    "refund_rate_channel": ("hard", ["status", "codes"], [
        "What percentage of settled orders placed {ch_name} were refunded, fully or in part? "
        "Answer from 0 to 100 with one decimal.",
        "Of the settled orders placed {ch_name}, what percentage had a refund? "
        "Answer from 0 to 100 with one decimal."],
        f"SELECT ROUND(100.0 * COUNT(r.refund_id) / COUNT(*), 1) FROM orders o {REFUNDED} "
        "WHERE o.status = 'settled' AND o.channel = '{ch}'", CH),
    "cancelled_share": ("hard", ["status", "utc"], [
        "What percentage of all orders placed in {m_name} were cancelled? "
        "Answer from 0 to 100 with one decimal.",
        "Share of orders placed in {m_name} that were cancelled, as a percentage from 0 to 100 "
        "with one decimal?"],
        "SELECT ROUND(100.0 * SUM(CASE WHEN o.status = 'cancelled' THEN 1 ELSE 0 END) / COUNT(*), 1) "
        f"FROM orders o WHERE {IN_MONTH}", M),
    "net_revenue_change": ("hard", ["status", "discount", "utc", "cents", "net", "refund_date"], [
        "By how many dollars did net revenue change from {m1} to {m2}? Use a minus sign for a fall.",
        "Net revenue in {m2} minus net revenue in {m1}, in dollars?"],
        "SELECT SUM(CASE WHEN date_format(o.order_date, 'yyyy-MM') = '{b}' THEN 1 ELSE -1 END * "
        f"(o.gross_amount - COALESCE(r.amount, 0))) FROM orders o {REFUNDED} WHERE o.status = 'settled' "
        "AND date_format(o.order_date, 'yyyy-MM') IN ('{a}', '{b}')",
        [{"a": a, "b": b, "m1": MONTHS[a], "m2": MONTHS[b]} for a, b in
         (("2026-04", "2026-05"), ("2026-05", "2026-06"), ("2026-03", "2026-04"),
          ("2026-02", "2026-03"), ("2026-03", "2026-06"))]),
    "units_discontinued": ("hard", ["status", "discontinued", "utc"], [
        "How many units of discontinued products did we sell in {m_name}?",
        "Units sold in {m_name}, counting only products that are now discontinued?"],
        f"SELECT SUM(l.quantity) FROM {LINES} WHERE o.status = 'settled' AND p.is_discontinued "
        f"AND {IN_MONTH}", M),
    "signups_with_orders": ("hard", ["status", "int_date"], [
        "Of the customers who signed up in {m_name}, how many have {n} or more settled orders?",
        "How many customers who signed up in {m_name} have gone on to place at least {n} settled orders?"],
        "SELECT COUNT(*) FROM customers c WHERE date_format(c.signup_date, 'yyyy-MM') = '{m}' AND "
        "(SELECT COUNT(*) FROM orders o WHERE o.customer_id = c.customer_id AND o.status = 'settled') >= {n}",
        mix(M[1:], [{"n": n} for n in (6, 4, 8, 5, 7)])),
    "gross_by_channel": ("hard", ["status", "discount", "utc", "codes"], [
        "Gross revenue in {m_name} by sales channel, in dollars: one row per channel, with the channel "
        "and the amount.",
        "Split the gross revenue of {m_name} by channel. Return the channel and the dollars."],
        f"SELECT o.channel, SUM(o.gross_amount) FROM orders o WHERE o.status = 'settled' AND {IN_MONTH} "
        "GROUP BY o.channel", M),
    "top_cities_with_revenue": ("hard", ["status", "discount", "utc"], [
        "What are the top three customer cities by gross revenue in {m_name}? Return the city and the "
        "dollars, best first.",
        "Name the three cities whose customers brought the highest gross revenue in {m_name}, highest "
        "first. Return the city and the dollars."],
        f"SELECT c.city, SUM(o.gross_amount) FROM {ORDERS} WHERE o.status = 'settled' AND {IN_MONTH} "
        "GROUP BY c.city ORDER BY SUM(o.gross_amount) DESC LIMIT 3", M),
    "discounts_given": ("hard", ["status", "discount", "utc"], [
        "How many dollars of discount did we give on settled orders placed in {m_name}?",
        "Total discount, in dollars, on settled orders placed in {m_name}?"],
        "SELECT SUM(l.quantity * l.unit_price - l.line_amount) "
        f"FROM {LINES} WHERE o.status = 'settled' AND {IN_MONTH}", M[:5] + [None]),
    "never_bought": ("hard", ["status", "state"], [
        "How many customers in {s_name} have no settled order at all?",
        "Count the customers from {s_name} who have never had a settled order."],
        "SELECT COUNT(*) FROM customers c WHERE c.state = '{s}' AND NOT EXISTS (SELECT 1 FROM orders o "
        "WHERE o.customer_id = c.customer_id AND o.status = 'settled')", S),
    "buyers_of_product": ("hard", ["status", "codes"], [
        "How many different business customers have bought the {p}?",
        "Count the distinct customers of the business segment who bought the {p}."],
        f"SELECT COUNT(DISTINCT o.customer_id) FROM {LINES} JOIN customers c ON c.customer_id = o.customer_id "
        "WHERE o.status = 'settled' AND c.segment = 'business' AND p.product_name = '{p}'", P),

    # -------------------------------------- added after the pilot: longer chains, ratios, changes
    "net_share_channel": ("hard", ["status", "discount", "utc", "cents", "net", "refund_date", "codes"], [
        "What percentage of the net revenue of {m_name} came from orders placed {ch_name}? "
        "Answer from 0 to 100 with one decimal.",
        "Orders placed {ch_name}: their share of net revenue in {m_name}, as a percentage from 0 to 100 "
        "with one decimal?"],
        f"SELECT ROUND(100.0 * SUM(CASE WHEN o.channel = '{{ch}}' THEN {NET_ROW} ELSE 0 END) / "
        f"SUM({NET_ROW}), 1) FROM orders o {REFUNDED} WHERE o.status = 'settled' AND {IN_MONTH}", mix(M, CH)),
    "refunds_after_days": ("hard", ["utc"], [
        "How many refunds were issued more than {n} calendar days after the day the order was placed?",
        "Count the refunds that came later than {n} calendar days after the day of the order."],
        "SELECT COUNT(*) FROM refunds r JOIN orders o USING (order_id) "
        "WHERE DATEDIFF(r.refund_date, o.order_date) > {n}", [{"n": n} for n in (14, 7, 21, 10, 25, 18)]),
    "refunds_of_earlier_orders": ("hard", ["utc", "cents"], [
        "Of the money refunded in {m_name}, how many dollars were for orders placed in an earlier month?",
        "Refunds issued in {m_name} on orders placed before that month: how many dollars in total?"],
        "SELECT SUM(r.amount) FROM refunds r JOIN orders o USING (order_id) "
        "WHERE date_format(r.refund_date, 'yyyy-MM') = '{m}' AND date_format(o.order_date, 'yyyy-MM') < '{m}'",
        [M[0], M[2], M[3]]),
    "second_purchase": ("hard", ["status", "utc"], [
        "How many customers placed their second settled order in {m_name}?",
        "For how many customers does the second settled order of their life fall in {m_name}?"],
        "SELECT COUNT(*) FROM (SELECT o.order_date, ROW_NUMBER() OVER (PARTITION BY o.customer_id "
        "ORDER BY o.order_ts_utc) AS n FROM orders o WHERE o.status = 'settled') o "
        f"WHERE o.n = 2 AND {IN_MONTH}", M[1:5]),
    "category_growth": ("hard", ["status", "discount", "utc"], [
        "Which product category gained the most gross revenue from {m1} to {m2}, and how much? Return the "
        "category and the dollars gained.",
        "Compare gross revenue by category in {m1} and {m2}. Return the category with the largest increase "
        "and the increase in dollars."],
        f"SELECT p.category, SUM({SIGNED} * l.line_amount) FROM {LINES} WHERE o.status = 'settled' "
        f"AND {IN_BOTH} GROUP BY p.category ORDER BY SUM({SIGNED} * l.line_amount) DESC LIMIT 1", TWO_MONTHS),
    "state_change": ("hard", ["status", "discount", "utc", "state"], [
        "By what percentage did gross revenue from customers in {s_name} change from {m1} to {m2}? "
        "Give one decimal, with a minus sign for a fall.",
        "Gross revenue from {s_name} customers, {m2} compared with {m1}: the change in percent, with one "
        "decimal and a minus sign for a fall?"],
        f"SELECT ROUND(100.0 * SUM({SIGNED} * o.gross_amount) / SUM(CASE WHEN date_format(o.order_date, "
        f"'yyyy-MM') = '{{a}}' THEN o.gross_amount ELSE 0 END), 1) FROM {ORDERS} WHERE o.status = 'settled' "
        f"AND c.state = '{{s}}' AND {IN_BOTH}", mix(S, TWO_MONTHS) + mix(S, TWO_MONTHS[1:] + TWO_MONTHS[:1])),
    "business_retail_gap": ("hard", ["status", "discount", "utc", "cents", "net", "refund_date", "codes"], [
        "In {m_name}, how many dollars higher was the average net revenue per settled order of business "
        "customers than that of retail customers? Two decimals, with a minus sign if it was lower.",
        "Average net revenue per settled order in {m_name}, business customers minus retail customers, in "
        "dollars with two decimals?"],
        f"SELECT ROUND(AVG(CASE WHEN c.segment = 'business' THEN {NET_ROW} END) - AVG(CASE WHEN c.segment = "
        f"'retail' THEN {NET_ROW} END), 2) FROM {ORDERS} {REFUNDED} WHERE o.status = 'settled' AND {IN_MONTH}",
        M),
    "revenue_new_customers": ("hard", ["status", "discount", "utc", "cents", "net", "refund_date", "int_date"], [
        "How much net revenue in {m_name} came from customers who signed up in that same month, in dollars?",
        "Net revenue of {m_name} from customers whose sign-up was also in {m_name}, in dollars?"],
        f"SELECT {NET} FROM {ORDERS} {REFUNDED} WHERE o.status = 'settled' AND {IN_MONTH} "
        "AND date_format(c.signup_date, 'yyyy-MM') = '{m}'", M[1:5]),
    "best_day": ("hard", ["status", "discount", "utc", "cents", "net", "refund_date"], [
        "On which day of {m_name} was net revenue highest, and how much was it? Return the date and the "
        "dollars.",
        "Find the best day of {m_name} by net revenue. Return the date and the net revenue in dollars."],
        f"SELECT o.order_date, {NET} FROM orders o {REFUNDED} WHERE o.status = 'settled' AND {IN_MONTH} "
        f"GROUP BY o.order_date ORDER BY {NET} DESC LIMIT 1", M),
    "revenue_of_returning_buyers": ("hard", ["status", "discount", "utc", "cents", "net", "refund_date"], [
        "How much net revenue in {m2} came from customers who already had a settled order in {m1}, in dollars?",
        "Take the customers with a settled order in {m1}. How many dollars of net revenue did they bring in "
        "during {m2}?"],
        f"SELECT {NET} FROM orders o {REFUNDED} WHERE o.status = 'settled' AND date_format(o.order_date, "
        "'yyyy-MM') = '{b}' AND o.customer_id IN (SELECT o.customer_id FROM orders o WHERE "
        "o.status = 'settled' AND date_format(o.order_date, 'yyyy-MM') = '{a}')", TWO_MONTHS),
    "discount_rate_category": ("hard", ["status", "discount", "utc"], [
        "Settled orders of {m_name}, {c} products: what percentage of their value before discount did we give "
        "away as discount? Answer from 0 to 100 with one decimal.",
        "What was the total discount on {c} products as a percentage of their value before discount, on "
        "settled orders placed in {m_name}? Answer from 0 to 100 with one decimal."],
        "SELECT ROUND(100.0 * SUM(l.quantity * l.unit_price - l.line_amount) / SUM(l.quantity * l.unit_price), 1) "
        f"FROM {LINES} WHERE o.status = 'settled' AND p.category = '{{c}}' AND {IN_MONTH}", mix(C, M)),
    "orders_many_categories": ("hard", ["status", "utc"], [
        "How many settled orders placed in {m_name} contain products from at least {n} different categories?",
        "Count the settled orders of {m_name} whose products come from {n} or more categories."],
        f"SELECT COUNT(*) FROM (SELECT o.order_id FROM {LINES} WHERE o.status = 'settled' AND {IN_MONTH} "
        "GROUP BY o.order_id HAVING COUNT(DISTINCT p.category) >= {n}) t", mix(M[:5], [{"n": 3}, {"n": 2}])),
    "repeat_buyer_share": ("hard", ["status", "utc"], [
        "Of the customers with a settled order in {m_name}, what percentage had two or more settled orders in "
        "that month? Answer from 0 to 100 with one decimal.",
        "What percentage of the buyers of {m_name} bought at least twice in that month? Answer from 0 to 100 "
        "with one decimal."],
        "SELECT ROUND(100.0 * SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) / COUNT(*), 1) FROM (SELECT "
        f"o.customer_id, COUNT(*) AS n FROM orders o WHERE o.status = 'settled' AND {IN_MONTH} "
        "GROUP BY o.customer_id) t", M),
    "refunded_share_state": ("hard", ["status", "discount", "cents", "state"], [
        "What percentage of the gross revenue from customers in {s_name} did we give back in refunds? "
        "Answer from 0 to 100 with one decimal.",
        "Refunds as a percentage of gross revenue, for customers in {s_name}? Answer from 0 to 100 with one "
        "decimal."],
        f"SELECT ROUND(100.0 * SUM(COALESCE(r.amount, 0)) / SUM(o.gross_amount), 1) FROM {ORDERS} {REFUNDED} "
        "WHERE o.status = 'settled' AND c.state = '{s}'", S),
    "revenue_per_buyer": ("hard", ["status", "discount", "utc", "cents", "net", "refund_date", "codes"], [
        "What was the average net revenue per {sg} customer with a settled order in {m_name}, in dollars? Two "
        "decimals.",
        "Net revenue of {m_name} from {sg} customers, divided by the number of {sg} customers with a settled "
        "order in that month, in dollars with two decimals?"],
        f"SELECT ROUND(({NET}) / COUNT(DISTINCT o.customer_id), 2) FROM {ORDERS} {REFUNDED} "
        f"WHERE o.status = 'settled' AND c.segment = '{{sg}}' AND {IN_MONTH}",
        mix(M, [{"sg": "business"}, {"sg": "retail"}])),
    "units_per_order": ("hard", ["status", "utc", "codes"], [
        "How many units did a settled order placed {ch_name} in {m_name} contain on average? Two decimals.",
        "Average number of units per settled order, orders placed {ch_name} in {m_name}, with two decimals?"],
        f"SELECT ROUND(1.0 * SUM(l.quantity) / COUNT(DISTINCT o.order_id), 2) FROM {LINES} "
        f"WHERE o.status = 'settled' AND o.channel = '{{ch}}' AND {IN_MONTH}", mix(M, CH)),
    "value_not_settled": ("hard", ["status", "discount", "utc"], [
        "What is the total value, after discounts, of the orders placed in {m_name} that are {st_name}? In "
        "dollars.",
        "Orders placed in {m_name} that are {st_name}: what are they worth in total after discounts, in "
        "dollars?"],
        f"SELECT SUM(o.gross_amount) FROM orders o WHERE o.status = '{{st}}' AND {IN_MONTH}",
        mix(M[:5], [{"st": "on_hold"}, {"st": "cancelled"}, {"st": "payment_failed"}])),
    "bought_both": ("hard", ["status"], [
        "How many customers have bought both the {p} and the {p2}, in one order or in several?",
        "Count the customers who have bought the {p} and also the {p2}, together or at different times."],
        f"SELECT COUNT(*) FROM (SELECT o.customer_id FROM {LINES} WHERE o.status = 'settled' "
        "AND p.product_name IN ('{p}', '{p2}') GROUP BY o.customer_id "
        "HAVING COUNT(DISTINCT p.product_name) = 2) t",
        mix(P, [{"p2": x["p"]} for x in P[1:] + P[:1]])),

    # ------------------------------------------------------- the data cannot answer it
    "u_margin": ("unanswerable", [], [
        "What was our profit margin on {c} products in {m_name}, after the cost of the goods?",
        "How much profit did {c} products make in {m_name}, once we subtract what we paid suppliers?"],
        None, mix(C, M)),
    "u_age": ("unanswerable", [], [
        "What is the average age of our customers in {s_name}?",
        "How many customers in {s_name} are under 30 years old?"], None, S),
    "u_stock": ("unanswerable", [], [
        "How many units of the {p} are in stock right now?",
        "How many {p} do we have left in the warehouse?"], None, P),
    "u_delivery": ("unanswerable", [], [
        "How many days did delivery take on average for orders placed in {m_name}?",
        "What share of the orders placed in {m_name} was delivered late?"], None, M),
    "u_visits": ("unanswerable", [], [
        "What was the conversion rate of website visits into orders in {m_name}?",
        "How many people visited the website in {m_name}?"], None, M),
    "u_salesperson": ("unanswerable", [], [
        "Which employee took the most phone orders in {m_name}?",
        "Which member of staff handled the most store orders in {m_name}?"], None, M),
    "u_shipping": ("unanswerable", [], [
        "How much did we pay carriers to ship orders to {s_name}?",
        "What did shipping to {s_name} cost us in total?"], None, S),
    "u_campaign": ("unanswerable", [], [
        "How many orders came from the email campaign of {m_name}?",
        "What revenue did our {m_name} advertising campaign bring in?"], None, M),
}

# How exact a number must be. Money is exact to the cent; these answers are rounded by request.
DECIMALS = {t: 1 for t in ("refund_rate_channel", "cancelled_share", "net_share_channel", "state_change",
                           "discount_rate_category", "repeat_buyer_share", "refunded_share_state")}
ORDERED = {"top_cities_with_revenue"}

# One third of the templates of each difficulty, drawn at random. The first 18 were drawn before the
# pilot; four of them have been replaced since, in the same place
# (HYPOTHESIS.md of Chapter 6 says why). ADDED came after the pilot:
# all 18 were written first, then `random.Random(ADDED_SEED).sample(ADDED, 6)` chose the `dev` ones.
DEV = {"low_reviews", "orders_by_customer", "customers_with_tickets",
       "orders_with_status", "status_in_state", "signups_between", "orders_on_day", "refunds_issued_in_month",
       "net_revenue_month", "revenue_channel_month", "top_product_with_units", "customers_over_amount",
       "signups_with_orders", "top_cities_with_revenue", "discounts_given",
       "u_margin", "u_delivery", "u_shipping"}
ADDED = ["net_share_channel", "refunds_after_days", "refunds_of_earlier_orders", "second_purchase",
         "category_growth", "state_change", "business_retail_gap", "revenue_new_customers", "best_day",
         "revenue_of_returning_buyers", "discount_rate_category", "orders_many_categories", "repeat_buyer_share",
         "refunded_share_state", "revenue_per_buyer", "units_per_order", "value_not_settled", "bought_both"]
ADDED_SEED = 8
DEV |= set(random.Random(ADDED_SEED).sample(ADDED, 6))


def split_of_templates():
    """{template: "dev" or "heldout"}. The draw was made once and is written down in DEV."""
    return {t: "dev" if t in DEV else "heldout" for t in TEMPLATES}


def usable(rows):
    """The questions without the weak ones."""
    weak = set(json.loads((pathlib.Path(__file__).parent / "weak.json").read_text(encoding="utf-8")))
    return [r for r in rows if r["question_id"] not in weak]


def _readable(params):
    """Add the words a question uses: {m} is 2026-03 in SQL and {m_name} is March 2026."""
    names = {"m": MONTHS, "s": STATES, "d": DAYS, "ch": WORDS, "pm": WORDS, "st": WORDS, "rs": WORDS}
    return {**params, **{f"{k}_name": names[k][v] for k, v in params.items() if k in names}}


def build_bank():
    """Every question as a flat row. Same code, same bank."""
    split, rows = split_of_templates(), []
    for template, (difficulty, traps, wordings, sql, params) in TEMPLATES.items():
        for i, p in enumerate(params):
            if p is None:
                continue
            values = _readable(p)
            rows.append({"question_id": f"{template}-{i + 1}", "template_id": template,
                         "split": split[template], "difficulty": difficulty, "traps": ",".join(traps),
                         "question": wordings[i % len(wordings)].format(**values),
                         "truth_sql": sql.format(**values) if sql else None,
                         "decimals": DECIMALS.get(template, 2), "is_ordered": template in ORDERED})
    return rows


def pick(rows, n, seed=PICK_SEED):
    """`n` questions spread evenly over the templates: one each, then a second each, and so on."""
    rng, by_template = random.Random(seed), {}
    for row in rows:
        by_template.setdefault(row["template_id"], []).append(row)
    order = rng.sample(sorted(by_template), k=len(by_template))
    rounds = [by_template[t][i] for i in range(max(map(len, by_template.values())))
              for t in order if i < len(by_template[t])]
    return rounds[:n]
