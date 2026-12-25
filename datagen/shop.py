"""Lakeshore Outfitters: the numbers.

    customers ──< orders ──< order_lines >── products
                    ├──< refunds              (some settled orders, at most one each)
                    ├──< tickets              (support messages about real orders)
                    └──< reviews              (by customers who bought the product)

- Python standard library only.
- Deterministic: the same seed gives the same data, on every machine.
- Every key points at a row that exists.
- Money is computed in whole cents, so sums are exact.

These are the clean tables. `raw_tables.py` turns them into what the model sees.
"""

import random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import texts

SEED = 2026
SHOP_ZONE = ZoneInfo("America/Denver")        # the shop's business day
FIRST_DAY = datetime(2026, 1, 1)              # sales run from here ...
LAST_DAY = datetime(2026, 6, 30)              # ... to the end of this day

FIRST_NAMES = ["Ava", "Ben", "Carla", "Diego", "Elena", "Felix", "Grace", "Hugo", "Iris", "Jonas",
               "Karim", "Lena", "Marco", "Nadia", "Oscar", "Paula", "Quinn", "Rosa", "Sam", "Tara"]
LAST_NAMES = ["Alvarez", "Baker", "Costa", "Dietrich", "Evans", "Fischer", "Gomez", "Hansen", "Ito",
              "Jensen", "Keller", "Lindberg", "Moretti", "Novak", "Olsen", "Petrov", "Quintana",
              "Rossi", "Silva", "Tanaka"]
CITIES = [("Denver", "CO"), ("Boulder", "CO"), ("Seattle", "WA"), ("Spokane", "WA"), ("Portland", "OR"),
          ("Bend", "OR"), ("Salt Lake City", "UT"), ("Bozeman", "MT"), ("Missoula", "MT"),
          ("Boise", "ID")]

# (product_id, name, category, list price in dollars, discontinued)
PRODUCTS = [
    ("P001", "Ridgeline 2P Tent", "Camping", 249, False),
    ("P002", "Ridgeline 4P Tent", "Camping", 399, False),
    ("P003", "Ember Down Sleeping Bag", "Camping", 179, False),
    ("P004", "Basecamp Camping Stove", "Camping", 89, True),
    ("P005", "Torrent 40L Backpack", "Hiking", 139, False),
    ("P006", "Torrent 65L Backpack", "Hiking", 189, False),
    ("P007", "Switchback Trekking Poles", "Hiking", 69, True),
    ("P008", "Cascade Hiking Boots", "Footwear", 159, False),
    ("P009", "Riverbed Trail Runners", "Footwear", 129, False),
    ("P010", "Summit Insulated Jacket", "Apparel", 199, False),
    ("P011", "Drizzle Rain Shell", "Apparel", 119, False),
    ("P012", "Alpenglow Fleece", "Apparel", 79, True),
    ("P013", "Merino Base Layer", "Apparel", 59, False),
    ("P014", "Glacier Sunglasses", "Gear", 89, True),
    ("P015", "Lumen 400 Headlamp", "Gear", 45, False),
    ("P016", "Hydra 2L Water Bladder", "Gear", 35, False),
    ("P017", "Trailside First Aid Kit", "Gear", 29, False),
    ("P018", "Otter Dry Bag 20L", "Water", 39, False),
    ("P019", "Lakeshore Touring Kayak", "Water", 899, False),
    ("P020", "Driftline Paddle", "Water", 129, True),
]
CATEGORY = {pid: category for pid, _, category, _, _ in PRODUCTS}
NAME = {pid: name for pid, name, _, _, _ in PRODUCTS}

# Column types of the clean tables, in the order of the rows below.
SCHEMAS = {
    "customers": "customer_id STRING, first_name STRING, last_name STRING, email STRING, "
                 "signup_date DATE, city STRING, state STRING, segment STRING",
    "products": "product_id STRING, product_name STRING, category STRING, list_price DECIMAL(10,2), "
                "is_discontinued BOOLEAN, description STRING",
    "orders": "order_id STRING, customer_id STRING, order_ts_utc TIMESTAMP, order_date DATE, "
              "status STRING, payment_method STRING, channel STRING, gross_amount DECIMAL(12,2)",
    "order_lines": "order_id STRING, line_number INT, product_id STRING, quantity INT, "
                   "unit_price DECIMAL(10,2), discount_pct INT, line_amount DECIMAL(12,2)",
    "refunds": "refund_id STRING, order_id STRING, refund_ts_utc TIMESTAMP, refund_date DATE, "
               "amount DECIMAL(12,2), reason STRING",
    "tickets": "ticket_id STRING, customer_id STRING, order_id STRING, opened_ts_utc TIMESTAMP, "
               "channel STRING, subject STRING, body STRING, category_truth STRING",
    "reviews": "review_id STRING, product_id STRING, customer_id STRING, review_date DATE, rating INT, "
               "review_text STRING",
}


