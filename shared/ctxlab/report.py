"""Turn saved answers into the two tables of a paired experiment."""

import csv
from statistics import mean, median

from . import stats


def _group(rows, *keys):
    groups = {}
    for row in rows:
        groups.setdefault(tuple(row[k] for k in keys), []).append(row)
    return groups


def _share(rows, key):
    """Percentage of rows where `key` is true, or None if there are no rows."""
    return round(100 * mean(bool(r[key]) for r in rows), 1) if rows else None


def per_arm(rows):
    """One line per model and arm. Percentages are over answers, except `always_right`."""
    table = []
    for (model, arm), group in sorted(_group(rows, "model", "arm").items()):
        by_question = _group(group, "question_id").values()
        answerable = [r for r in group if r["difficulty"] != "unanswerable"]
        impossible = [r for r in group if r["difficulty"] == "unanswerable"]
        table.append({
            "model": model, "arm": arm, "questions": len(by_question), "answers": len(group),
            "accuracy": _share(group, "is_correct"),
            "always_right": round(100 * mean(all(r["is_correct"] for r in q) for q in by_question), 1),
            "accuracy_answerable": _share(answerable, "is_correct"),
            "honest_refusals": _share(impossible, "refused"),
            "needless_refusals": _share(answerable, "refused"),
            "decoy_used": _share(answerable, "used_decoy"),
            "sql_failed": _share(group, "failed"),
            "prompt_tokens": round(mean(r["prompt_tokens"] for r in group)),
            "completion_tokens": round(mean(r["completion_tokens"] for r in group)),
            "median_seconds": round(median(r["seconds"] for r in group), 2)})
    return table


def majority(rows):
    """{(model, arm): {question_id: True if more than half of its repetitions are right}}."""
    out = {}
    for (model, arm, question), group in _group(rows, "model", "arm", "question_id").items():
        out.setdefault((model, arm), {})[question] = mean(r["is_correct"] for r in group) > 0.5
    return out


def per_pair(rows, contrasts):
    """One line per model and contrast (A, B): how many questions change, and which way."""
    template = {r["question_id"]: r["template_id"] for r in rows}
    verdicts, table = majority(rows), []
    for model in sorted({r["model"] for r in rows}):
        for a, b in contrasts:
            first, second = verdicts.get((model, a), {}), verdicts.get((model, b), {})
            shared = sorted(set(first) & set(second))
            if not shared:
                continue
            x, y = [first[q] for q in shared], [second[q] for q in shared]
            only_a, only_b = stats.discordant(x, y)
            clusters = [template[q] for q in shared]
            diff, low, high = stats.cluster_bootstrap(x, y, clusters)
            changed = (only_a + only_b) / len(shared)
            effect = stats.design_effect(x, y, clusters)
            line = {"model": model, "A": a, "B": b, "questions": len(shared), "only_A": only_a,
                    "only_B": only_b, "difference": round(100 * diff, 1), "low": round(100 * low, 1),
                    "high": round(100 * high, 1), "p": round(stats.mcnemar_exact(only_a, only_b), 4),
                    "changed": round(100 * changed, 1), "design_effect": round(effect, 2)}
            for points in (10, 15):
                line[f"need_{points}"] = stats.pairs_needed(changed, points / 100)
            table.append(line)
    return table


def as_text(table, columns=None):
    """A list of dictionaries as lines of text, for a place without `display`."""
    if not table:
        return "(nothing yet)"
    names = columns or list(table[0])
    cells = [names] + [[str(row[n]).removeprefix("system.ai.")[:14] for n in names] for row in table]
    widths = [max(len(line[i]) for line in cells) for i in range(len(names))]
    return "\n".join("  ".join(c.ljust(w) for c, w in zip(line, widths)).rstrip() for line in cells)


def read_csv(path):
    """Answers exported to a CSV file, with the types the functions above expect."""
    flags, whole = ("is_correct", "refused", "used_decoy"), ("repetition", "prompt_tokens", "completion_tokens")
    with open(path, newline="", encoding="utf-8") as f:
        return prepare([{**r, **{k: r[k] == "true" for k in flags}, **{k: int(r[k]) for k in whole},
                         "seconds": float(r["seconds"])} for r in csv.DictReader(f)])


def prepare(rows):
    """Rows of the answers table as dictionaries, with `failed` for SQL that did not run."""
    dicts = [r if isinstance(r, dict) else r.asDict() for r in rows]
    return [{**r, "failed": r["status"] in ("failed", "blocked")} for r in dicts]
