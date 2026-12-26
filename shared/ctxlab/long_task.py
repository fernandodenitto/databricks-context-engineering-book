"""A long task as steps that depend on each other, with its progress kept outside the context.

    plan = Plan(steps, path)
    for step in plan.ready(): ...
    plan.finish("offers", "S03 is chosen: 41.20 a unit, in time")

The file is the checkpoint: a new process, or a new agent, reads it and goes on.
"""

import json
import pathlib


class Plan:
    """`steps` maps a name to {"task": text, "needs": [names]}."""

    def __init__(self, steps, path):
        self.steps, self.path = steps, pathlib.Path(path)
        self.done = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.waves()                            # a circle fails here, not at night

    def ready(self):
        """Steps whose inputs exist. If there are several, they can run together."""
        return [name for name, step in self.steps.items() if name not in self.done
                and all(need in self.done for need in step["needs"])]

    def finish(self, name, result):
        """Record a result, and write the file before anything else happens."""
        self.done[name] = result
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.done, indent=1))
        temporary.replace(self.path)            # never a half-written file

    def context(self, name):
        """What the agent of one step gets: its task and the results it depends on."""
        step = self.steps[name]
        results = [f"{need}: {self.done[need]}" for need in step["needs"]]
        return "\n".join([*results, f"Your task: {step['task']}"])

    def waves(self):
        """The steps in the order they can run. Steps of one wave do not need each other."""
        waves, placed = [], set()
        while len(placed) < len(self.steps):
            wave = [n for n, s in self.steps.items()
                    if n not in placed and set(s["needs"]) <= placed]
            if not wave:
                left = sorted(set(self.steps) - placed)
                raise ValueError(f"These steps wait for each other or for nothing: {left}")
            waves.append(wave)
            placed |= set(wave)
        return waves
