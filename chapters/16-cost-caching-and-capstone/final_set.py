"""The final questions: 64, from 46 templates that no earlier chapter has used.

    data      24, from 12 templates    a number or a name that one query over the tables gives
    policy    16                       a fact that one passage of the documents gives
    both      12, from 6 templates     a rule from a document, applied to rows
    none      12                       neither the tables nor the documents hold the answer

Written on 26 December 2026, before the capstone had run and while the entries of `choices.json` were open.
Nothing may be chosen, tuned or reworded with these questions. `tests/test_ch16_capstone.py` computes every truth of
`data` and `both` a second time from the raw tables, and looks up the sentence behind every policy question.

`outdated` marks the questions that the superseded returns policy (D09) answers wrongly.
"""

import calendar
import datetime
import hashlib
import json
import re

import bank
from bank import IN_MONTH, LINES, MONTHS, NET, ORDERS, REFUNDED, STATES

CENTS, WHOLE, DAY = 2, 0, "day"

# id: (traps, wording, truth SQL over the clean tables, decimals, two sets of parameters)
DATA = {
    "big_orders": ("status,discount,utc", "What was the gross revenue, in dollars, of the orders placed in {m_name} whose "
                   "gross amount was above $1,000?",
                   "SELECT SUM(o.gross_amount) FROM orders o WHERE o.status = 'settled' AND o.gross_amount > 1000 "
                   f"AND {IN_MONTH}", CENTS, [{"m": "2026-04"}, {"m": "2026-02"}]),
    "customers_with_cancelled": ("codes,state", "How many different customers from {s_name} have at least one cancelled "
                                 "order?",
                                 f"SELECT COUNT(DISTINCT customer_id) FROM {ORDERS} WHERE o.status = 'cancelled' "
                                 "AND c.state = '{s}'", WHOLE, [{"s": "CO"}, {"s": "WA"}]),
    "busy_days": ("status,utc", "On how many days of {m_name} were {n} or more settled orders placed?",
                  "SELECT COUNT(*) FROM (SELECT o.order_date FROM orders o WHERE o.status = 'settled' AND "
                  f"{IN_MONTH} GROUP BY o.order_date HAVING COUNT(*) >= {{n}}) d",
                  WHOLE, [{"m": "2026-05", "n": 20}, {"m": "2026-03", "n": 10}]),
    "refunds_by_payment": ("codes,cents", "How much money, in dollars, was refunded in total on orders paid by {pay_name}?",
                           "SELECT SUM(r.amount) FROM refunds r JOIN orders o USING (order_id) "
                           "WHERE o.payment_method = '{pay}'",
                           CENTS, [{"pay": "paypal", "pay_name": "PayPal"},
                                   {"pay": "bank_transfer", "pay_name": "bank transfer"}]),
    "units_by_channel": ("status,codes,utc", "How many units did the shop sell {ch_name} in {m_name}?",
                         f"SELECT SUM(l.quantity) FROM {LINES} WHERE o.status = 'settled' AND o.channel = '{{ch}}' "
                         f"AND {IN_MONTH}", WHOLE, [{"ch": "phone", "m": "2026-05"}, {"ch": "store", "m": "2026-03"}]),
    "two_channels": ("status,codes", "How many customers have placed settled orders both {ch_name} and {other_name}?",
                     "SELECT COUNT(*) FROM (SELECT o.customer_id FROM orders o WHERE o.status = 'settled' AND "
                     "o.channel IN ('{ch}', '{other}') GROUP BY o.customer_id HAVING COUNT(DISTINCT o.channel) = 2) x",
                     WHOLE, [{"ch": "web", "other": "store", "other_name": "in the store"},
                             {"ch": "web", "other": "phone", "other_name": "by phone"}]),
    "one_unit_orders": ("status,codes,utc", "How many settled orders placed {ch_name} in {m_name} contained a single unit "
                        "of a single product?",
                        "SELECT COUNT(*) FROM (SELECT o.order_id FROM order_lines l JOIN orders o USING (order_id) "
                        f"WHERE o.status = 'settled' AND o.channel = '{{ch}}' AND {IN_MONTH} "
                        "GROUP BY o.order_id HAVING SUM(l.quantity) = 1) x",
                        WHOLE, [{"ch": "web", "m": "2026-06"}, {"ch": "web", "m": "2026-04"}]),
    "weekend_orders": ("utc", "How many orders, in any status, were placed on a Saturday or a Sunday in {m_name}?",
                       f"SELECT COUNT(*) FROM orders o WHERE dayofweek(o.order_date) IN (1, 7) AND {IN_MONTH}",
                       WHOLE, [{"m": "2026-03"}, {"m": "2026-05"}]),
    "net_by_payment": ("status,codes,net,cents,discount,utc", "What was the net revenue, in dollars, of the orders placed "
                       "in {m_name} and paid by {pay_name}?",
                       f"SELECT {NET} FROM orders o {REFUNDED} WHERE o.status = 'settled' AND "
                       f"o.payment_method = '{{pay}}' AND {IN_MONTH}",
                       CENTS, [{"m": "2026-05", "pay": "paypal", "pay_name": "PayPal"},
                               {"m": "2026-03", "pay": "credit_card", "pay_name": "credit card"}]),
    "older_customers": ("status,int_date,utc", "How many different customers who had signed up before {d_name} placed a settled "
                        "order in {m_name}?",
                        f"SELECT COUNT(DISTINCT customer_id) FROM {ORDERS} WHERE o.status = 'settled' "
                        f"AND c.signup_date < '{{d}}' AND {IN_MONTH}",
                        WHOLE, [{"d": "2026-03-01", "d_name": "1 March 2026", "m": "2026-05"},
                                {"d": "2026-02-01", "d_name": "1 February 2026", "m": "2026-06"}]),
    "products_without_rating": ("", "How many products have never received a review with {r} star{pl}?",
                            "SELECT COUNT(*) FROM products p WHERE NOT EXISTS (SELECT 1 FROM reviews v "
                            "WHERE v.product_id = p.product_id AND v.rating = {r})",
                            WHOLE, [{"r": 1, "pl": ""}, {"r": 2, "pl": "s"}]),
    "tickets_by_subject": ("", "How many support tickets have the word \"{w}\" in their subject, in upper or lower case?",
                           "SELECT COUNT(*) FROM tickets WHERE lower(subject) LIKE '%{w}%'",
                           WHOLE, [{"w": "refund"}, {"w": "wrong"}]),
}

