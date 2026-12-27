"""The calls to the Genie API that this chapter makes. `w` is a WorkspaceClient, or a fake one."""

import json
import time

BROKEN = {"EVALUATION_CANCELLED", "EVALUATION_TIMEOUT"}
FINISHED = {"DONE", *BROKEN}
CHAT = "GENIE_EVAL_EXECUTION_MODE_CHAT"


def text_of(value):
    """The text of an enum of the SDK, or None."""
    return getattr(value, "value", value)


def find_agent(w, title):
    """The id of our agent, or None. The list comes in pages."""
    token = None
    while True:
        page = w.genie.list_spaces(page_token=token)
        for space in page.spaces or []:
            if space.title == title:
                return space.space_id
        token = page.next_page_token
        if not token:
            return None


def save_agent(w, title, description, warehouse_id, serialized):
    """Create the agent, or replace the configuration of the one that exists."""
    agent = find_agent(w, title)
    if agent is None:
        return w.genie.create_space(
            warehouse_id=warehouse_id, serialized_space=serialized,
            title=title, description=description).space_id
    w.genie.update_space(agent, serialized_space=serialized,
                         warehouse_id=warehouse_id)
    return agent


def read_agent(w, agent):
    """The configuration as the platform stored it."""
    space = w.genie.get_space(agent, include_serialized_space=True)
    return json.loads(space.serialized_space)


def start_benchmark(w, agent, question_ids):
    """Ask each question once, in Chat mode. Returns the id of the run."""
    run = w.api_client.do(
        "POST", f"/api/2.0/genie/spaces/{agent}/eval-runs",
        body={"benchmark_question_ids": question_ids, "execution_mode": CHAT})
    return run["eval_run_id"]


def wait_for_benchmark(w, agent, run_id, wait=15, limit=3600):
    """The status of the run when it is over."""
    for _ in range(0, limit, wait):
        run = w.genie.genie_get_eval_run(agent, run_id)
        if text_of(run.eval_run_status) in FINISHED:
            return text_of(run.eval_run_status)
        time.sleep(wait)
    raise TimeoutError(f"run {run_id} takes over {limit} s")


def rows_of(details):
    """The rows that Genie's own execution of its query returned, or None. `details` is the reply of the
    REST API: it sends them as `data_typed_array`, a field that the SDK 0.180.0 does not know and drops."""
    for answer in details.get("actual_response") or []:
        result = (answer.get("sql_execution_result") or {}).get("result") or {}
        if answer.get("response_type") == "SQL" and "data_typed_array" in result:
            return [[cell.get("str") for cell in row["values"]] for row in result["data_typed_array"]]
    return None


def read_results(w, agent, run_id):
    """One dictionary per question: what Genie answered and how its judge rated it."""
    token, out = None, []
    while True:
        page = w.genie.genie_list_eval_results(agent, run_id, page_token=token)
        for result in page.eval_results or []:
            more = w.genie.genie_get_eval_result_details(agent, run_id, result.result_id)
            answers = more.actual_response or []
            query = next((a for a in answers if text_of(a.response_type) == "SQL"), None)
            plain = w.api_client.do(
                "GET", f"/api/2.0/genie/spaces/{agent}/eval-runs/{run_id}/results/{result.result_id}")
            out.append({
                "benchmark_id": result.benchmark_question_id, "status": text_of(result.status),
                "assessment": text_of(more.assessment),
                "reasons": ", ".join(text_of(r) for r in more.assessment_reasons or []),
                "sql": query and query.response, "rows": rows_of(plain),
                "text": next((a.response for a in answers if text_of(a.response_type) == "TEXT"), None)})
        token = page.next_page_token
        if not token:
            return out
