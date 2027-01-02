"""The fiddler is called Fitch Larkin. In the second scene the reeve spoke of “a Fenn Larkin”, and from then on everybody looked for
somebody who isn't in the adventure. And what the book tells the storyteller about the hero isn't for the hero's ears."""

from __future__ import annotations

from collections.abc import Sequence
import re

from dndllm26.game.text import _SENTENCE

_TITLES = frozenset(
    "mister mistress master miss missus lady lord dame sir captain corporal sergeant constable doctor father mother sister brother brothers sisters old young big little widow goodwife reeve vicar abbot queen king prince duke baron count "
    "clerk judge magistrate legate provost aunt uncle granny nan the and but for with when then her his their".split()
)


def right_names(text: str, people: Sequence[str], known: str = "") -> str:
    """Somebody with the surname of one of the adventure's people, and a first name that begins like theirs, is them."""
    whole = [one.split() for one in people if len(one.split()) >= 2]
    surnames = [one[-1] for one in whole]
    for names in whole:
        first, last = next((one for one in names if one.casefold() not in _TITLES), names[0]), names[-1]  # fmt: skip
        if surnames.count(last) != 1 or first == last:
            continue
        for found in set(re.findall(rf"\b([A-Z][a-z’']+) {re.escape(last)}\b", text)):
            if (
                found == first or found[0] != first[0] or found.casefold() in _TITLES
                or any(found in one for one in whole) or f"{found} {last}" in known
            ):  # fmt: skip
                continue
            text = re.sub(rf"\b{re.escape(found)}\b", first, text)
    return text


def _plain(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold().replace("’", "").replace("'", "")))


def not_from_the_guide(told: str, guide: Sequence[str]) -> str:
    """“Bettany will take the hero to the Sinking Place at first light.” That's a note to the storyteller, and it was told like a story."""
    notes = {_plain(one) for line in guide for one in _SENTENCE.split(line) if len(one.split()) >= 5}  # fmt: skip
    if not notes:
        return told
    kept = [
        " ".join(one for one in _SENTENCE.split(paragraph) if _plain(one) not in notes)
        for paragraph in told.split("\n")
    ]
    left = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return left if len(left.split()) >= 15 else told