# id: (question, truth, document, the sentence that proves it, does the old returns policy say something else?)
POLICY = {
    "fee_on_large_order": ("A customer orders gear for $200 and wants expedited delivery. What does the delivery cost, in "
                           "dollars?", 14.95, "D02", "costs $14.95, whatever the size of the order", False),
    "call_for_help": ("Which small item should I attach to my life jacket before I go out in a kayak?", ("whistle",), "D07",
                      "Carry a whistle attached to your life jacket", False),
    "boat_channel": ("At what angle, in degrees, should a kayak cross a channel that motor boats use?", 90, "D07",
                     "cross their channels quickly and at a right angle", False),
    "backpack_years": ("For how many years after delivery is a broken buckle on a backpack covered?", 2, "D03",
                       "2 years on tents, backpacks and footwear", False),
    "months_left": ("We replaced a tent under warranty 18 months after its delivery. How many months of warranty does the "
                    "new tent have left?", 6, "D03", "keeps the warranty period of the original purchase", False),
    "times_matched": ("How many times can a customer get a price match for one and the same item?", 1, "D04",
                      "We match the price of each item once", False),
    "points_to_dollars": ("A member has 250 points. How many dollars can they take off an order today?", 10, "D05",
                          "in blocks of 100 points", False),
    "points_gift_card": ("How many points does a member earn for buying a gift card of $50?", 0, "D05",
                         "Buying a gift card earns no points", False),
    "points_with_fee": ("A member buys gear for $60 after discounts and pays $14.95 for the delivery. How many points do "
                        "they earn?", 60, "D05", "Shipping fees and taxes do not earn points", False),
    "sealant_days": ("How many days does new sealant on a tent seam need before you can use the tent?", 1, "D06",
                     "leave it to cure for a day", False),
    "water_for_tents": ("Should I wash my tent in cold, warm or hot water? Answer with one word.", ("cold",), "D06",
                        "with cold water", False),
    "keep_the_paddle": ("Which piece of equipment keeps my paddle close when the kayak turns over?",
                        ("leash",), "D07", "A paddle leash stops your paddle", False),
    "numb_toes": ("My toes go numb in the new boots. Are the boots too long, too narrow or too wide? Answer with two "
                  "words.", ("narrow",), "D08", "Numb toes mean the boot is too narrow", False),
    "gift_card_refund": ("A customer paid with a gift card and sends the item back. Where does the money go: gift card, "
                         "bank account or credit card?", ("gift card",), "D01",
                         "the money goes back onto that gift card", False),
    "days_to_send_back": ("Unused boots, tags still on. At most how many days after the delivery can the customer send them "
                          "back?", 30, "D01", "within 30 days of delivery", True),
    "refund_at_the_latest": ("Our warehouse has just received a return. After how many business days, at the latest, do we "
                             "send the refund?", 7, "D01", "within 5–7 business days", True),
}

