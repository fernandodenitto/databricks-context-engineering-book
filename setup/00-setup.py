# Databricks notebook source
# MAGIC %md
# MAGIC # Setup: everything the chapters read
# MAGIC
# MAGIC Run this notebook once. It takes a few minutes on serverless compute. Only the last step calls a
# MAGIC model: it embeds the 54 chunks, about 4,000 tokens.
# MAGIC
# MAGIC It is safe to run again: it writes the same tables with the same rows. It never touches your
# MAGIC answers in `lab.answers`.
# MAGIC
# MAGIC | Schema | Content |
# MAGIC |---|---|
# MAGIC | `bare` | eight source tables: short names, codes, no comments |
# MAGIC | `documented` | the same tables with comments and keys, and four metric views |
# MAGIC | `shop` | clean tables for the truth queries. A model must never see them |
# MAGIC | `knowledge` | documents, chunks and their embeddings |
# MAGIC | `lab` | the question bank and the answers of your experiments |
# MAGIC
# MAGIC They go in a catalog called `lakeshore_context`. If you may not create a catalog, they go in the
# MAGIC catalog `workspace` and every schema gets the prefix `lakeshore_context_`.

# COMMAND ----------

import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / folder) for folder in ("shared", "datagen", "questions")]

import bank
import business_facts
import raw_tables
import shop
import texts
from ctxlab import config, experiment, notebook, search
from ctxlab.models import Model, ModelUnavailable

spark.conf.set("spark.sql.session.timeZone", "UTC")
places = config.Places(spark, create=True)
for schema, about in config.SCHEMAS.items():
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {places.name(schema)} COMMENT '{about}'")
print("Everything goes in", places.name("*"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## The clean tables
# MAGIC
# MAGIC The generator uses a fixed seed, so your numbers are the numbers in the book.

# COMMAND ----------

data = shop.generate_shop()
for table, columns in shop.SCHEMAS.items():
    n = notebook.write_rows(spark, f"{places.name('shop')}.{table}", columns,
                            [tuple(row.values()) for row in data[table]])
    print(f"shop.{table:<12} {n:>6} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The source tables, twice
# MAGIC
# MAGIC Same rows, same names. The second copy also has comments and keys.

# COMMAND ----------

raw = raw_tables.make_raw_tables(data)
bare, documented = places.name("bare"), places.name("documented")

for table, columns in raw_tables.SCHEMAS.items():
    n = notebook.write_rows(spark, f"{bare}.{table}", columns, raw[table])
    create = notebook.create_statement(
        f"{documented}.{table}", columns, business_facts.COMMENTS[table],
        business_facts.PRIMARY_KEYS.get(table, ()), business_facts.FOREIGN_KEYS.get(table))
    notebook.write_rows(spark, f"{documented}.{table}", columns, raw[table], create)
    print(f"{table:<12} {n:>6} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The metric views

# COMMAND ----------

for view, definition in business_facts.METRIC_VIEWS.items():
    spark.sql(f"CREATE OR REPLACE VIEW {documented}.{view} WITH METRICS LANGUAGE YAML AS $$\n"
              + definition.replace("{schema}", documented) + "$$")
    print("metric view", view)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Documents and chunks

# COMMAND ----------

knowledge = places.name("knowledge")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {knowledge}.files")
for doc in texts.document_rows():
    pathlib.Path(places.files(), doc["file_name"]).write_text(doc["content"], encoding="utf-8")
pathlib.Path(places.files(), "returns-and-refunds.pdf").write_bytes(
    texts.build_pdf(texts.document_rows()[0]["content"]))

documents, chunks = texts.document_rows(), texts.chunk_rows()
notebook.write_rows(spark, f"{knowledge}.documents",
                    "doc_id STRING, title STRING, doc_type STRING, file_name STRING, content STRING, "
                    "updated_date STRING, superseded_on STRING", [tuple(d.values()) for d in documents])
notebook.write_rows(spark, f"{knowledge}.chunks",
                    "chunk_id STRING, doc_id STRING, title STRING, heading STRING, chunk_text STRING, "
                    "updated_date STRING", [tuple(c.values()) for c in chunks])
spark.sql(f"ALTER TABLE {knowledge}.chunks SET TBLPROPERTIES (delta.enableChangeDataFeed = true)")
print(len(documents), "documents,", len(chunks), "chunks")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The question bank

# COMMAND ----------

lab = places.name("lab")
questions = bank.build_bank()
notebook.write_rows(spark, f"{lab}.questions",
                    "question_id STRING, template_id STRING, split STRING, difficulty STRING, "
                    "traps STRING, question STRING, truth_sql STRING, decimals INT, is_ordered BOOLEAN",
                    [tuple(q.values()) for q in questions])
experiment.create_answers_table(spark, f"{lab}.answers")
display(spark.sql(f"""SELECT split, difficulty, COUNT(DISTINCT template_id) AS templates, COUNT(*) AS questions
                      FROM {lab}.questions GROUP BY ALL ORDER BY ALL"""))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Checks
# MAGIC
# MAGIC Three ways to the same number: the clean tables, the source tables read with the documented facts,
# MAGIC and the metric view. If they disagree, stop here.

# COMMAND ----------

by_shop = spark.sql(f"""
  SELECT date_format(o.order_date, 'yyyy-MM') AS month, SUM(o.gross_amount - COALESCE(r.amount, 0)) AS net
  FROM {places.name('shop')}.orders o LEFT JOIN {places.name('shop')}.refunds r USING (order_id)
  WHERE o.status = 'settled' GROUP BY 1 ORDER BY 1""").collect()

by_source = spark.sql(f"""
  WITH lines AS (SELECT ord_id, SUM(qty * prc * (1 - dsc / 100)) AS gross FROM {bare}.ord_ln GROUP BY 1)
  SELECT date_format(from_utc_timestamp(o.ord_ts, 'America/Denver'), 'yyyy-MM') AS month,
         SUM(l.gross - COALESCE(r.rf_amt, 0) / 100) AS net
  FROM {bare}.ord_hdr o JOIN lines l USING (ord_id) LEFT JOIN {bare}.rfd r USING (ord_id)
  WHERE o.sts = 'S' GROUP BY 1 ORDER BY 1""").collect()

by_view = spark.sql(f"""
  SELECT date_format(order_month, 'yyyy-MM') AS month, MEASURE(net_revenue) AS net
  FROM {documented}.sales_metrics GROUP BY 1 ORDER BY 1""").collect()

for a, b, c in zip(by_shop, by_source, by_view):
    print(a.month, f"{a.net:>12,.2f}{b.net:>14,.2f}{c.net:>14,.2f}")
    assert abs(float(a.net) - float(b.net)) < 0.005 and abs(float(a.net) - float(c.net)) < 0.005
assert len(by_shop) == len(by_source) == 6

# COMMAND ----------

# MAGIC %md
# MAGIC ## The embeddings
# MAGIC
# MAGIC Eight chunks per call, because Free Edition refused sixteen. If the daily limit stops it, everything
# MAGIC else is ready: run the notebook again tomorrow, and it embeds only what is missing.

# COMMAND ----------

try:
    print(search.embed_chunks(spark, Model(config.EMBEDDING_SERVICE), knowledge), "chunks embedded now")
except ModelUnavailable as error:
    print("STOPPED, run this notebook again later:", error)

# COMMAND ----------

rows = {t: spark.table(f"{bare}.{t}").count() for t in raw_tables.SCHEMAS}
assert rows == {t: spark.table(f"{documented}.{t}").count() for t in raw_tables.SCHEMAS}
dbutils.notebook.exit(f"ready in {places.catalog}: {rows}")
