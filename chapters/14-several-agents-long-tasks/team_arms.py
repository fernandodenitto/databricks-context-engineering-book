"""The arms of the experiment of Chapter 14. All of them start from the same first stage, word for word.

One agent does stage 1. Then the job is copied, and stage 2 is done
    one_agent   by the same agent, with its whole conversation
    task_only   by a new agent that gets the two task texts and nothing of the work
    summary     by a new agent that also gets a free summary written by the model
    notes       by a new agent that also gets notes under fixed headings, of the same length

Every agent has the same instructions, the same tool, the same records and the same limit of steps.
"""

from ctxlab import handoff

ARMS = {"dependent": ["one_agent", "task_only", "summary", "notes"],
        "separable": ["one_agent", "task_only"]}
WRITERS = {"summary": handoff.summary_request, "notes": handoff.notes_request}
WORDS = 100


def note_request(arm, first_messages, job, kind):
    """The call that writes the handoff of this arm, or None. The instructions are not part of the work."""
    if arm not in WRITERS:
        return None
    return WRITERS[arm](first_messages[1:], job["stage_2"][kind], WORDS)


def second_start(arm, first_messages, job, kind, note=None):
    """(history, question) of the agent that does stage 2."""
    task = job["stage_2"][kind]
    if arm == "one_agent":
        return first_messages[1:], task
    return [], handoff.task_message(job["stage_1"], task, note)
