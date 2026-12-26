"""The jobs of the experiment of Chapter 14: choose a supplier, then complete an order.

A job has two orders, A and B, for two products with different suppliers.

    stage 1               choose the supplier of order A
    stage 2, dependent    complete order A, with the supplier of stage 1
    stage 2, separable    complete order B, whose supplier is given in the text

Both versions of stage 2 ask the same questions and need the same reading. Only the link to stage 1
differs. Standard library only; the same number gives the same job.
"""

import random
import re
from datetime import date, timedelta

import shop
from ctxlab import text_experiment
from ctxlab.agent import Tool, ToolError

LEVELS = {"standard": 6, "harder": 9}              # suppliers per order
NAMES = ["Alder", "Bluff", "Corvid", "Dunmore", "Eastgate", "Fairlane", "Granger", "Hollis", "Ironwood",
         "Juniper", "Kestrel", "Larkin", "Millrace", "Norwood", "Overlook", "Prairie", "Quarry", "Redstone"]
CARRIERS = ["Norfreight", "Bluepeak", "Tallgrass", "Rimline"]
TOWNS = ["Aurora", "Golden", "Pueblo", "Greeley", "Longmont", "Loveland"]
BLOCKS = ["closed", "late", "small"]               # the three ways a supplier can fail the rule

INSTRUCTIONS = """You buy stock for Lakeshore Outfitters, an outdoor shop. A job has stages. Do only the stage \
you are given.

Every fact comes from the tool read_records. Ask for all the records you need in one call. Never guess.

The rule for a supplier: take the lowest price per unit among the suppliers that
- take new orders on the order date,
- deliver by the date the goods are needed (order date plus delivery days),
- can sell the quantity (their largest order is not below it).

Finish with the lines the stage asks for, one per line, and nothing after them."""


