"""Run SQL that a model wrote, without letting it change anything."""

import re

REFUSAL = "CANNOT_ANSWER"
FORBIDDEN = re.compile(
    r"\b(insert|update|delete|merge|drop|create|alter|grant|revoke|call|copy|truncate|refresh|optimize"
    r"|vacuum|execute|declare|use|set)\b"
    r"|\b(ai_\w+|http_request|remote_query|read_files|vector_search|java_method|reflect|try_reflect"
    r"|secret|try_secret|identifier)\s*\("
    r"|\$\w*\$"
    r"|\b(information_schema|system)\s*\.", re.IGNORECASE)


class NotAllowed(Exception):
    """The statement is not a single read-only query."""


def extract_sql(answer):
    """The SQL in a model's answer, without code fences, or None if the model refused."""
    if REFUSAL in answer.upper():
        return None
    fenced = re.search(r"```(?:sql)?\s*(.*?)```", answer, re.DOTALL | re.IGNORECASE)
    return (fenced.group(1) if fenced else answer).strip().rstrip(";").strip()


def _code_only(sql):
    """The statement without comments and without the text inside quotes."""
    raw = r"\br'[^']*'|\br\"[^\"]*\"|"                    # in r'...' a backslash is just a backslash
    pattern = raw + r"--[^\r\n]*|/\*.*?\*/|'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|`[^`]*`"
    return re.sub(pattern, " x ", sql, flags=re.DOTALL | re.IGNORECASE)


def check_read_only(sql):
    """Raise NotAllowed unless `sql` is one SELECT. The first line of defence, not the only one."""
    code = _code_only(sql).strip()
    if not re.match(r"(select|with)\b", code, re.IGNORECASE):
        raise NotAllowed("not a SELECT")
    if ";" in code:
        raise NotAllowed("more than one statement")
    found = FORBIDDEN.search(code)
    if found:
        raise NotAllowed(f"forbidden word: {found.group(0).strip()}")
    return sql


def run_read_only(spark, sql, schema, max_rows=100):
    """Run one SELECT with `schema` as the current schema. Returns a list of tuples."""
    check_read_only(sql)
    catalog, name = schema.split(".")
    spark.sql(f"USE CATALOG {catalog}")
    spark.sql(f"USE SCHEMA {name}")
    return [tuple(row) for row in spark.sql(sql).limit(max_rows).collect()]


def uses_table(sql, table):
    """Does the statement mention this table?"""
    return bool(sql) and bool(re.search(rf"\b{re.escape(table)}\b", _code_only(sql).replace("`", ""),
                                        re.IGNORECASE))
