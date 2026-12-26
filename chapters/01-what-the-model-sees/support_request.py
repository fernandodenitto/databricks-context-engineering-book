"""One request of a support assistant, written by hand, to take apart in Chapter 1.

The order, the table comments and the policy text come from the data generator. The conversation, the
memory and the example were written for this file: no model produced them. The working agent, with
tools that run, comes in Chapter 2.

    python chapters/01-what-the-model-sees/support_request.py      prints the estimate, calls no model
"""

import json
import pathlib
import sys

ROOT = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "shared").is_dir())
sys.path[:0] = [str(ROOT / folder) for folder in ("shared", "datagen")]

import business_facts  # noqa: E402
import raw_tables  # noqa: E402
import shop  # noqa: E402
import texts  # noqa: E402

INSTRUCTIONS = """You help the support staff of Lakeshore Outfitters, a shop for outdoor gear in Denver.
- Answer from the documents and the tool results. If they do not hold the answer, say so.
- Name the document you used.
- Keep the answer under 80 words."""

EXAMPLE = """## Examples
Question: How long does a kayak take to arrive?
Answer: 7 to 10 business days, by freight (Shipping and Delivery Policy)."""

MEMORY = """## Memory
This colleague works at the phone desk and wants a sentence to read out to the customer."""

GREETING = "I have a customer on the line about order O001977."

QUESTION = """The tent arrived on 5 June and today is 20 June. They have used it on one trip. \
Can they return it, and what do they get back?"""


def tool(name, description, parameter, meaning):
    """One tool definition, in the form the API expects."""
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": {parameter: {"type": "string", "description": meaning}},
                       "required": [parameter]}}}


TOOLS = [
    tool("search_documents", "Search the shop's policies and gear guides: returns, shipping, warranty, "
         "rewards, tent care, kayak safety. Not for orders or sales figures.",
         "query", "What to look for, in plain words"),
    tool("run_sql", "Run one SELECT on the sales tables, for totals, counts and rankings.",
         "query", "A Databricks SQL SELECT statement"),
    tool("order_status", "The status, date and lines of ONE order.", "order_id", "O and six digits"),
    tool("customer_history", "All orders and refunds of ONE customer.", "customer_id", "C and five digits"),
]


def table_notes(names=("ord_hdr", "ord_ln", "rfd")):
    """The comments of the tables `run_sql` can read, as one element of the system message."""
    lines = ["## Tables"]
    for name in names:
        about, notes = business_facts.COMMENTS[name]
        lines.append(f"TABLE {name}  -- {about}")
        for column in raw_tables.SCHEMAS[name].split(", "):
            note = notes.get(column.split(" ")[0])
            lines.append(f"  {column}" + (f"  -- {note}" if note else ""))
    return "\n".join(lines)


def order_as_json(order_id):
    """What `order_status` would return for this order."""
    data = shop.generate_shop()
    order = next(o for o in data["orders"] if o["order_id"] == order_id)
    lines = [f"{line['quantity']} x {shop.NAME[line['product_id']]}, {line['line_amount']} dollars"
             for line in data["order_lines"] if line["order_id"] == order_id]
    return json.dumps({k: order[k] for k in ("order_id", "customer_id", "order_date", "status", "channel")}
                      | {"lines": lines}, default=str)


def chunks(*chunk_ids):
    """The text of these document chunks, as `search_documents` would return them."""
    text = {c["chunk_id"]: c["chunk_text"] for c in texts.chunk_rows()}
    return "\n\n".join(f"[{i}] {text[i]}" for i in chunk_ids)


def call(call_id, name, **arguments):
    """An assistant message that asks for one tool."""
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}]}


def messages():
    """The third request for one question: two tools have answered, now the model."""
    system = "\n\n".join([INSTRUCTIONS, EXAMPLE, MEMORY, table_notes()])
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": GREETING},
        {"role": "assistant", "content": "I can look at the order. What do they want to know?"},
        {"role": "user", "content": QUESTION},
        call("call_1", "order_status", order_id="O001977"),
        {"role": "tool", "tool_call_id": "call_1", "content": order_as_json("O001977")},
        call("call_2", "search_documents", query="return a used tent"),
        {"role": "tool", "tool_call_id": "call_2",
         "content": chunks("D01-04", "D01-01", "D01-03")},
    ]


if __name__ == "__main__":
    from ctxlab import anatomy

    print("An estimate: characters divided by four. No model was called.\n")
    print(anatomy.table(anatomy.estimate(messages(), TOOLS)))
    print("\nThe requests of this run:")
    for step, request in enumerate(anatomy.requests_of_run(messages()), 1):
        print(f"  {step}  about {sum(anatomy.estimate(request, TOOLS).values()):,} tokens")