# ------------------------------------------------------------------------------- one order
def make_order(rng, label, product, names, suppliers):
    """Offers, supplier records and the right answers of one order."""
    ordered = date(2026, 7, 6) + timedelta(days=rng.randrange(20))
    window = rng.randrange(12, 20)
    quantity = rng.randrange(50, 140)
    quantity += quantity % 12 == 0
    # Price order: 1 or 2 suppliers that fail, the choice, 1 that fails, the second choice, the rest.
    before = rng.choice([1, 2])
    works = [i in (before, before + 2) or (i > before + 2 and rng.random() < 0.5) for i in range(suppliers)]
    blocks, price, sellers = rng.sample(BLOCKS, 3), shop_price(product) * 0.5, []
    for i in range(suppliers):
        price += rng.randrange(20, 160) / 100
        block = None if works[i] else blocks[i % 3]
        starts = ordered - timedelta(days=rng.randrange(2, 9))
        sellers.append({
            "id": f"S{names[i][0]:02d}", "name": names[i][1], "price": round(price, 2),
            "days": window + rng.randrange(1, 5) if block == "late" else window - rng.randrange(1, 8),
            "case": rng.choice([c for c in (8, 12, 15, 18) if quantity % c]),
            "largest": quantity - rng.randrange(5, 25) if block == "small" else quantity + rng.randrange(40, 200),
            "carrier": rng.choice(CARRIERS), "works": works[i],
            "closed": (starts, ordered + timedelta(days=rng.randrange(2, 9))) if block == "closed"
            else (ordered + timedelta(days=30), ordered + timedelta(days=44))})
    chosen, second = [s for s in sellers if s["works"]][:2]
    units = -(-quantity // chosen["case"]) * chosen["case"]
    truth = {"supplier": chosen["id"], "units": units, "arrival": ordered + timedelta(days=chosen["days"]),
             "price": round(units * chosen["price"], 2), "second": second["id"]}
    return {"label": label, "product": product, "quantity": quantity, "ordered": ordered,
            "needed": ordered + timedelta(days=window), "sellers": sellers, "chosen": chosen, "truth": truth}


def shop_price(product):
    return next(p[3] for p in shop.PRODUCTS if p[0] == product)


def make_warehouses(rng, order):
    """Five warehouses for one order. The cheapest one has room for the quantity, not for full cases."""
    units, carrier = order["truth"]["units"], order["chosen"]["carrier"]
    others = [c for c in CARRIERS if c != carrier]
    room = [units - 1, units + 60, units + rng.randrange(5, 50), units + 90, units + 120]
    served = [True, False, True, True, rng.random() < 0.5]
    fee, rows = rng.randrange(20, 40), []
    for i, town in enumerate(rng.sample(TOWNS, 5)):
        fee += rng.randrange(3, 12)
        carriers = rng.sample(others, 2) + [carrier] * served[i]
        rows.append({"town": town, "room": room[i], "fee": fee, "carriers": sorted(carriers)})
    order["truth"]["warehouse"] = rows[2]["town"]
    return rows


# ------------------------------------------------------------------------------- the records
def day(d):
    return d.isoformat()


def records(rng, order, warehouses):
    """{name: text}. The offers stand in random order, so the first line is not the cheapest."""
    label, found = order["label"], {}
    lines = [f"{s['id']} {s['name']}: ${s['price']:.2f} a unit, {s['days']} days"
             for s in rng.sample(order["sellers"], len(order["sellers"]))]
    found[f"offers {label}"] = f"Offers for order {label}, {shop.NAME[order['product']]}\n" + "\n".join(lines)
    for s in order["sellers"]:
        found[f"supplier {s['id']}"] = (
            f"{s['id']} {s['name']}. Sells in full cases of {s['case']}. Largest order {s['largest']} units. "
            f"Payment within {rng.choice([14, 30, 45, 60])} days of delivery, {rng.randrange(1, 4)}% off if paid within "
            f"{rng.choice([5, 7, 10])}. A pallet holds {rng.randrange(4, 10)} cases. Ships with {s['carrier']}. Faulty "
            f"units are replaced within {rng.randrange(10, 28)} days, if reported within {rng.randrange(3, 10)}. Takes no "
            f"new orders from {day(s['closed'][0])} to {day(s['closed'][1])}.")
    found[f"warehouses {label}"] = f"Warehouses for order {label}\n" + "\n".join(
        f"{w['town']}: room for {w['room']} units, fee ${w['fee']}, served by {', '.join(w['carriers'])}"
        for w in rng.sample(warehouses, 5))
    return found


def in_groups(texts, orders):
    """What the agents of the experiment can read: three records per order, with all its suppliers in one.

    The suppliers stand in the order of their ids, which says nothing about their prices."""
    found = {}
    for order in orders:
        label, ids = order["label"], sorted(s["id"] for s in order["sellers"])
        found[f"offers {label}"] = texts[f"offers {label}"]
        found[f"suppliers {label}"] = f"Suppliers for order {label}\n" + "\n".join(texts[f"supplier {i}"] for i in ids)
        found[f"warehouses {label}"] = texts[f"warehouses {label}"]
    return found


def reader(texts):
    """The only tool. Every agent of every arm has it."""
    def read(names):
        names = [names] if isinstance(names, str) else names
        unknown = [n for n in names if n not in texts]
        if unknown:
            raise ToolError(f"No record {unknown}. The records are: {', '.join(texts)}.")
        return "\n\n".join(texts[n] for n in names)
    return Tool("read_records", "Read one or more records. Names: 'offers A' (all offers for an order), 'suppliers A' "
                "(the terms of all these suppliers), 'warehouses A' (rooms and fees for an order).",
                {"type": "object", "required": ["names"], "properties": {
                    "names": {"type": "array", "items": {"type": "string"}}}}, read)


# ------------------------------------------------------------------------------- the stages
def facts(order):
    return (f"{order['quantity']} units of {shop.NAME[order['product']]}, ordered on {day(order['ordered'])}, "
            f"needed by {day(order['needed'])}")


QUESTIONS = ["supplier", "units", "arrival", "price", "warehouse", "second"]
ASKED = """Finish with these six lines:
1 = id of the supplier of this order
2 = units to order: the quantity, rounded up to full cases of this supplier
3 = arrival date (YYYY-MM-DD)
4 = price of these units in dollars, before any discount and without the warehouse fee
5 = town of the warehouse: the lowest fee among those with room for these units and served by the supplier's carrier
6 = id of the second choice: the supplier the rule gives if this one cancels today"""


def make_job(number, level="standard"):
    """One job: the texts of its stages, its tool, and the truth of both versions of stage 2.

    `texts` has one text per supplier. `records` is what the tool returns."""
    rng, size = random.Random(1400 + number), LEVELS[level]
    ids, words = rng.sample(range(1, 90), 2 * size), rng.sample(NAMES, 2 * size)
    names, products = list(zip(ids, words)), rng.sample([p[0] for p in shop.PRODUCTS if p[3] >= 60], 2)
    a, b = (make_order(rng, label, product, names[i * size:(i + 1) * size], size)
            for i, (label, product) in enumerate(zip("AB", products)))
    texts = {}
    for order in (a, b):
        texts.update(records(rng, order, make_warehouses(rng, order)))
    given = f"{b['chosen']['id']} {b['chosen']['name']}"
    stage_1 = (f"Stage 1. Choose the supplier of order A: {facts(a)}. "
               "Finish with one line: 1 = id of the supplier")
    stage_2 = {
        "dependent": "Stage 2. Complete order A, with the supplier that stage 1 chooses. " + ASKED,
        "separable": f"Stage 2. Complete order B: {facts(b)}. Its supplier is {given}, chosen earlier by the same "
                     "rule. " + ASKED}
    sent = in_groups(texts, (a, b))
    return {"task_id": f"job-{number:03d}", "stage_1": stage_1, "stage_2": stage_2, "texts": texts, "records": sent,
            "orders": {"dependent": a, "separable": b}, "tools": [reader(sent)]}


def first_supplier(reply):
    """The supplier id in the last line `1 = S07` of a reply, or None."""
    found = re.findall(r"(?m)^\W*1\W*[=:.)]\W*(S\d{2})\b", reply or "")
    return found[-1] if found else None


def is_right(truth, answer):
    """An id may stand beside its name, as in `S07 Hollis`, and a town in a phrase, as in `Pueblo, fee $51`.
    A second id or town makes the answer wrong, unless it stands in brackets. The rest is compared as usual."""
    known = r"S\d{2}" if re.fullmatch(r"S\d{2}", str(truth)) else "|".join(TOWNS) if truth in TOWNS else None
    if answer and known:
        named = re.findall(rf"\b(?:{known})\b", re.sub(r"\([^)]*\)", "", answer), re.IGNORECASE)
        return {name.lower() for name in named} == {truth.lower()}
    return text_experiment.is_right(truth, answer)
