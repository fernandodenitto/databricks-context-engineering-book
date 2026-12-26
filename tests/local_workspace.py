"""Enough of a workspace to run the notebook of Chapter 6 on your computer, with a fake model.

`LocalSpark` answers the statements that the notebook sends: descriptions come from the generator,
queries run in DuckDB. Metric views can be described but not queried: DuckDB has none.
"""

import json
import re
import types
from unittest import mock

from local_shop import ROOT, connect, run

import business_facts
import raw_tables

NOTEBOOK = ROOT / "chapters" / "06-data-as-context" / "06-data-as-context.py"
CATALOG = "lakeshore_context"


def _describe_table(schema, table):
    about, comments = business_facts.COMMENTS[table] if schema == "documented" else (None, {})
    columns = []
    for column in raw_tables.SCHEMAS[table].split(", "):
        name, kind = column.split(" ")
        kind = "timestamp_ltz" if kind == "TIMESTAMP" else kind.split("(")[0].lower()
        columns.append({"name": name, "type": {"name": kind}, "comment": comments.get(name)})
    return {"table_name": table, "comment": about, "columns": columns}


def _describe_view(view):
    """Read the few lines of YAML that matter. No YAML package: the standard library has none."""
    text = business_facts.METRIC_VIEWS[view]
    columns, measures = [], False
    for line in text.splitlines():
        if line in ("dimensions:", "measures:"):
            measures = line == "measures:"
        elif found := re.match(r"  - name: (.*)", line):
            columns.append({"name": found[1], "type": {"name": "string"}, "comment": None, "is_measure": measures})
        elif found := re.match(r"    comment: (.*)", line):
            columns[-1]["comment"] = found[1]
    return {"table_name": view, "comment": re.search(r"^comment: (.*)", text, re.M)[1], "columns": columns}


class Rows(list):
    """The result of a statement: collect() and limit() are all the notebook uses."""

    def collect(self):
        return self

    def limit(self, n):
        return Rows(self[:n])


class LocalSpark:
    def __init__(self):
        self.con, self.schema, self.saved = connect(), None, []
        self.conf = types.SimpleNamespace(set=lambda *_: None)

    def sql(self, text):
        if text == "SHOW CATALOGS":
            return Rows([(CATALOG,)])
        if found := re.match(r"DESCRIBE TABLE EXTENDED (\S+) AS JSON", text):
            schema, name = found[1].split(".")[-2:]
            info = _describe_view(name) if name in business_facts.METRIC_VIEWS else _describe_table(schema, name)
            return Rows([(json.dumps(info),)])
        if found := re.match(r"USE SCHEMA (\w+)", text):
            self.schema = {"shop": "shop"}.get(found[1], "raw")
            return Rows()
        if text.startswith(("USE CATALOG", "CREATE TABLE IF NOT EXISTS")):
            return Rows()
        if found := re.match(r"SELECT (.*) FROM \S+\.answers WHERE experiment = '(.*)'", text):
            rows = [r for r in self.saved if r["experiment"] == found[2]]
            if found[1] == "*":
                return Rows(rows)
            return Rows(tuple(r[c] for c in found[1].split(", ")) for r in rows)
        return Rows(run(self.con, self.schema, text))

    def createDataFrame(self, rows, columns):                                      # noqa: N802
        names = [c.split(" ")[0] for c in columns.split(", ")]
        writer = types.SimpleNamespace(saveAsTable=lambda _: self.saved.extend(dict(zip(names, r)) for r in rows))
        return types.SimpleNamespace(write=types.SimpleNamespace(mode=lambda _: writer))


class Stop(Exception):
    """What dbutils.notebook.exit does: end the notebook with a message."""


def make_dbutils(**widgets):
    values = {}
    declare = lambda name, default, *_: values.setdefault(name, str(widgets.get(name, default)))    # noqa: E731

    def leave(message):
        raise Stop(message)
    return types.SimpleNamespace(
        widgets=types.SimpleNamespace(text=declare, dropdown=declare, get=lambda name: values[name]),
        notebook=types.SimpleNamespace(exit=leave))


def cells(path=NOTEBOOK):
    """The code cells of a notebook, without the text cells."""
    parts = path.read_text(encoding="utf-8").split("# COMMAND ----------")
    return [p for p in parts if not all(x.startswith("#") or not x.strip() for x in p.splitlines())]


def run_notebook(spark=None, path=NOTEBOOK, until=None, model=None, **widgets):
    """Run the cells in order and return the names they defined. Stops before a cell with `until`.

    `model` takes the place of the class Model. Without one, no notebook can call anything."""
    names = {"spark": spark or LocalSpark(), "dbutils": make_dbutils(**widgets), "display": lambda *_: None}
    try:
        with mock.patch("ctxlab.models.Model", model or (lambda name: name)):
            for cell in cells(path):
                if until and until in cell:
                    break
                exec(compile(cell, str(path), "exec"), names)
    except Stop as message:
        names["exit"] = str(message)
    return names