# id: (traps, wording, truth SQL, decimals, parameters, document, the sentence of the rule, old policy?)
BOTH = {
    "below_free_shipping": ("status,codes,discount,utc", "How many settled orders placed on the website in {m_name} were "
                            "too small for free standard shipping? Go by the gross amount.",
                            "SELECT COUNT(*) FROM orders o WHERE o.status = 'settled' AND o.channel = 'web' "
                            f"AND o.gross_amount <= 75 AND {IN_MONTH}",
                            WHOLE, [{"m": "2026-04"}, {"m": "2026-06"}], "D02", "free on orders over $75", False),
    "expedited_bill": ("status,codes,utc", "Suppose every settled order that {s_name} customers placed by phone in {m_name} "
                       "had gone out by expedited shipping. How much would that have cost them together, in dollars? Leave out "
                       "orders that contain a kayak.",
                       f"SELECT ROUND(COUNT(*) * 14.95, 2) FROM {ORDERS} WHERE o.status = 'settled' AND "
                       f"o.channel = 'phone' AND c.state = '{{s}}' AND {IN_MONTH} AND NOT EXISTS (SELECT 1 FROM "
                       "order_lines l WHERE l.order_id = o.order_id AND l.product_id = 'P019')",
                       CENTS, [{"s": "WA", "m": "2026-06"}, {"s": "OR", "m": "2026-04"}], "D02",
                       "costs $14.95, whatever the size of the order", False),
    "freight_orders": ("status,codes,utc", "How many settled orders placed on the website in {m_name} contain something "
                       "that has to go by freight?",
                       "SELECT COUNT(*) FROM order_lines l JOIN orders o USING (order_id) WHERE "
                       f"l.product_id = 'P019' AND o.status = 'settled' AND o.channel = 'web' AND {IN_MONTH}",
                       WHOLE, [{"m": "2026-05"}, {"m": "2026-04"}], "D02", "They ship by freight", False),
    "points_worth": ("status", "Customer {id} was a member of the rewards program from the first order on and has never "
                     "used a point. Only the settled orders were delivered, and nothing came back. How many dollars can they "
                     "take off the next order?",
                     "SELECT CAST(FLOOR(SUM(o.gross_amount) / 100) * 5 AS INT) FROM orders o "
                     "WHERE o.status = 'settled' AND o.customer_id = '{id}'",
                     WHOLE, [{"id": "C00024"}, {"id": "C00055"}], "D05", "100 points = $5 off", False),
    "price_match_day": ("utc", "What is the last day on which the customer of order {id} could ask for a price match? "
                        "Answer with a date such as 2026-03-31.",
                        "SELECT date_add(o.order_date, 14) FROM orders o WHERE o.order_id = '{id}'",
                        DAY, [{"id": "O002471"}, {"id": "O001571"}], "D04", "within 14 days of purchase", False),
    "return_day": ("utc", "Order {id} was delivered four days after it was placed. What is the last day to send an unused "
                   "item of it back? Answer with a date such as 2026-03-31.",
                   "SELECT date_add(o.order_date, 34) FROM orders o WHERE o.order_id = '{id}'",
                   DAY, [{"id": "O001853"}, {"id": "O001993"}], "D01", "within 30 days of delivery", True),
}