def _rng(seed, part):
    """An independent random stream per table: changing one table never moves another."""
    return random.Random(f"{seed}-{part}")


def _utc(local):
    """Shop-local time -> the naive UTC time a database stores."""
    return local.replace(tzinfo=SHOP_ZONE).astimezone(timezone.utc).replace(tzinfo=None)


def make_products():
    """The fixed catalog."""
    return [{"product_id": p, "product_name": n, "category": c, "list_price": float(price),
             "is_discontinued": gone, "description": texts.PRODUCT_DESCRIPTIONS[p]}
            for p, n, c, price, gone in PRODUCTS]


def make_customers(n, seed):
    """`n` customers who signed up between January and May. One in five is a business."""
    rng, rows = _rng(seed, "customers"), []
    for i in range(1, n + 1):
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        city, state = rng.choice(CITIES)
        rows.append({"customer_id": f"C{i:05d}", "first_name": first, "last_name": last,
                     "email": f"{first}.{last}.{i}@example.com".lower(),
                     "signup_date": (FIRST_DAY + timedelta(days=rng.randint(0, 150))).date(),
                     "city": city, "state": state,
                     "segment": rng.choices(["retail", "business"], weights=[80, 20])[0]})
    return rows


def _order_time(rng, signup):
    """A local time after signup. Evenings are busy, so many orders are "tomorrow" in UTC."""
    first = datetime(signup.year, signup.month, signup.day) + timedelta(days=1)
    day = first + timedelta(days=rng.randint(0, (LAST_DAY - first).days))
    hour = rng.choices(range(8, 24), weights=[2] * 9 + [5] * 7)[0]
    return day + timedelta(hours=hour, minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))


def make_orders(customers, n, seed):
    """`n` orders and their lines. An order has 1 to 4 products, each with its own discount."""
    rng, orders, lines = _rng(seed, "orders"), [], []
    buyers = rng.sample(customers, k=int(len(customers) * 0.9))         # the others never buy
    drafts = sorted(((_order_time(rng, c["signup_date"]), c["customer_id"])
                     for c in (rng.choice(buyers) for _ in range(n))))
    for i, (local, customer_id) in enumerate(drafts, 1):
        order_id, gross = f"O{i:06d}", 0
        for n_line, (pid, _, _, price, _) in enumerate(rng.sample(PRODUCTS, k=rng.randint(1, 4)), 1):
            quantity, discount = rng.randint(1, 3), rng.choices([0, 10, 20], weights=[70, 20, 10])[0]
            cents = quantity * price * (100 - discount)
            gross += cents
            lines.append({"order_id": order_id, "line_number": n_line, "product_id": pid,
                          "quantity": quantity, "unit_price": float(price),
                          "discount_pct": discount, "line_amount": cents / 100})
        orders.append({"order_id": order_id, "customer_id": customer_id,
                       "order_ts_utc": _utc(local), "order_date": local.date(),
                       "status": rng.choices(["settled", "on_hold", "cancelled", "payment_failed"],
                                             weights=[76, 8, 10, 6])[0],
                       "payment_method": rng.choice(["credit_card", "paypal", "gift_card",
                                                     "bank_transfer"]),
                       "channel": rng.choices(["web", "store", "phone"], weights=[60, 25, 15])[0],
                       "gross_amount": gross / 100})
    return orders, lines


