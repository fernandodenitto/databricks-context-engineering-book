"""The cost and the reach of Experiment 7, computed before any call.

    python chapters/14-several-agents-long-tasks/ch14_design.py

The prompt sizes come from a stand-in for the model that reads what each arm still lacks and then answers
right. What a real model writes, and how many records it reads at a time, are assumptions.
"""

import json
import pathlib
import random
import sys
from statistics import mean

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / f) for f in ("shared", "datagen")] + [str(pathlib.Path(__file__).parent)]

import restock_jobs  # noqa: E402
import team_arms  # noqa: E402
from ctxlab import stats, text_experiment  # noqa: E402
from ctxlab.agent import Agent  # noqa: E402

PILOT_JOBS, FULL_JOBS = list(range(1, 5)), list(range(101, 131))        # different jobs, never mixed
TOKEN_BUDGET = 1_500_000
MAX_STEPS, MAX_TOKENS = 12, 4000
WRITES = {"request": 200, "answer": 900, "note": 600}     # assumed tokens per reply, reasoning included
CHARS = 3.2                                               # assumed characters per token: many ids and numbers


# ------------------------------------------------------------------------------------- cost
class PaperBuyer:
    """Asks for the records that are not in its context, then answers right. It costs nothing.

    `at_once` is how many records it reads per call. A handoff counts as holding all of stage 1."""

    name = "paper"

    def __init__(self, job, at_once=9, writes=WRITES):
        self.job, self.at_once, self.writes, self.requests = job, at_once, writes, 0

    def ask(self, messages, tools=None, **options):
        text = "\n".join(str(m["content"]) for m in messages)
        size = len(text) + sum(len(json.dumps(m["tool_calls"])) for m in messages if m.get("tool_calls"))
        self.prompt = round((size + len(json.dumps(tools or ""))) / CHARS)
        if tools is None:
            return self.reply("NOTE " + "word " * team_arms.WORDS, "note")
        task = messages[max(i for i, m in enumerate(messages) if m["role"] == "user")]["content"]
        kind = next((k for k, t in self.job["stage_2"].items() if t in task), None)
        order = self.job["orders"][kind or "dependent"]
        label, truth = order["label"], order["truth"]
        waves = [[f"offers {label}"] + ([f"warehouses {label}"] if kind else []),
                 [f"supplier {s['id']}" for s in order["sellers"]]]
        if "<handoff>" in task and kind == "dependent":
            waves = [[f"warehouses {label}"]]
        for wave in waves:
            missing = [n for n in wave if self.job["texts"][n] not in text]
            if missing:
                return self.reply("", "request", missing[:self.at_once])
        if kind is None:
            return self.reply(f"1 = {truth['supplier']}", "answer")
        return self.reply("\n".join(f"{i} = {truth[q]}" for i, q in enumerate(restock_jobs.QUESTIONS, 1)), "answer")

    def reply(self, text, what, names=None):
        self.requests += 1
        calls = [{"id": f"call_{self.requests}", "type": "function", "function": {
            "name": "read_records", "arguments": json.dumps({"names": names})}}] if names else []
        return {"text": text, "tool_calls": calls, "finish_reason": "tool_calls" if names else "stop", "seconds": 0.0,
                "prompt_tokens": self.prompt, "completion_tokens": self.writes[what], "attempts": 1}


def cost(number, level="standard", at_once=9):
    """{(kind, arm) or "stage 1": (tokens, steps)} of one job. A handoff is part of its arm."""
    job = restock_jobs.make_job(number, level)
    model = PaperBuyer(job, at_once)

    def used(history, question):
        r = Agent(model, restock_jobs.INSTRUCTIONS, job["tools"], 40).run(question, history)
        return r.prompt_tokens + r.completion_tokens, len(r.steps), r.messages

    *first, messages = used([], job["stage_1"])
    table = {"stage 1": tuple(first)}
    for kind, arms in team_arms.ARMS.items():
        for arm in arms:
            request, extra, note = team_arms.note_request(arm, messages, job, kind), 0, None
            if request:
                written = model.ask(request)
                extra, note = written["prompt_tokens"] + written["completion_tokens"], written["text"]
            tokens, steps, _ = used(*team_arms.second_start(arm, messages, job, kind, note))
            table[kind, arm] = tokens + extra, steps
    return table


