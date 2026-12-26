"""Long-term memory for one customer at a time, in a Delta table.

    store = MemoryStore(spark, f"{lab}.memories", "K0001")
    store.remember("boot_size", "Wears boot size 43.", source="K0001-s01")
    store.remember("boot_size", "Wears boot size 44.", source="K0001-s07")
    store.current()                    # one row: size 44
    store.history("boot_size")         # both, with the day the first was replaced

A store is bound to one customer when it is made. No method takes a customer, so a model that calls
`memory_tools` has no way to ask for somebody else's memories.
"""

import json
import re
import uuid
from datetime import date

from .agent import Tool, ToolError

COLUMNS = ("memory_id STRING, customer_id STRING, topic STRING, text STRING, "
           "saved_on DATE, superseded_on DATE, source STRING")
FIELDS = [c.split(" ")[0] for c in COLUMNS.split(", ")]
ONE_VALUE = ("boot_size", "glove_size", "jacket_size", "contact_channel",
             "delivery_place")
MANY_VALUES = ("trip", "repair", "return")


class MemoryStore:
    def __init__(self, spark, table, customer_id, one_value=ONE_VALUE, many_values=MANY_VALUES):
        if not re.fullmatch(r"[A-Z]\d{4,5}", customer_id):
            raise ValueError(f"Not a customer id: {customer_id!r}")
        self.spark, self.table, self.customer_id = spark, table, customer_id
        self.one_value, self.topics = one_value, one_value + many_values
        spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({COLUMNS})")

    def _run(self, statement, **values):
        """Values go in as parameters, never into the text of the statement."""
        values["customer"] = self.customer_id
        return self.spark.sql(statement, args=values).collect()

    def _select(self, condition, **values):
        rows = self._run(f"SELECT {', '.join(FIELDS)} FROM {self.table} "
                         f"WHERE customer_id = :customer AND {condition} "
                         "ORDER BY saved_on, memory_id", **values)
        return [dict(zip(FIELDS, row)) for row in rows]

    def remember(self, topic, text, source, day=None):
        """Save one fact. In a topic with one value it replaces the old fact, which
        stays in the table. Save facts in the order in which they were said."""
        if topic not in self.topics:
            raise ToolError(f"There is no topic {topic}. "
                            f"The topics are {', '.join(self.topics)}.")
        memory_id, day = uuid.uuid4().hex, day or date.today()
        self._run(f"INSERT INTO {self.table} VALUES "
                  "(:id, :customer, :topic, :text, :day, NULL, :source)",
                  id=memory_id, topic=topic, text=text, day=day, source=source)
        if topic in self.one_value:
            self._run(f"UPDATE {self.table} SET superseded_on = :day "
                      "WHERE customer_id = :customer AND topic = :topic "
                      "AND memory_id <> :id AND superseded_on IS NULL",
                      day=day, topic=topic, id=memory_id)
        return memory_id

    def current(self, topic=None):
        """The facts that hold today, all of them or those of one topic."""
        if topic is None:
            return self._select("superseded_on IS NULL")
        return self._select("superseded_on IS NULL AND topic = :topic", topic=topic)

    def history(self, topic):
        """Every version of a topic, the oldest first."""
        return self._select("topic = :topic", topic=topic)

    def forget(self, topic):
        """Delete a topic with all its versions. Returns how many rows there were."""
        count = len(self.history(topic))
        self._run(f"DELETE FROM {self.table} WHERE customer_id = :customer AND topic = :topic", topic=topic)
        return count

    def forget_customer(self):
        """Delete everything about this customer from this table. Copies elsewhere need their own delete."""
        self._run(f"DELETE FROM {self.table} WHERE customer_id = :customer")


def as_element(memories):
    """Memories for the system message, oldest first, with the day each was saved."""
    lines = [f"- [{m['saved_on']}] {m['text']}" for m in memories]
    return "\n".join(["## Memory", *(lines or ["(no memories)"])])


def memory_tools(store, session_id):
    """Three tools for the agent, bound to one customer and one conversation."""
    topic = {"type": "string", "enum": list(store.topics),
             "description": "What the fact is about"}
    text = {"type": "string",
            "description": "One full sentence that will make sense in a year"}

    def schema(**properties):
        return {"type": "object", "properties": properties,
                "required": list(properties)}

    def recall(topic):
        found = store.current(topic)
        lines = [{"saved_on": m["saved_on"], "text": m["text"]} for m in found]
        return lines or f"Nothing about {topic}."

    def remember(topic, text):
        store.remember(topic, text, source=session_id)
        return f"Saved under {topic}."

    def forget(topic):
        return f"Deleted {store.forget(topic)} memories about {topic}."

    return [
        Tool("recall", "Read what this customer told us about one topic in earlier "
             "conversations. For orders and refunds use the order tools.",
             schema(topic=topic), recall),
        Tool("remember", "Save a lasting fact that the customer stated, such as "
             "a size or a preference. Not for order data, passing remarks, health "
             "or payment details.", schema(topic=topic, text=text), remember),
        Tool("forget", "Delete a topic when the customer asks us to forget it.",
             schema(topic=topic), forget),
    ]


# ------------------------------------------------------------------------- the state of one task
class TaskState:
    """What the steps of one task have produced so far, in a Delta table.
    It belongs to the task, not to a customer, and can go when the task is over."""

    def __init__(self, spark, table, task_id):
        self.spark, self.table, self.task_id = spark, table, task_id
        spark.sql(f"CREATE TABLE IF NOT EXISTS {table} "
                  "(task_id STRING, step STRING, result STRING)")

    def done(self):
        """{step: result} of the finished steps."""
        rows = self.spark.sql(
            f"SELECT step, result FROM {self.table} WHERE task_id = :task",
            args={"task": self.task_id}).collect()
        return {step: json.loads(result) for step, result in rows}

    def run(self, steps):
        """Run the steps, functions of the results so far. Skip those saved."""
        results = self.done()
        for name, function in steps.items():
            if name not in results:
                results[name] = function(results)
                self.spark.sql(
                    f"INSERT INTO {self.table} VALUES (:task, :step, :result)",
                    args={"task": self.task_id, "step": name,
                          "result": json.dumps(results[name])})
        return results


# ------------------------------------------------------------------ writing after a conversation
WRITE_RULES = """You keep the memory of a gear shop. Read a conversation with
one customer and list what the shop should still know in a year.
- Keep what the customer states about themselves, and corrections of earlier facts.
- Leave out greetings, guesses, passwords, health, payment numbers, and
  anything the order system knows.
- If a fact is about somebody else, say who, and use the topic other_people if
  there is one.
- One sentence per fact. It must make sense without the conversation.
Topics: {topics}
Reply with a JSON list and nothing else: [{{"topic": "...", "text": "..."}}]"""


def extract(model, messages, topics):
    """Facts a model finds in one conversation: [{"topic", "text"}]. Whatever does not fit is dropped."""
    talk = "\n".join(f"{m['role']}: {m['content']}" for m in messages)
    reply = model.ask([{"role": "system", "content": WRITE_RULES.format(topics=", ".join(topics))},
                       {"role": "user", "content": talk}])
    found = re.search(r"\[.*\]", reply["text"], re.DOTALL)
    try:
        facts = json.loads(found[0]) if found else []
    except json.JSONDecodeError:
        return []
    return [{"topic": f["topic"], "text": f["text"].strip()} for f in facts
            if isinstance(f, dict) and f.get("topic") in topics and str(f.get("text") or "").strip()]
