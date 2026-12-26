"""What a run pays for tools and skills: all at the start, or a menu first and the rest on demand.

    python chapters/11-tools-mcp-and-skills/loading_cost.py

Every model call sends the definitions again, so a run pays for them once per call. Tokens are
characters divided by four. Answers and tool results are left out: both ways have the same ones.
"""

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "shared"), str(pathlib.Path(__file__).parent)]

import tool_catalog as catalog  # noqa: E402
from ctxlab import skills  # noqa: E402

BASE = 900                          # instructions, tables and question of a request like the baseline's
SEARCH_TOOL = {"type": "function", "function": {
    "name": "search_tools", "description": "Find tools by what they return. Gives the five closest.",
    "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}}


def tokens(value):
    return len(value if isinstance(value, str) else json.dumps(value)) // 4


def all_loaded(size, calls, base=BASE):
    """Prompt tokens of `calls` model calls with `size` tools in each of them."""
    keys = [*catalog.TARGETS, *catalog.OTHER_NAMES][:size]
    return calls * (base + tokens([catalog.spec(k) for k in keys]))


def searched(calls, found=5, searches=1, base=BASE):
    """The same run with a search tool. Each search adds one call."""
    menu, total = tokens([SEARCH_TOOL]), 0
    five = tokens([catalog.spec(k) for k in list(catalog.TARGETS)[:found]])
    for call in range(calls + searches):
        total += base + menu + five * min(call, searches)
    return total


def skill_costs(folder):
    """(tokens of the menu and its tool, tokens of all bodies, mean tokens of one body)."""
    found = skills.read_skills(folder)
    bodies = [tokens(s.body) for s in found]
    return (tokens(skills.menu(found)) + tokens(skills.load_skill_tool(found).spec()),
            sum(bodies), sum(bodies) / len(bodies))


if __name__ == "__main__":
    print("prompt tokens of one run     all loaded     search first")
    for calls in (2, 5):
        for size in (5, 10, 20, 60):
            a, b = all_loaded(size, calls), searched(calls)
            print(f"{calls} calls, {size:>2} tools{a:>21,}{b:>17,}   {100 * (b - a) / a:+.0f}%")
    menu, everything, one = skill_costs(pathlib.Path(__file__).parent / "skills")
    print(f"\ntwo skills: menu and tool {menu}, all bodies {everything}, one body {one:.0f}")
