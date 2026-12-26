"""A stand-in for Spark and dbutils: tables in DuckDB, enough for the notebooks of Chapters 4 and 8."""

import pathlib
import sys
import types

import duckdb
import sqlglot

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Row(tuple):
    """A tuple whose values also have names."""

    def asDict(self):                                                                    # noqa: N802
        return dict(zip(self.names, self))


class FakeSpark:
    def __init__(self):
        self.con = duckdb.connect()
        self.con.execute("ATTACH ':memory:' AS lakeshore_context")

    def sql(self, text):
        if text == "SHOW CATALOGS":
            return self._rows(["catalog"], [("lakeshore_context",)])
        done = self.con.execute(sqlglot.transpile(text, read="databricks", write="duckdb")[0])
        return self._rows([c[0] for c in done.description or []], done.fetchall())

    @staticmethod
    def _rows(names, values):
        rows = []
        for value in values:
            rows.append(Row(value))
            rows[-1].names = names
        return types.SimpleNamespace(collect=lambda: rows)

    def createDataFrame(self, rows, columns):                                            # noqa: N802
        def save(mode, table):
            if mode == "overwrite":
                self.sql(f"DROP TABLE IF EXISTS {table}")
            self.sql(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")
            self.con.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(rows[0]))})", rows)
        writer = lambda mode: types.SimpleNamespace(saveAsTable=lambda table: save(mode, table))      # noqa: E731
        return types.SimpleNamespace(write=types.SimpleNamespace(mode=writer))


class Exit(Exception):
    """What dbutils.notebook.exit does."""


def run_notebook(path, spark, monkeypatch, model_class, **widgets):
    """Run a notebook file from top to bottom with fakes. Returns what it passes to notebook.exit."""
    values = {}

    def leave(message):
        raise Exit(message)

    declare = lambda name, default, *_: values.update({name: widgets.get(name, default)})             # noqa: E731
    dbutils = types.SimpleNamespace(
        widgets=types.SimpleNamespace(text=declare, dropdown=declare, get=values.__getitem__),
        notebook=types.SimpleNamespace(exit=leave))
    monkeypatch.setitem(sys.modules, "pandas", types.SimpleNamespace(DataFrame=lambda rows: rows))
    monkeypatch.setattr("ctxlab.models.Model", model_class)
    monkeypatch.chdir(path.parent)
    try:
        exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"),
             {"spark": spark, "dbutils": dbutils, "display": lambda *_: None, "__name__": "notebook"})
    except Exit as message:
        return str(message)
    raise AssertionError("the notebook did not reach notebook.exit")
