"""The question bank: text-to-SQL questions with an answer that SQL can compute.

A template is one kind of question. It has several wordings and several sets of parameters, and
one truth query over the clean tables in the schema `shop`. The model never sees that schema.

- The truth is computed when an experiment starts, never stored here.
- `traps` names the facts a reader of the raw tables must know. No trap means the column names
  are enough.
- The split is by template: a template is either in `dev` or in `heldout`, never in both. Look at
  `dev` as often as you like. Run `heldout` once, at the end.
"""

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
        "2026-05-09": "9 May 2026", "2026-05-23": "23 May 2026", "2026-06-13": "13 June 2026"}
SPLIT_SEED = 7
DEV_SHARE = 1 / 3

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

# id: (difficulty, traps, wordings, truth SQL, parameters)
TEMPLATES = {
    # ---------------------------------------------------- the column names are enough
    "customers_in_state": ("easy", [], [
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
    "customers_with_tickets": ("easy", [], [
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
    "status_in_state": ("medium", ["status"], [
        "How many orders from customers in {s_name} are {st_name}?",
        "Customers in {s_name}: how many of their orders are {st_name}?"],
        f"SELECT COUNT(*) FROM {ORDERS} WHERE c.state = '{{s}}' AND o.status = '{{st}}'",
        mix(S, [{"st": "cancelled"}, {"st": "on_hold"}, {"st": "settled"}])),
    "orders_by_channel": ("medium", ["codes"], [
        "How many orders were placed {ch_name}, whatever their status?",
        "Count the orders customers placed {ch_name}, in any status."],
        "SELECT COUNT(*) FROM orders WHERE channel = '{ch}'", CH),
    "payment_method_in_state": ("medium", ["codes"], [
        "How many orders from {s_name} customers used {pm_name} as the payment method, in any status?",
        "Count the orders, whatever their status, paid by {pm_name} from customers in {s_name}."],
        f"SELECT COUNT(*) FROM {ORDERS} WHERE c.state = '{{s}}' AND o.payment_method = '{{pm}}'",
        mix(S, [{"pm": p} for p in ("gift_card", "bank_transfer", "paypal", "credit_card")])),
    "business_customers": ("medium", ["codes"], [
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
        "SELECT COUNT(*) FROM orders WHERE order_date = '{d}'", [{"d": d} for d in DAYS]),
    "refunds_issued_in_month": ("medium", ["utc"], [
        "How many refunds were issued in {m_name}?", "Count the refunds we issued during {m_name}."],
        "SELECT COUNT(*) FROM refunds WHERE date_format(refund_date, 'yyyy-MM') = '{m}'", M[:5]),
    "units_of_product": ("medium", ["status"], [
        "How many units of the {p} have we sold?", "Total units sold of the {p}?"],
        f"SELECT SUM(l.quantity) FROM {LINES} WHERE o.status = 'settled' AND p.product_name = '{{p}}'", P),
    "refund_total": ("medium", ["cents"], [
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
        f"SELECT {NET} FROM orders o {REFUNDED} WHERE o.status = 'settled' AND {IN_MONTH}", M),
    "revenue_channel_month": ("hard", ["status", "discount", "utc", "cents", "net", "refund_date", "codes"], [
        "How much revenue came from orders placed {ch_name} in {m_name}, in dollars?",
        "Revenue in {m_name} from orders placed {ch_name}, in dollars?"],
        f"SELECT {NET} FROM orders o {REFUNDED} WHERE o.status = 'settled' AND o.channel = '{{ch}}' "
        f"AND {IN_MONTH}", mix(M, CH)),
    "revenue_state": ("hard", ["status", "discount", "cents", "net"], [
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
    "top_product_units": ("hard", ["status", "utc"], [
        "Which product sold the most units in {m_name}? Give the product name.",
        "Name the best-selling product, by units, in {m_name}."],
        f"SELECT p.product_name FROM {LINES} WHERE o.status = 'settled' AND {IN_MONTH} "
        "GROUP BY p.product_name ORDER BY SUM(l.quantity) DESC LIMIT 1", M[:3] + M[4:]),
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
    "top_customer": ("hard", ["status", "discount", "cents", "net"], [
        "Which customer in {s_name} has brought in the most revenue? Give the customer id.",
        "Give the id of the customer from {s_name} with the highest total revenue."],
        f"SELECT customer_id FROM {ORDERS} {REFUNDED} WHERE o.status = 'settled' AND c.state = '{{s}}' "
        f"GROUP BY customer_id ORDER BY {NET} DESC LIMIT 1", S),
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
    "signups_who_bought": ("hard", ["status", "int_date"], [
        "Of the customers who signed up in {m_name}, how many have at least one settled order?",
        "How many customers who signed up in {m_name} have gone on to buy, with a settled order?"],
        "SELECT COUNT(DISTINCT c.customer_id) FROM customers c JOIN orders o USING (customer_id) "
        "WHERE o.status = 'settled' AND date_format(c.signup_date, 'yyyy-MM') = '{m}'", M[1:]),
    "gross_by_channel": ("hard", ["status", "discount", "utc", "codes"], [
        "Gross revenue in {m_name} by sales channel, in dollars: one row per channel, with the channel "
        "and the amount.",
        "Split the gross revenue of {m_name} by channel. Return the channel and the dollars."],
        f"SELECT o.channel, SUM(o.gross_amount) FROM orders o WHERE o.status = 'settled' AND {IN_MONTH} "
        "GROUP BY o.channel", M),
    "top_three_cities": ("hard", ["status", "discount", "utc"], [
        "What are the top three customer cities by gross revenue in {m_name}? Return the city names only, "
        "best first.",
        "Name the three cities whose customers brought the highest gross revenue in {m_name}, highest "
        "first, names only."],
        f"SELECT c.city FROM {ORDERS} WHERE o.status = 'settled' AND {IN_MONTH} "
        "GROUP BY c.city ORDER BY SUM(o.gross_amount) DESC LIMIT 3", M),
    "discounts_given": ("hard", ["status", "discount", "utc"], [
        "How many dollars of discount did we give on settled orders placed in {m_name}?",
        "Total discount, in dollars, on settled orders placed in {m_name}?"],
        "SELECT SUM(l.quantity * l.unit_price - l.line_amount) "
        f"FROM {LINES} WHERE o.status = 'settled' AND {IN_MONTH}", M),
    "never_bought": ("hard", ["status"], [
        "How many customers in {s_name} have no settled order at all?",
        "Count the customers from {s_name} who have never had a settled order."],
        "SELECT COUNT(*) FROM customers c WHERE c.state = '{s}' AND NOT EXISTS (SELECT 1 FROM orders o "
        "WHERE o.customer_id = c.customer_id AND o.status = 'settled')", S),
    "buyers_of_product": ("hard", ["status", "codes"], [
        "How many different business customers have bought the {p}?",
        "Count the distinct customers of the business segment who bought the {p}."],
        f"SELECT COUNT(DISTINCT o.customer_id) FROM {LINES} JOIN customers c ON c.customer_id = o.customer_id "
        "WHERE o.status = 'settled' AND c.segment = 'business' AND p.product_name = '{p}'", P),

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
DECIMALS = {"refund_rate_channel": 1, "cancelled_share": 1}
ORDERED = {"top_three_cities"}


def split_of_templates():
    """{template: "dev" or "heldout"}. One third of each difficulty goes to dev."""
    rng, split = random.Random(SPLIT_SEED), {}
    for difficulty in ("easy", "medium", "hard", "unanswerable"):
        names = [t for t, spec in TEMPLATES.items() if spec[0] == difficulty]
        dev = set(rng.sample(names, k=round(len(names) * DEV_SHARE)))
        split.update({t: "dev" if t in dev else "heldout" for t in names})
    return split


def _readable(params):
    """Add the words a question uses: {m} is 2026-03 in SQL and {m_name} is March 2026."""
    names = {"m": MONTHS, "s": STATES, "d": DAYS, "ch": WORDS, "pm": WORDS, "st": WORDS, "rs": WORDS}
    return {**params, **{f"{k}_name": names[k][v] for k, v in params.items() if k in names}}


def build_bank():
    """Every question as a flat row. Same code, same bank."""
    split, rows = split_of_templates(), []
    for template, (difficulty, traps, wordings, sql, params) in TEMPLATES.items():
        for i, p in enumerate(params):
            values = _readable(p)
            rows.append({"question_id": f"{template}-{i + 1}", "template_id": template,
                         "split": split[template], "difficulty": difficulty, "traps": ",".join(traps),
                         "question": wordings[i % len(wordings)].format(**values),
                         "truth_sql": sql.format(**values) if sql else None,
                         "decimals": DECIMALS.get(template, 2), "is_ordered": template in ORDERED})
    return rows


def pick(rows, n, seed=SPLIT_SEED):
    """`n` questions spread evenly over the templates: one each, then a second each, and so on."""
    rng, by_template = random.Random(seed), {}
    for row in rows:
        by_template.setdefault(row["template_id"], []).append(row)
    order = rng.sample(sorted(by_template), k=len(by_template))
    rounds = [by_template[t][i] for i in range(max(map(len, by_template.values())))
              for t in order if i < len(by_template[t])]
    return rounds[:n]
