# Tests

They run on your computer, without a workspace:

```bash
pip install pytest duckdb sqlglot requests
python -m pytest tests
```

`local_shop.py` loads the generated data into DuckDB and runs every truth query there.
`local_workspace.py` runs the notebook of Chapter 6 there, with a fake model.
