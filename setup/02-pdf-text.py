# Databricks notebook source
# MAGIC %md
# MAGIC # Optional: get the text out of a PDF
# MAGIC
# MAGIC > **Draft.** Not yet run on Free Edition in this form.
# MAGIC
# MAGIC `ai_parse_document` may be refused on Free Edition: "Access to this model is disabled for your
# MAGIC workspace". For a PDF that contains text, a small library is enough. It does not read scans, and it
# MAGIC does not understand tables or columns.

# COMMAND ----------

# MAGIC %pip install --quiet pypdf==7.4.2

# COMMAND ----------

import pathlib
import re
import sys

ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / "shared"), str(ROOT / "datagen")]

import texts
from ctxlab import config
from pypdf import PdfReader

path = f"{config.Places(spark).files()}/returns-and-refunds.pdf"
pages = [page.extract_text() for page in PdfReader(path).pages]
print(len(pages), "pages,", sum(map(len, pages)), "characters")
print(pages[0][:600])

# COMMAND ----------

# MAGIC %md
# MAGIC We made this PDF from a document we have, so we can check that no word was lost.

# COMMAND ----------


def words(text):
    """The words of a text, in order, without layout or punctuation."""
    return re.findall(r"\w+", text)


original = words(texts.document_rows()[0]["content"])
extracted = words("\n".join(pages))
print(len(original), "words in the document,", len(extracted), "words in the PDF")
assert extracted == original

# COMMAND ----------

dbutils.notebook.exit(f"{len(pages)} pages, {len(extracted)} words, all equal")
