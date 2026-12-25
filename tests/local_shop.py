"""Load the generated shop into DuckDB, so the truth queries can be checked without a workspace.

Needs `pip install duckdb sqlglot`. The notebooks never import this file.
"""

import csv
import pathlib
import sys
import tempfile

import duckdb
import sqlglot

ROOT = pathlib.Path(__file__).resolve().parents[1]
for folder in ("datagen", "questions", "shared"):
    sys.path.insert(0, str(ROOT / folder))

import raw_tables  # noqa: E402
import shop  # noqa: E402

SHOP = shop.generate_shop()
RAW = raw_tables.make_raw_tables(SHOP)
RAW_COLUMNS = {t: [c.split(" ")[0] for c in s.split(", ")] for t, s in raw_tables.SCHEMAS.items()}


def load(con, schema, name, columns, rows):
    """Write the rows to a CSV and let DuckDB read it: much faster than inserting."""
    con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    with tempfile.NamedTemporaryFile("w", suffix=".csv", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)
        f.flush()
        con.execute(f"CREATE TABLE {schema}.{name} AS SELECT * FROM read_csv('{f.name}', header=true)")


def connect(orders=None):
    """A database with the schemas `shop` and `raw`. Pass other `orders` to simulate a mistake."""
    con = duckdb.connect()
    for name, rows in {**SHOP, "orders": orders or SHOP["orders"]}.items():
        load(con, "shop", name, list(rows[0]), [list(r.values()) for r in rows])
    for name, rows in RAW.items():
        load(con, "raw", name, RAW_COLUMNS[name], rows)
    return con


def run(con, schema, sql):
    """Run Databricks SQL on DuckDB, with `schema` as the current schema."""
    con.execute(f"SET search_path = '{schema}'")
    return con.execute(sqlglot.transpile(sql, read="databricks", write="duckdb")[0]).fetchall()