def make_refunds(orders, seed, rate=0.12):
    """Refund some settled orders, 1 to 30 days later: a quarter, a half or all of the money."""
    rng, rows = _rng(seed, "refunds"), []
    settled = [o for o in orders if o["status"] == "settled"]
    for order in rng.sample(settled, k=int(len(settled) * rate)):
        day = datetime(*order["order_date"].timetuple()[:3]) + timedelta(days=rng.randint(1, 30))
        local = day + timedelta(hours=rng.randint(9, 23), minutes=rng.randint(0, 59))
        rows.append({"order_id": order["order_id"], "refund_ts_utc": _utc(local),
                     "refund_date": local.date(),
                     "amount": round(order["gross_amount"] * 100) * rng.choice([1, 2, 4]) // 4 / 100,
                     "reason": rng.choice(["damaged", "wrong_item", "too_small", "too_large",
                                           "changed_mind"])})
    rows.sort(key=lambda r: (r["refund_ts_utc"], r["order_id"]))
    return [{"refund_id": f"R{i:05d}", **r} for i, r in enumerate(rows, 1)]


def _ticket_order(rng, category, orders, products_on, refunded):
    """An order that fits the ticket's category, and one product on it."""
    while True:
        order = rng.choice(orders)
        products = products_on[order["order_id"]]
        if category == "sizing":
            products = [p for p in products if CATEGORY[p] in texts.SIZED_CATEGORIES]
        if products and (category != "refund_status" or order["order_id"] in refunded):
            return order, rng.choice(products)


def make_tickets(orders, products_on, refunds, seed, per_category=20):
    """Support tickets. `category_truth` is the answer key: no model may see it."""
    rng, rows = _rng(seed, "tickets"), []
    refunded = {r["order_id"] for r in refunds}
    for category, parts in texts.TICKET_TEXT.items():
        for n in range(per_category):
            order, pid = _ticket_order(rng, category, orders, products_on, refunded)
            words = [parts["openers"][n % len(parts["openers"])],
                     *rng.sample(parts["details"], k=rng.randint(0, 2)), rng.choice(parts["asks"])]
            opened = order["order_ts_utc"] + timedelta(days=rng.randint(4, 14),
                                                       minutes=rng.randint(0, 600))
            rows.append({"customer_id": order["customer_id"], "order_id": order["order_id"],
                         "opened_ts_utc": opened, "channel": rng.choice(["email", "chat", "phone"]),
                         "subject": rng.choice(parts["subjects"]).format(product=NAME[pid]),
                         "body": " ".join(words).format(product=NAME[pid]),
                         "category_truth": category})
    rows.sort(key=lambda r: (r["opened_ts_utc"], r["order_id"]))
    return [{"ticket_id": f"T{i:04d}", **r} for i, r in enumerate(rows, 1)]


def _review_text(rng, rating, pid):
    """One to three sentences whose tone fits the stars."""
    mood = "happy" if rating >= 4 else "unhappy" if rating <= 2 else "mixed"
    good, bad = texts.REVIEW_REMARKS[CATEGORY[pid]]
    remark = rng.choice({"happy": good, "unhappy": bad, "mixed": good + bad}[mood])
    words = [rng.choice(texts.REVIEW_OPENERS[rating]), remark]
    if rng.random() < 0.4:
        words.append(rng.choice(texts.REVIEW_CLOSERS[mood]))
    return " ".join(words).format(product=NAME[pid])


def make_reviews(orders, products_on, seed, per_product=12):
    """Reviews by customers who have the product on a settled order."""
    rng, rows = _rng(seed, "reviews"), []
    settled = [o for o in orders if o["status"] == "settled"]
    for pid in NAME:
        buyers = [o for o in settled if pid in products_on[o["order_id"]]]
        for order in rng.sample(buyers, k=per_product):
            rating = rng.choices([1, 2, 3, 4, 5], weights=[8, 10, 17, 30, 35])[0]
            rows.append({"review_id": f"RV{len(rows) + 1:04d}", "product_id": pid,
                         "customer_id": order["customer_id"],
                         "review_date": order["order_date"] + timedelta(days=rng.randint(7, 40)),
                         "rating": rating, "review_text": _review_text(rng, rating, pid)})
    return rows


def generate_shop(seed=SEED, n_customers=400, n_orders=3000):
    """One call for everything. Returns {table_name: list of rows}."""
    customers = make_customers(n_customers, seed)
    orders, lines = make_orders(customers, n_orders, seed)
    refunds = make_refunds(orders, seed)
    products_on = {}
    for line in lines:
        products_on.setdefault(line["order_id"], []).append(line["product_id"])
    return {"customers": customers, "products": make_products(), "orders": orders,
            "order_lines": lines, "refunds": refunds,
            "tickets": make_tickets(orders, products_on, refunds, seed),
            "reviews": make_reviews(orders, products_on, seed)}
