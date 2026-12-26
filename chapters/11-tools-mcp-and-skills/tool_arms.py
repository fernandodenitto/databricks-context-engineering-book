"""The arms of Experiment 4: which tools a request sees, under which names and texts."""

import hashlib

import tool_catalog as catalog

INSTRUCTIONS = """You assist customers and staff of Lakeshore Outfitters, a gear shop.
Use the tools for every fact. Call the one tool that returns what the request asks for."""

# arm: (tools in the list, names, texts). "found": the five that a search returns.
ARMS = {
    "clear_5": (5, "distinct", "clear"),
    "clear_20": (20, "distinct", "clear"),
    "clear_60": (60, "distinct", "clear"),
    "overlap_5": (5, "similar", "overlapping"),
    "overlap_20": (20, "similar", "overlapping"),
    "names_20": (20, "similar", "clear"),            # only the names are alike
    "texts_20": (20, "distinct", "overlapping"),     # only the texts overlap
    "few_clear": ("found", "distinct", "clear"),
    "few_overlap": ("found", "similar", "overlapping"),
}
SMALLER = {"clear_30": (30, "distinct", "clear")}    # if 60 tools are refused
PILOT_ARMS = ["clear_5", "clear_20", "clear_60", "overlap_20", "few_clear"]
SHOWN = 5                                            # length of a list from a search


def draw(*parts):
    """A number that depends only on the words given: the same on every computer."""
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def keys_for(request, size):
    """The tools of a list with 5, 20, 30 or 60 entries. The siblings of the right tool are always in."""
    if size == 5:
        other = min(catalog.OTHER_NAMES, key=lambda k: draw("one", request["question_id"], k))
        return catalog.FAMILIES[request["family"]] + [other]
    keys = list(catalog.TARGETS)
    if size == 30:
        keys += [next(iter(tools)) for tools in catalog.OTHERS.values()]
    return keys + (catalog.OTHER_NAMES if size == 60 else [])


def shuffled(request, keys):
    """An order per request. Two tools keep their order in every arm that has both."""
    return sorted(keys, key=lambda k: draw("order", request["question_id"], k))


def searchable(key, names, texts):
    """The text of a tool that the search embeds."""
    function = catalog.spec(key, names, texts)["function"]
    return f"{function['name'].replace('_', ' ')}: {function['description']}"


def make_task(request, found=None, arms=None):
    """One request with its list of tools for every arm.

    `found` is {(names, texts): keys}, what the search returned. Without it, the search arms are left out."""
    lists = {}
    for arm, (size, names, texts) in {**ARMS, **SMALLER}.items():
        if (arms and arm not in arms) or (size == "found" and not found):
            continue
        keys = found[names, texts] if size == "found" else keys_for(request, size)
        lists[arm] = {
            "tools": [catalog.spec(k, names, texts) for k in shuffled(request, keys)],
            "right": catalog.name_of(request["key"], names),
            "siblings": [catalog.name_of(k, names) for k in catalog.FAMILIES[request["family"]]
                         if k != request["key"]]}
    return {"question_id": request["question_id"], "task_id": request["key"], "family": request["family"],
            "argument": request["argument"], "arms": lists,
            "messages": [{"role": "system", "content": INSTRUCTIONS},
                         {"role": "user", "content": request["text"]}]}


def search(vectors, hash_of, request, names, texts, k=SHOWN):
    """The `k` tools of all sixty whose vector is closest to the request."""
    query = vectors[hash_of(request["text"])]

    def closeness(key):
        return sum(a * b for a, b in zip(query, vectors[hash_of(searchable(key, names, texts))]))

    return sorted([*catalog.TARGETS, *catalog.OTHER_NAMES], key=closeness, reverse=True)[:k]
