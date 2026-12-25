"""Compare the rows a model's query returned with the truth.

The rules, in words:
- the number of rows must be the same;
- extra columns are fine, in any order: "customer and amount" is right when the truth is the customer;
- numbers may differ by half of the last decimal asked for;
- text is compared without upper and lower case;
- a channel code (`W`) counts as its word (`web`), because the question does not say which to return.
"""

from datetime import date, datetime
from decimal import Decimal
from itertools import permutations

SAME_WORD = {"w": "web", "s": "store", "p": "phone"}


def normal(value):
    """A cell in a form that can be compared: a float, or lower-case text."""
    if isinstance(value, (int, float, Decimal)):
        return float(value)
    if isinstance(value, datetime) and not (value.hour or value.minute or value.second):
        value = value.date()
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    text = str(value).strip().lower()
    try:
        return float(text)
    except ValueError:
        return SAME_WORD.get(text, text)


def same_cell(truth, value, decimals):
    """Equal text, or numbers no further apart than the rounding allows."""
    if truth is None or value is None:
        return truth is value
    a, b = normal(truth), normal(value)
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= 0.5 * 10 ** -decimals + 1e-6
    return a == b


def _same_rows(truth, rows, decimals, ordered):
    """Row by row in order, or each truth row matched with a different result row."""
    def same(t, r):
        return all(same_cell(a, b, decimals) for a, b in zip(t, r))
    if ordered:
        return all(same(t, r) for t, r in zip(truth, rows))
    left = list(rows)
    for t in truth:
        found = next((r for r in left if same(t, r)), None)
        if found is None:
            return False
        left.remove(found)
    return True


def is_correct(truth, rows, decimals=2, ordered=False):
    """True if some choice of the result's columns gives exactly the truth."""
    if not truth or len(truth) != len(rows):
        return False
    wide, need = len(rows[0]), len(truth[0])
    if wide < need or wide > 8:
        return False
    return any(_same_rows(truth, [tuple(r[i] for i in pick) for r in rows], decimals, ordered)
               for pick in permutations(range(wide), need))
