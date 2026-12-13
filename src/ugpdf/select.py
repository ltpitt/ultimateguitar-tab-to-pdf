"""Select the best tab version from search results."""

from __future__ import annotations

import re

from .search import TabResult

# Words that describe the kind of tab rather than the song being searched.
_FILLER = {
    "a", "an", "acoustic", "bass", "by", "chord", "chords", "guitar", "live",
    "official", "solo", "song", "tab", "tabs", "the", "ukulele", "ver", "version",
}


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def pick_best(results: list[TabResult], query: str = "") -> TabResult | None:
    """
    Pick the best tab version from search results.

    Strategy:
        1. Exclude official/verified tabs (they're pay-to-view)
        2. Prefer tabs whose artist and title match the query best
           (otherwise a popular song by the same artist can win)
        3. Honor a tab type mentioned in the query (e.g. "chords")
        4. Among equal matches, prefer highest vote count, then rating

    Returns:
        The best TabResult, or None if no suitable version found.
    """
    # Filter out official tabs
    candidates = [r for r in results if not r.is_official]

    if not candidates:
        return None

    asked = _tokens(query)
    wanted = asked - _FILLER
    wanted_types = {kind for word, kind in
                    (("chord", "chords"), ("chords", "chords"), ("bass", "bass"), ("ukulele", "ukulele"))
                    if word in asked}

    def score(result: TabResult) -> tuple[int, int, int, float]:
        matched = len(wanted & _tokens(f"{result.artist} {result.title}"))
        type_match = 1 if any(kind in result.type.lower() for kind in wanted_types) else 0
        return (matched, type_match, result.votes, result.rating)

    return max(candidates, key=score)
