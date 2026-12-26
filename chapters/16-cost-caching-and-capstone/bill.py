"""What a request costs, from its token counts and a dated price list.

Prices are dollars per million tokens, from the pay-per-token pages of Databricks on 26 December 2026: DBU times $0.07, the
rate shown there for AWS US East. The page for Claude and other proprietary models gives DBU only, and no dollars per DBU.
Prices change. Read them again and change this table before you use a number from it.
`cached` is None where the page lists no price for reading the cache: such a token is then counted at the full price.
"""

PRICES = {                                      # input, cached input, output
    "system.ai.gpt-oss-120b": (0.15, None, 0.60),
    "system.ai.qwen3-next-80b-a3b-instruct": (0.15, None, 1.20),
    "system.ai.qwen35-122b-a10b": (0.22, None, 2.20),
}


def dollars(prompt_tokens, completion_tokens, cached_tokens, price):
    """One request, or a sum of requests. Cached tokens are part of the
    prompt, reasoning is part of the output."""
    fresh, cached, output = price
    reused = 0 if cached is None else cached_tokens or 0
    return ((prompt_tokens - reused) * fresh + reused * (cached or 0)
            + completion_tokens * output) / 1_000_000


def of_row(row, price):
    """The same for a saved answer."""
    return dollars(row["prompt_tokens"], row["completion_tokens"], row["cached_tokens"], price)


def per_right_answer(rows, price):
    """All dollars, wrong answers included, divided by the right answers.
    None without a right answer."""
    right = sum(r["is_correct"] for r in rows)
    return sum(of_row(r, price) for r in rows) / right if right else None


def pays_from(before, after, written, price, in_place=True, write_price=None):
    """From which request on does a compaction save money? None if never.

    The history shrinks from `before` to `after` tokens, and the summary has
    `written` tokens. `in_place`: the request for the summary goes at the end
    of the conversation, so it reads the history from the cache."""
    fresh, cached, output = price
    cached = fresh if cached is None else cached
    saved = (before - after) * cached               # by every later request
    once = (before * (cached if in_place else fresh) + written * output
            + after * ((write_price or fresh) - cached))
    return int(once // saved) + 1 if saved > 0 else None


if __name__ == "__main__":                      # the output of Listing 16.5: 60,000 tokens become 3,000, 2,000 are written
    LISTED = {                                  # DBU per million tokens on 26 December 2026: input, cached, output, write
        "GPT-OSS-120B": (2.143, None, 8.571, None), "GLM-5.3 Flash": (2.143, 0.429, 7.143, None),
        "DeepSeek V4.1 Flash": (3.571, 0.071, 14.286, None), "Claude Fable 5.2": (114.286, 2.857, 571.429, 142.857)}
    print(f"{'pays from request':22}{'new prompt':>12}{'in place':>10}")
    for name, (fresh, cached, output, write) in LISTED.items():
        new, placed = (pays_from(60_000, 3_000, 2_000, (fresh, cached, output), p, write) for p in (False, True))
        print(f"{name:22}{new:12}{placed:10}")
