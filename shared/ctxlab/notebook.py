"""Small helpers for notebooks: write rows to a table, describe tables for a prompt."""

import json
from decimal import Decimal


def write_rows(spark, table, columns, rows, create=None):
    """Replace the content of `table` with `rows` (tuples in the order of `columns`).

    `create` is an optional CREATE statement, for a table with comments and keys."""
    money = [i for i, c in enumerate(columns.split(", ")) if "DECIMAL" in c]
    fixed = [tuple(Decimal(str(v)) if i in money else v for i, v in enumerate(r)) for r in rows]
    frame = spark.createDataFrame(fixed, columns)
    if create:
        spark.sql(create)
        frame.write.mode("append").saveAsTable(table)
    else:
        frame.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(table)
    return len(rows)


def create_statement(table, columns, comments, primary_key=(), foreign_keys=None):
    """CREATE OR REPLACE TABLE with a comment on the table and on its columns, and its keys."""
    about, by_column = comments
    schema = table.rsplit(".", 1)[0]
    text = lambda s: "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"      # noqa: E731
    lines = []
    for column in columns.split(", "):
        name = column.split(" ")[0]
        lines.append(column + (" NOT NULL" if name in primary_key else "")
                     + (f" COMMENT {text(by_column[name])}" if name in by_column else ""))
    if primary_key:
        lines.append(f"PRIMARY KEY ({', '.join(primary_key)})")
    lines += [f"FOREIGN KEY ({c}) REFERENCES {schema}.{t}" for c, t in (foreign_keys or {}).items()]
    return (f"CREATE OR REPLACE TABLE {table} (\n  " + ",\n  ".join(lines)
            + f"\n) COMMENT {text(about)}")


def describe(spark, table):
    """What Unity Catalog knows about a table: {name, comment, columns: [{name, type, comment}]}."""
    raw = json.loads(spark.sql(f"DESCRIBE TABLE EXTENDED {table} AS JSON").collect()[0][0])
    columns = [{"name": c["name"], "type": c["type"]["name"], "comment": c.get("comment"),
                "measure": bool(c.get("is_measure"))} for c in raw["columns"]]
    return {"name": raw["table_name"], "comment": raw.get("comment"), "columns": columns}


def table_as_text(info, comments=False):
    """One table for a prompt: a line per column, with or without the comments."""
    note = lambda c: f"  -- {c}" if comments and c else ""                         # noqa: E731
    lines = [f"TABLE {info['name']}{note(info['comment'])}"]
    lines += [f"  {c['name']} {c['type'].upper()}{note(c['comment'])}" for c in info["columns"]]
    return "\n".join(lines)


def metric_view_as_text(info):
    """One metric view for a prompt: dimensions and measures with their comments."""
    def lines(measure):
        return [f"    {c['name']}{'  -- ' + c['comment'] if c['comment'] else ''}"
                for c in info["columns"] if c["measure"] == measure]
    return "\n".join([f"METRIC VIEW {info['name']}  -- {info['comment']}",
                      "  dimensions:", *lines(False), "  measures:", *lines(True)])
