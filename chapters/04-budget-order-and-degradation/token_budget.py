"""A token budget per element, checked against a finished run, and a limit for the answer from saved answers.

The three requests of "the model" are written here, so the run is the same every time and costs nothing. The tools,
the tables and the loop are the real ones. The notebook `04-token-budget.py` uses this file.
"""

import csv
import pathlib

from ctxlab import anatomy, tools
from ctxlab.agent import ScriptedModel

ROOT = pathlib.Path(__file__).resolve().parents[2]

BUDGET = {"instructions": 150, "tool definitions": 500,
          "data description": 400, "history": 400, "retrieved text": 500,
          "tool results": 500, "question": 100}


def budget_report(messages, specs, budget):
    requests = [anatomy.estimate(sent, specs)
                for sent in anatomy.requests_of_run(messages)]
    print(f"{'element':<18}{'budget':>7}{'largest':>9}{'run':>7}")
    for element, limit in budget.items():
        sizes = [request.get(element, 0) for request in requests]
        flag = "  OVER" if max(sizes) > limit else ""
        print(f"{element:<18}{limit:>7,}{max(sizes):>9,}{sum(sizes):>7,}{flag}")
    totals = [sum(request.values()) for request in requests]
    print(f"{'all':<18}{sum(budget.values()):>7,}{max(totals):>9,}"
          f"{sum(totals):>7,}")


QUESTION = ("Which three days of June 2026 had the most orders, and what is our rule for returning a used tent?")
ALL_ROWS = ("run_sql", '{"query": "SELECT * FROM ord_hdr WHERE ord_ts >= \'2026-06-01\' '
                       'AND ord_ts < \'2026-07-01\' ORDER BY ord_ts"}')
COUNTS = ("run_sql", '{"query": "SELECT to_date(from_utc_timestamp(ord_ts, \'America/Denver\')) AS day, '
                     'COUNT(*) AS orders FROM ord_hdr '
                     'WHERE to_date(from_utc_timestamp(ord_ts, \'America/Denver\')) '
                     'BETWEEN \'2026-06-01\' AND \'2026-06-30\' GROUP BY 1 ORDER BY orders DESC, day LIMIT 3"}')
POLICY = ("search_documents", '{"query": "return a used tent"}')
DETOUR, DIRECT = (ALL_ROWS, COUNTS, POLICY), (COUNTS, POLICY)


def staged_run(spark, places, search, requests):
    """(messages, tool definitions) of a run in which the model asks for exactly these tools."""
    agent = tools.baseline_agent(spark, places, ScriptedModel(*requests, "(the answer)"), search)
    return agent.run(QUESTION).messages, [tool.spec() for tool in agent.tools.values()]


def answers_cut(caps=(200, 400, 600, 800, 1000)):
    path = ROOT / "chapters/06-data-as-context/results/pilot-answers.csv"
    with open(path, newline="") as file:
        used = sorted(int(row["completion_tokens"])
                      for row in csv.DictReader(file)
                      if row["model"].endswith("gpt-oss-120b"))
    for cap in caps:
        cut = sum(n > cap for n in used)
        print(f"cap {cap:>5,}: {cut:>3} of {len(used)} answers cut, "
              f"{cut / len(used):.0%}")
    print("median", used[len(used) // 2], " largest", used[-1])