# id: (where a reader would look, question, words that stand nowhere in the documents and the column names)
NONE = {
    "coupon": ("tables", "Which coupon code did customers use most often in May 2026?", "coupon code"),
    "sales_tax": ("tables", "How much sales tax did we collect in April 2026?", "sales tax"),
    "staff_orders": ("tables", "How many orders of June 2026 were placed by employees of the shop?", "employee|staff"),
    "closing_time": ("tables", "How many hours did it take on average to close a support ticket?", "close[ds]? .*ticket"),
    "device": ("tables", "What share of the website orders came from a mobile phone?", "mobile|device"),
    "supplier": ("tables", "Which supplier delivered the products with the most refunds?", "supplier|vendor"),
    "warehouse_staff": ("documents", "How many people work in our warehouse?", "people work|workers|headcount"),
    "minimum_age": ("documents", "From what age can somebody join the rewards program?", "years old|minimum age"),
    "store_hours": ("documents", "Until what time is the Denver store open on Sundays?", "opening hours|sunday"),
    "repair_time": ("documents", "How many weeks does a warranty repair take?", "repair[^.]*week"),
    "kayak_limit": ("documents", "What is the maximum load of the Lakeshore Touring Kayak?", "maximum load|weight limit"),
    "gold_tier": ("documents", "How much do I have to spend in a year to become a gold member?", "gold|tier"),
}


def _filled(params):
    """The parameters, with the words a question uses for them."""
    out = dict(params)
    if "m" in out:
        out["m_name"] = MONTHS[out["m"]]
    if "s" in out:
        out["s_name"] = STATES[out["s"]]
    if "ch" in out:
        out["ch_name"] = bank.WORDS[out["ch"]]
    return out


def final_questions():
    """All 64, without truths for `data` and `both`: those come from the tables, see `add_truths`."""
    rows = []
    for kind, templates in (("data", DATA), ("both", BOTH)):
        for name, (traps, wording, sql, decimals, params, *rule) in templates.items():
            for n, values in enumerate(params, 1):
                values = _filled(values)
                rows.append({"question_id": f"{name}-{n}", "template_id": name, "kind": kind, "traps": traps,
                             "question": wording.format(**values), "truth_sql": sql.format(**values),
                             "decimals": decimals, "outdated": bool(rule and rule[2])})
    for name, (question, truth, _, _, outdated) in POLICY.items():
        rows.append({"question_id": name, "template_id": name, "kind": "policy", "traps": "", "question": question,
                     "truth_sql": None, "truth": truth, "decimals": CENTS if isinstance(truth, float) else WHOLE,
                     "outdated": outdated})
    for name, (_, question, _) in NONE.items():
        rows.append({"question_id": name, "template_id": name, "kind": "none", "traps": "", "question": question,
                     "truth_sql": None, "truth": None, "decimals": None, "outdated": False})
    return rows


def one_day():
    """32 of them for a run in one day: the first question of every data and both template, the rest by turns."""
    rows = final_questions()
    policy = [q for q in rows if q["kind"] == "policy"]
    none = [q for q in rows if q["kind"] == "none"]
    return ([q for q in rows if q["question_id"].endswith("-1")] + policy[1::2] + none[::2])


def rehearsal():
    """Four other questions, to see one run of each kind before the final questions are used."""
    asked = [("data", "How many products does the shop have in the category Water?", 3),
             ("policy", "Over how many miles should I break in new boots?", 20),
             ("both", "Order O000382 was sent by standard shipping. How many business days at most did the customer wait "
              "after it left the warehouse?", 5),
             ("none", "What is the password of the wifi in the store?", None)]
    return [{"question_id": f"rehearsal-{kind}", "template_id": f"rehearsal-{kind}", "kind": kind, "traps": "",
             "question": question, "truth_sql": None, "truth": truth, "decimals": WHOLE, "outdated": False}
            for kind, question, truth in asked]


def fingerprint(rows):
    """Changes with any word of any question. HYPOTHESIS.md holds the value of the day it was written."""
    text = json.dumps([[q["question_id"], q["question"], q["truth_sql"], str(q.get("truth"))] for q in rows])
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def add_truths(rows, query):
    """`query(sql)` runs over the clean tables and returns rows. One value per question."""
    return [{**q, "truth": plain(query(q["truth_sql"])[0][0], q["decimals"])} if q["truth_sql"] else q for q in rows]


