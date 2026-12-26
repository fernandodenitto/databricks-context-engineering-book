"""The questions of the chapter, asked of the saved answers."""

from statistics import mean

from ctxlab.labels import lost_and_gained
from ctxlab.measuring import share_interval

import triage_prompts

BASE = "hand"


def _share(rows):
    return round(100 * mean(bool(r["is_correct"]) for r in rows), 1) if rows else None


def _arms(rows):
    """{arm: rows}, the baseline first."""
    names = sorted({r["arm"] for r in rows}, key=lambda a: (a != BASE, a))
    return {a: [r for r in rows if r["arm"] == a] for a in names}


def broken(clear):
    """For each prompt: clear tickets lost and gained against `hand`, and the largest loss that still fits."""
    table = []
    for arm in [a for a in _arms(clear) if a != BASE]:
        lost, gained, shared = lost_and_gained(clear, BASE, arm)
        if shared:
            table.append({"arm": arm, "tickets": shared, "lost": lost, "gained": gained,
                          "highest": round(100 * share_interval(lost, shared)[2], 1)})
    return table


def price(rows):
    """For each prompt: quality on both kinds of ticket, tokens, and what the added tokens bought."""
    table, base = [], None
    for arm, members in _arms(rows).items():
        kinds = {kind: _share([r for r in members if r["kind"] == kind]) for kind in ("borderline", "clear")}
        if None in kinds.values():
            continue
        line = {"arm": arm, "right_borderline": kinds["borderline"], "right_clear": kinds["clear"],
                "prompt_tokens": round(mean(r["prompt_tokens"] for r in members)),
                "completion_tokens": round(mean(r["completion_tokens"] for r in members))}
        base = base or line
        line["extra_tokens"] = line["prompt_tokens"] - base["prompt_tokens"]
        line["points_gained"] = round(line["right_borderline"] - base["right_borderline"], 1)
        if line["extra_tokens"] > 0:
            line["points_per_100_tokens"] = round(100 * line["points_gained"] / line["extra_tokens"], 1)
        table.append(line)
    return table


def by_exposure(borderline, order):
    """Pairs of topics that a prompt's examples show, and pairs that they do not show, each against `hand`."""
    arms, table = _arms(borderline), []
    for arm, wanted in (("three_chosen", triage_prompts.THREE_CHOSEN), ("twelve", triage_prompts.TWELVE)):
        seen = [{order[p] for p in places} for places in wanted]
        for name, inside in (("shown", True), ("not shown", False)):
            a, b = ([r for r in arms.get(x, []) if (set(r["position"].split("+")) in seen) == inside] for x in (BASE, arm))
            if a and b:
                table.append({"arm": arm, "pairs": name, "tickets": len(b), "hand": _share(a), "right": _share(b)})
    return table


def advice(arms_table):
    """What `HYPOTHESIS.md` says to do after the pilot."""
    right = {(line["kind"], line["arm"]): line["accuracy"] for line in arms_table}
    if ("borderline", BASE) not in right or ("clear", BASE) not in right:
        return None
    if right["clear", BASE] < 90:
        return "hand is below 90% on clear tickets: the label descriptions are unclear. Repair them, pilot again."
    if right["borderline", BASE] > 80:
        return "hand is above 80% on borderline tickets: no room. Run the pilot with order = reversed."
    return "There is room. Run 05-optimize-prompt, then stage 'full'."
