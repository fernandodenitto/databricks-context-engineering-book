# Databricks notebook source
# MAGIC %md
# MAGIC # What the query engine keeps out of the context
# MAGIC
# MAGIC A copy of the customer table gets a row filter and a column mask. Then the agent's own tool, `run_sql`, reads it.
# MAGIC The tool and the prompt stay as they are.
# MAGIC
# MAGIC Run `setup/00-setup` first. No model is called. The notebook works in the schema `lab` and removes what it made.
# MAGIC
# MAGIC You are one user, and you are not in the group `support_leads`. So you see the restricted side only.

# COMMAND ----------

import json
import pathlib
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / "shared")]

from ctxlab import config
from ctxlab.tools import make_tools

places = config.Places(spark)
bare, lab = places.name("bare"), places.name("lab")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {lab}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## The copy, a filter and a mask

# COMMAND ----------

spark.sql(f"DROP TABLE IF EXISTS {lab}.customers_guarded")
spark.sql(f"""CREATE TABLE {lab}.customers_guarded AS
              SELECT cst_id, fnm, lnm, eml, cty, stt FROM {bare}.cst""")

spark.sql(f"""
CREATE OR REPLACE FUNCTION {lab}.colorado_only(state STRING)
RETURN is_account_group_member('support_leads') OR state = 'CO'""")

spark.sql(f"""
CREATE OR REPLACE FUNCTION {lab}.hide_email(email STRING)
RETURN CASE WHEN is_account_group_member('support_leads') THEN email
            ELSE '(hidden)' END""")

# COMMAND ----------

run_sql = make_tools(spark, lab, search=None)[1].function
QUESTION = "SELECT stt, COUNT(*) AS n, MIN(eml) AS an_email FROM customers_guarded GROUP BY stt ORDER BY stt"
before = run_sql(QUESTION)["rows"]
print("before:", len(before), "states,", sum(r[1] for r in before), "customers")

# COMMAND ----------

spark.sql(f"""ALTER TABLE {lab}.customers_guarded
              SET ROW FILTER {lab}.colorado_only ON (stt)""")
spark.sql(f"""ALTER TABLE {lab}.customers_guarded
              ALTER COLUMN eml SET MASK {lab}.hide_email""")
after = run_sql(QUESTION)["rows"]
print("after: ", after)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Clean up
# MAGIC
# MAGIC The filter and the mask go first. A function that a table still needs must not be dropped.

# COMMAND ----------

spark.sql(f"ALTER TABLE {lab}.customers_guarded DROP ROW FILTER")
spark.sql(f"ALTER TABLE {lab}.customers_guarded ALTER COLUMN eml DROP MASK")
spark.sql(f"DROP TABLE {lab}.customers_guarded")
spark.sql(f"DROP FUNCTION {lab}.colorado_only")
spark.sql(f"DROP FUNCTION {lab}.hide_email")

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"states_before": len(before), "after": after}, default=str))