def mean_cost(numbers, **options):
    """The same table, averaged over jobs."""
    tables = [cost(n, **options) for n in numbers]
    return {key: (round(mean(t[key][0] for t in tables)), round(mean(t[key][1] for t in tables), 1)) for key in tables[0]}


# ------------------------------------------------------------------------------------- reach
def simulated(rng, jobs, difference, changed, together, each=5):
    """(differences per question, job of each). A supplier chosen wrong moves all five questions at once.

    `changed`   share of questions with another result in the two arms
    `together`  how often the questions of one job move as a block"""
    def draw():
        u = rng.random()
        return 1 if u < (changed + difference) / 2 else -1 if u < changed else 0
    values, clusters = [], []
    for job in range(jobs):
        block = draw()
        for _ in range(each):
            values.append(block if rng.random() < together else draw())
            clusters.append(job)
    return values, clusters


def power(jobs, difference, changed, together, runs=600, seed=1):
    """Share of simulated runs in which the test finds the difference at 5%."""
    rng = random.Random(seed)
    return mean(text_experiment.sign_flip(*simulated(rng, jobs, difference, changed, together), draws=1000) <= 0.05
                for _ in range(runs))


def shown_close(jobs, changed, together, margin, runs=300, seed=1):
    """Share of simulated runs in which two equal arms get an interval inside the margin."""
    rng, inside = random.Random(seed), 0
    for _ in range(runs):
        values, clusters = simulated(rng, jobs, 0, changed, together)
        _, low, high = stats.cluster_bootstrap([0] * len(values), values, clusters, draws=500)
        inside += -margin < low and high < margin
    return inside / runs


if __name__ == "__main__":
    batch, single = mean_cost(FULL_JOBS), mean_cost(FULL_JOBS, at_once=1)
    harder = mean_cost(PILOT_JOBS, level="harder")
    print(f"{'tokens per job':<24}{'steps':>6}{'tokens':>9}{'pilot':>10}{'full':>10}{'steps, 1 at once':>18}{'tokens':>9}")
    for key, (tokens, steps) in batch.items():
        print(f"{' '.join(key) if isinstance(key, tuple) else key:<24}{steps:>6}{tokens:>9,}"
              f"{tokens * len(PILOT_JOBS):>10,}{tokens * len(FULL_JOBS):>10,}{single[key][1]:>18}{single[key][0]:>9,}")
    for label, table in (("all", batch), ("all, 1 at once", single)):
        job = sum(t for t, _ in table.values())
        print(f"{label:<24}{'':>6}{job:>9,}{job * len(PILOT_JOBS):>10,}{job * len(FULL_JOBS):>10,}   together "
              f"{job * (len(PILOT_JOBS) + len(FULL_JOBS)):,} of {TOKEN_BUDGET:,}")
    print(f"a second pilot at level 'harder': {sum(t for t, _ in harder.values()) * len(PILOT_JOBS):,}")
    print("\nchance to find a difference, 5 questions per job, test at 5%")
    for jobs in (len(FULL_JOBS),):
        for changed, together in ((0.3, 0.3), (0.4, 0.6), (0.4, 1.0)):
            print(f"{jobs} jobs, {changed:.0%} change, together {together:.0%}: " + "   ".join(
                f"{100 * d:.0f}: {power(jobs, d, changed, together):.0%}" for d in (0.10, 0.15, 0.20, 0.25, 0.30))
                + f"   equal arms shown close: {shown_close(jobs, changed / 2, together, 0.20):.0%}")
