"""The data is what the book says it is. Run with `pytest` from the root of the repository."""

import re

from local_shop import RAW, RAW_COLUMNS, SHOP, connect, run

import bank
import business_facts
import raw_tables
import shop
import texts

CON = connect()


def one(schema, sql):
    return run(CON, schema, sql)


def test_same_seed_same_data():
    assert shop.generate_shop() == SHOP
    assert shop.generate_shop(seed=1) != SHOP


def test_every_key_exists():
    ids = {t: {r[k] for r in SHOP[t]} for t, k in
           (("customers", "customer_id"), ("orders", "order_id"), ("products", "product_id"))}
    for table in ("orders", "order_lines", "refunds", "tickets", "reviews"):
        for row in SHOP[table]:
            for parent, key in (("customers", "customer_id"), ("orders", "order_id"),
                                ("products", "product_id")):
                assert key not in row or row[key] in ids[parent]


def test_facts_turn_raw_tables_into_the_clean_ones():
    """Reading the raw tables with the documented facts gives the same money, days and counts."""
    gross = "SELECT ROUND(SUM(qty * prc * (1 - dsc / 100.0)), 2) FROM ord_ln JOIN ord_hdr USING (ord_id) WHERE sts = 'S'"
    refund = "SELECT ROUND(SUM(rf_amt) / 100.0, 2) FROM rfd"
    assert one("raw", gross) == one("shop", "SELECT ROUND(SUM(gross_amount), 2) FROM orders WHERE status = 'settled'")
    assert one("raw", refund) == one("shop", "SELECT ROUND(SUM(amount), 2) FROM refunds")
    zone = {o["order_id"]: o for o in SHOP["orders"]}
    for ord_id, _, ts, *_ in RAW["ord_hdr"]:
        local = ts.replace(tzinfo=shop.timezone.utc).astimezone(shop.SHOP_ZONE)
        assert local.date() == zone[ord_id]["order_date"]


def test_export_is_stale_and_wrong():
    assert max(str(r[1]) for r in RAW["sales_export"]) < raw_tables.EXPORT_DATE
    march = "SELECT SUM({}) FROM {} WHERE {}"
    old = one("raw", march.format("total_amount", "sales_export",
                                  "status = 'completed' AND date_format(order_date, 'yyyy-MM') = '2026-03'"))
    new = one("shop", march.format("gross_amount", "orders",
                                   "status = 'settled' AND date_format(order_date, 'yyyy-MM') = '2026-03'"))
    assert abs(old[0][0] - new[0][0]) > 1000


def test_documents():
    docs = texts.document_rows()
    assert len({d["doc_id"] for d in docs}) == len(docs) == 9
    assert all(c["chunk_text"] for c in texts.chunk_rows())
    assert texts.build_pdf(docs[0]["content"]).startswith(b"%PDF")


def test_every_fact_is_in_every_place():
    comments = " ".join(t + " " + " ".join(c.values()) for t, c in business_facts.COMMENTS.values())
    views = " ".join(re.findall(r"comment: (.*)", " ".join(
        v + "\n" for v in business_facts.METRIC_VIEWS.values())))
    assert set(business_facts.FACT_MARKS) == set(business_facts.FACTS)
    for fact, (pasted, comment, view) in business_facts.FACT_MARKS.items():
        assert pasted in business_facts.FACTS[fact], fact
        assert comment in comments, fact
        if fact == "reason":
            assert view in business_facts.METRIC_VIEWS["refund_metrics"]
        else:
            assert view in views, fact


def test_comments_name_real_columns():
    for table, (_, columns) in business_facts.COMMENTS.items():
        assert set(columns) <= set(RAW_COLUMNS[table])


def test_bank():
    questions = bank.build_bank()
    assert len(questions) >= 120 and len(bank.TEMPLATES) >= 30
    assert len({q["question_id"] for q in questions}) == len(questions)
    assert len({q["question"] for q in questions}) == len(questions)
    dev = {q["template_id"] for q in questions if q["split"] == "dev"}
    held = {q["template_id"] for q in questions if q["split"] == "heldout"}
    assert not dev & held and len(held) >= 30
    assert not any("{" in q["question"] for q in questions)


def test_every_truth_is_one_clear_answer():
    for q in bank.build_bank():
        if q["difficulty"] == "unanswerable":
            assert q["truth_sql"] is None
            continue
        rows = one("shop", q["truth_sql"])
        assert rows and all(v is not None for row in rows for v in row), q["question_id"]


def test_rankings_have_no_ties():
    """A "best" that two products share would make a right answer look wrong."""
    for q in bank.build_bank():
        found = re.search(r"ORDER BY (.*) DESC LIMIT (\d)$", q["truth_sql"] or "")
        if not found:
            continue
        ranked = re.sub(r"^SELECT .*? FROM", f"SELECT {found[1]} FROM", q["truth_sql"], count=1)
        ranked = re.sub(r"LIMIT \d$", f"LIMIT {int(found[2]) + 1}", ranked)
        values = [r[0] for r in one("shop", ranked)]
        assert len(set(values)) == len(values), q["question_id"]


def test_schemas_match_the_rows():
    for name, columns in shop.SCHEMAS.items():
        assert [c.split(" ")[0] for c in columns.split(", ")] == list(SHOP[name][0]), name
