"""Orders a United States batch by real size (R3): the IRS index holds no revenue, so the candidates' revenue is asked of ProPublica, a few calls at a time, and the biggest come first. A number ProPublica cannot size goes last."""

import time
from concurrent.futures import ThreadPoolExecutor

WORKERS = 4  # polite: a handful of calls at once, never a burst
RETRIES = 2


def revenues(numbers, lookup, workers=WORKERS):
    """{EIN: revenue or None} for every number; `lookup(ein)` is `sources.propublica` (a dict with "revenue", {} or None)."""

    def one(ein):
        found = lookup(ein)
        for _ in range(RETRIES):
            if found is not None:
                break
            time.sleep(1.0)  # ProPublica did not answer: once more, slowly
            found = lookup(ein)
        value = (found or {}).get("revenue")
        return ein, int(value) if isinstance(value, (int, float)) and value > 0 else None

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(one, numbers))


def by_size(candidates, lookup, report=None):
    """The candidate numbers, biggest revenue first; ties and unknown sizes keep the order given (newest filing first). `report(unsized)` is told how many have no size."""
    size = revenues(candidates, lookup)
    if report:
        report(sum(v is None for v in size.values()))
    position = {ein: i for i, ein in enumerate(candidates)}
    return sorted(candidates, key=lambda ein: (size[ein] is None, -(size[ein] or 0), position[ein]))
