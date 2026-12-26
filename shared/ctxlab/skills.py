"""Skills for the agent: a menu that is always in the context, and a tool that loads one skill.

    skills = read_skills("chapters/11-tools-mcp-and-skills/skills")
    agent = Agent(model, instructions + menu(skills), [*tools, load_skill_tool(skills)])

A skill is a folder with a SKILL.md: front matter with a name and a description, then the instructions.
Only `key: value` lines on one line are read from the front matter; that is all these skills use.
"""

import pathlib
import re
from dataclasses import dataclass

from .agent import Tool, ToolError


@dataclass
class Skill:
    name: str
    description: str
    body: str


def read_skill(path):
    """One SKILL.md, checked against the limits of the public format."""
    text = pathlib.Path(path).read_text(encoding="utf-8")
    match = re.fullmatch(r"---\n(.*?)\n---\n(.*)", text, re.DOTALL)
    if not match:
        raise ValueError(f"{path} has no front matter")
    fields = dict(line.split(": ", 1) for line in match[1].splitlines() if ": " in line)
    skill = Skill(fields.get("name", ""), fields.get("description", "").strip(), match[2].strip())
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", skill.name) or len(skill.name) > 64:
        raise ValueError(f"{path}: {skill.name!r} is not a valid skill name")
    if not 1 <= len(skill.description) <= 1024:
        raise ValueError(f"{path}: the description needs 1 to 1024 characters")
    return skill


def read_skills(folder):
    """All skills below a folder, by name."""
    return [read_skill(p) for p in sorted(pathlib.Path(folder).glob("*/SKILL.md"))]


def menu(skills):
    """Stage one: the lines that every request carries."""
    return "\n".join([
        "## Skills",
        "Before a task that one of these covers, call load_skill with its name.",
        *(f"- {s.name}: {s.description}" for s in skills)])


def load_skill_tool(skills):
    """Stage two: the tool that returns the instructions of one skill."""
    by_name = {s.name: s for s in skills}

    def load_skill(name):
        if name not in by_name:
            raise ToolError(f"There is no skill {name[:64]!r}. "
                            f"The skills are {', '.join(by_name)}.")
        return by_name[name].body

    return Tool(
        "load_skill", "Load the full instructions of one skill from the list.",
        {"type": "object", "required": ["name"],
         "properties": {"name": {"type": "string", "enum": list(by_name)}}},
        load_skill)
