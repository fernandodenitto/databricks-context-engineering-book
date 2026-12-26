"""Three rehearsals for Chapter 14. The replies of the models are written by us; the rest is real code.

    python chapters/14-several-agents-long-tasks/handoff_examples.py

They show how a loss of context looks. They say nothing about how often a model causes it.
"""

import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / f) for f in ("shared", "datagen")] + [str(pathlib.Path(__file__).parent)]

import restock_jobs  # noqa: E402
from ctxlab import handoff  # noqa: E402
from ctxlab.agent import Agent, ScriptedModel  # noqa: E402
from ctxlab.long_task import Plan  # noqa: E402

JOB = restock_jobs.make_job(1)
TOOLS = [restock_jobs.reader(JOB["texts"])]         # here each supplier is a record of its own
GOAL = "Restock 104 Torrent 65L Backpacks, needed by 2026-07-21."
FACTS = {"quantity": ["104"], "deadline": ["2026-07-21"],
         "chosen supplier": ["s21"], "why not S57": ["s57", "late"]}


def scripted(*replies):
    """An agent with real records, whose model plays back `replies`."""
    return Agent(ScriptedModel(*replies), "You buy stock.", TOOLS)


def read(*names):
    return "read_records", json.dumps({"names": list(names)})


def run_team(second_task, *second_replies):
    """An orchestrator with two sub-agents. Returns the runs of the sub-agents."""
    runs = []
    buyer = scripted(
        read("offers A"), read("supplier S57", "supplier S06", "supplier S21"),
        "Supplier: S21 Kestrel. S57 is cheaper but arrives late, S06 is too small.")
    planner = scripted(*second_replies)
    team = [handoff.as_tool("choose_supplier", "Chooses a supplier.", buyer, runs),
            handoff.as_tool("book_delivery", "Books a warehouse.", planner, runs)]
    orchestrator = Agent(ScriptedModel(
        ("choose_supplier", json.dumps({"task": GOAL + " Choose the supplier."})),
        ("book_delivery", json.dumps({"task": second_task})),
        "Done."), "You coordinate the restock.", team)
    orchestrator.run(GOAL)
    return runs


def contradiction():
    """The same team twice. Only the text of the second task changes."""
    bare = run_team(
        "Book the warehouse for the 104 backpacks of order A.",
        read("offers A", "warehouses A"), read("supplier S57"),
        "Booked Longmont: 105 units from S57 Quarry, the best price, "
        "by Norfreight.")
    told = run_team(
        "Book the warehouse for order A: 104 backpacks, needed by 2026-07-21. "
        "Supplier S21 Kestrel is decided: S57 is cheaper but late. "
        "Do not reopen this.",
        read("supplier S21", "warehouses A"),
        "Booked Pueblo: 105 units from S21 Kestrel, by Bluepeak.")
    for label, runs in (("task only", bare), ("decision included", told)):
        print(f"--- {label}")
        for name, result in runs:
            print(f"{name}: {result.answer}")
        print("not told:", handoff.not_told(runs[1][1].messages, FACTS))


def flood(teams=5):
    """What the orchestrator carries after each sub-agent, with full results and with reports."""
    shelf, full, short = handoff.Shelf(), 0, 0
    print("sub-agents   full results   reports")
    for number in range(1, teams + 1):
        job = restock_jobs.make_job(number)
        truth, records = job["orders"]["dependent"]["truth"], job["records"]
        everything = "\n\n".join(t for n, t in records.items() if n.endswith(" A"))
        full += len(everything) // 4
        short += len(shelf.report(
            everything, "One supplier passes at the lowest price.",
            {"supplier": truth["supplier"], "units": truth["units"],
             "arrival": truth["arrival"]})) // 4
        print(f"{number:>10}{full:>15,}{short:>10,}")
    print()
    print(handoff.Shelf().report(
        "...", "One supplier passes at the lowest price.",
        {"supplier": "S21", "units": 105, "arrival": "2026-07-16"},
        "S55, S64 and S73 were not read"))


STEPS = {
    "supplier": {"needs": [], "task": "Choose the supplier of order A."},
    "photos": {"needs": [], "task": "Check that each product has a photo."},
    "units": {"needs": ["supplier"], "task": "Round 104 up to full cases."},
    "warehouse": {"needs": ["supplier", "units"], "task": "Book a warehouse."},
    "announce": {"needs": ["warehouse", "photos"], "task": "Write to the stores."},
}


def checkpoint(folder):
    """A process stops after two steps. A second one reads the file and goes on."""
    path = pathlib.Path(folder) / "restock.json"
    plan = Plan(STEPS, path)
    for number, wave in enumerate(plan.waves(), 1):
        print(f"wave {number}: {', '.join(wave)}")
    plan.finish("supplier", "S21 Kestrel, cases of 15, ships with Bluepeak")
    plan.finish("units", "105")
    del plan                                    # the process ends here

    plan = Plan(STEPS, path)
    print("ready after the restart:", plan.ready())
    print(plan.context("warehouse"))


if __name__ == "__main__":
    contradiction()
    print()
    flood()
    print()
    with tempfile.TemporaryDirectory() as temporary:
        checkpoint(temporary)