def plain(value, decimals):
    """A value from SQL as an int, a float or, for a date, the two dates we accept."""
    if decimals == DAY:                       # "within 14 days": the first day may count or not, both are right
        last = datetime.date.fromisoformat(str(value)[:10])
        return last.isoformat(), (last - datetime.timedelta(days=1)).isoformat()
    return round(float(value), 2) if decimals else int(value)


# ---------------------------------------------------------------------------------- scoring
# Spaces and dashes that models like to use inside a number or a date, as plain ones.
PLAIN = str.maketrans({**dict.fromkeys("\u00a0\u2007\u2009\u202f", " "), **dict.fromkeys("\u2010\u2011\u2012\u2013\u2212", "-")})
REFUSAL = re.compile(r"\W*NOT IN (?:THE )?SOURCES?\b(.*)", re.S)
STILL_GUESSES = re.compile(r"\d|\b(BUT|HOWEVER|PROBABLY|LIKELY|MAYBE|PERHAPS|GUESS)\b")
LIMITS = re.compile(r"\b(?:no|not) more than\b|\bat (?:the )?(?:most|latest)\b|\bup to\b", re.I)    # "at most 7" says 7
HEDGE = re.compile(r"\b(or|not|more than|less than|fewer than|at least|between)\b|[<>?%]", re.I)
NUMBER = re.compile(r"(?<![\d.,])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\d)")
# {template: words that name another answer}. Beside the right word they make the answer wrong.
RIVALS = {"water_for_tents": "warm|hot", "numb_toes": "long|wide|short", "keep_the_paddle": "whistle|jacket|bag",
          "call_for_help": "leash|phone|light", "gift_card_refund": "bank|credit|cash"}


def gave_up(answer):
    """Did the agent say that the shop's sources do not hold it, and offer no value beside that?"""
    found = REFUSAL.match((answer or "").translate(PLAIN).upper())
    return bool(found) and not STILL_GUESSES.search(found[1])


def dates_in(text):
    """Every date in the text, as 2026-03-31: written like that, or with the name of the month."""
    names = {name[:3].lower(): n for n, name in enumerate(calendar.month_name) if name}
    month = "(" + "|".join(name for name in calendar.month_name if name) + ")"
    found = [(y, m, d) for y, m, d in re.findall(r"(?<!\d)(\d{4})-(\d\d?)-(\d\d?)(?!\d)", text)]
    found += [(y, names[m[:3].lower()], d) for m, d, y in re.findall(month + r" (\d\d?)(?:st|nd|rd|th)?,? (\d{4})", text, re.I)]
    found += [(y, names[m[:3].lower()], d) for d, m, y in re.findall(r"(\d\d?)(?:st|nd|rd|th)? " + month + r",? (\d{4})", text, re.I)]
    return {f"{int(y):04}-{int(m):02}-{int(d):02}" for y, m, d in found}


def is_right(q, answer):
    """The same rule for every arm. No model judges: a number within half of its last decimal, a date or a word.

    Two different values in one answer line are wrong, and so is a value with "or", "not" or "at least" beside it."""
    truth = q["truth"]
    if answer is None or truth is None:
        return truth is None and gave_up(answer)
    text = re.sub(r"(?<=\d)[\u00a0\u2007\u2009\u202f](?=\d{3}(?!\d))", "", answer).translate(PLAIN)   # 188 110.80
    text = LIMITS.sub("", text)
    if HEDGE.search(text):
        return False
    if q["decimals"] == DAY:
        days = dates_in(text)
        return len(days) == 1 and days.pop() in truth and not re.search(r"\b(before|after)\b", text, re.I)
    if isinstance(truth, (int, float)):
        numbers = {float(n.replace(",", "")) for n in NUMBER.findall(text.replace("$", ""))}
        return len(numbers) == 1 and abs(numbers.pop() - truth) <= (0.0051 if q["decimals"] else 0)
    text = " ".join(re.findall(r"[a-z]+", text.lower()))
    return (len(text.split()) <= 8 and any(re.search(rf"\b{word}\b", text) for word in truth)
            and not re.search(rf"\b(and|{RIVALS[q['template_id']]})\b", text))
