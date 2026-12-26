"""The search results of an evaluation as a table, so that SQL can join them with what the catalog knows."""

COLUMNS = ("question_id STRING, stage STRING, rank INT, chunk_id STRING, was_sent BOOLEAN, "
           "was_quoted BOOLEAN, asked_on STRING")

WHAT_WAS_SHOWN = """
SELECT COALESCE(d.doc_id, 'not in the source') AS document,
       d.updated_date, d.superseded_on,
       COUNT(DISTINCT l.question_id) AS found_for,
       COUNT(DISTINCT CASE WHEN l.was_quoted THEN l.question_id END)
         AS quoted_for
FROM {log} l
LEFT JOIN {knowledge}.chunks c ON c.chunk_id = l.chunk_id
LEFT JOIN {knowledge}.documents d ON d.doc_id = c.doc_id
WHERE d.doc_id IS NULL OR d.superseded_on <= l.asked_on
GROUP BY d.doc_id, d.updated_date, d.superseded_on
ORDER BY found_for DESC"""

NEVER_FOUND = """
SELECT d.doc_id, d.title, d.doc_type
FROM {knowledge}.documents d
LEFT JOIN {knowledge}.chunks c ON c.doc_id = d.doc_id
LEFT JOIN {log} l ON l.chunk_id = c.chunk_id
GROUP BY d.doc_id, d.title, d.doc_type
HAVING COUNT(l.question_id) = 0
ORDER BY d.doc_id"""


def rows_of(evaluated, asked_on):
    """One row per question and rank, from the output of `faults.evaluate`."""
    return [(probe["question_id"], stage, rank, chunk_id, chunk_id in log["sent"],
             chunk_id == log["source"], asked_on)
            for probe, log, stage in evaluated
            for rank, chunk_id in enumerate(log["retrieved"], 1)]


def found_in_trace(trace):
    """The chunk ids of every search in an MLflow trace, by rank."""
    return [[_id_of(document) for document in span.outputs or []]
            for span in trace.search_spans(span_type="RETRIEVER")]


def _id_of(document):
    """MLflow gives a document back as an object or as a dictionary, depending on where it was read."""
    return document.get("id") if isinstance(document, dict) else document.id
