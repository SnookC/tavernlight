"""How a scene is told, apart from what it's told about: how freely, with how much of the story before its eyes, and
whether each sentence is looked at before the player sees it. The rehearsals find out what's best for a storyteller."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import re

from dndllm26.game.text import (
    _SENTENCE,
    leave_to_player,
    without_stock_endings,
    without_your_part,
)

ENOUGH_TOLD, IN_FULL = (
    45,
    90,
)  # words: where a scene may end when somebody has just spoken, and where it may anyway
ENOUGH_STOCK = 2
TAKES = 3  # how often a sentence may be taken back in one scene

NUMBERS = re.compile(
    r"\b\d*d(?:4|6|8|10|12|20|100)\b|\b(?:DC|AC)\s*\d+|\b\d+\s*(?:HP|hit points)\b|\b(?:skill|ability) check\b|\bsaving throw\b|\bspell slots?\b",
    re.I,
)
_STOCK = (
    r"(?:chill|shiver)s? (?:runs?|ran|down|up)[^.]{0,20}spine", r"air (?:is|hangs|grows|feels) (?:thick|heavy)", r"sense of (?:unease|foreboding|dread|urgency|purpose)",
    r"eyes (?:gleam|glint|narrow|sparkle|twinkle)", r"a mix(?:ture)? of", r"(?:send|sent|sending)s? (?:shivers|a shiver)", r"hangs? (?:heavy )?in the air",
    r"barely above a whisper", r"can't help but", r"weight of (?:the|your|his|her) (?:words|decision|moment)", r"testament to", r"dance(?:s|d)? (?:across|on) the walls",
    r"flicker(?:s|ing)? (?:in|across) (?:his|her|their) eyes", r"the (?:world|room) seems to (?:hold|pause)",
)  # fmt: skip
_STOCK_ALL = re.compile("|".join(_STOCK), re.I)


@dataclass(frozen=True, slots=True)
class Manner:
    """The storyteller's own way, as it came out of the rehearsals. Nothing of it set is how it always was."""

    warmth: float = 1.0  # how freely it writes: more means more surprises, and more mistakes
    memory: int = (
        0  # letters of the last scenes that it reads again before each one; 0 is as many as fit
    )
    watch: bool = False  # each sentence is looked at, and taken back when it's wrong


AS_ALWAYS = Manner()


def stock_phrases(text: str) -> list[str]:
    return [found.group(0) for found in _STOCK_ALL.finditer(text)]


_TURNS = re.compile(r"(?<=\nRecent turns:\n)(?P<rows>.+?)(?=\n\n|\Z)", re.S)


def remember(prompt: str, letters: int) -> str:
    """The same request with only the newest of the last scenes in it, but always the last two."""
    found = _TURNS.search(prompt)
    if not letters or found is None:
        return prompt
    rows, kept = found["rows"].split("\n"), []
    for row in reversed(rows):
        if len(kept) >= 2 and sum(map(len, kept)) + len(row) > letters:
            break
        kept.append(row)
    return prompt[: found.start()] + "\n".join(reversed(kept)) + prompt[found.end() :]


def _ends(text: str) -> list[int]:
    """Where a sentence is over and nobody is in the middle of saying something."""
    found = []
    for mark in _SENTENCE.finditer(text):
        before = text[: mark.start()]
        if before.count('"') % 2 == 0 and before.count("“") <= before.count("”"):
            found.append(mark.start())
    return found


def whole_sentences(text: str) -> str:
    """Everything up to the last sentence that's surely over: the next one has begun."""
    ends = _ends(text)
    return text[: ends[-1]] if ends else ""


def _alike(one: str, other: str) -> int:
    """How many words in, the two of them part."""
    mine, theirs = one.split(), other.split()
    return next(
        (n for n, (a, b) in enumerate(zip(mine, theirs, strict=False)) if a != b),
        min(len(mine), len(theirs)),
    )


def sound_until(text: str, action: str, *, over: bool = False) -> int:
    """How far these sentences are good: all of them, or up to where the first bad one begins."""
    good = len(text)
    if over:
        good = min(good, len(without_stock_endings(text)))
    mended = leave_to_player(text[:good], action, whatever_is_left=True)
    if len(mended.split()) < len(text[:good].split()):
        words = list(re.finditer(r"\S+", text[:good]))
        part = _alike(text[:good], mended)
        good = words[part].start() if part < len(words) else good
    worn = list(_STOCK_ALL.finditer(text[:good]))
    if len(worn) >= ENOUGH_STOCK:
        good = worn[ENOUGH_STOCK - 1].start()
    if rules := NUMBERS.search(text[:good]):
        good = rules.start()
    if good == len(text):
        return good
    return max([0, *(end for end in _ends(text) if end <= good)])


def without_the_bad_part(text: str, good: int, action: str) -> str:
    """What's good of it. When somebody else does something in the bad sentence as well, that stays."""
    first, bad = text[:good].rstrip(), text[good:].strip()
    left = without_your_part(bad)
    better = f"{first} {left}".strip()
    return better if left != bad and sound_until(better, action) == len(better) else first


def up_to_the_first_slip(draft: str, action: str) -> tuple[str, str]:
    """A finished draft up to where the check would have stopped it, and the sentence that it would have taken back."""
    draft = draft.rstrip()
    good = sound_until(draft, action, over=True)
    if good >= len(draft):
        return draft, ""
    bad = draft[good : next((end for end in _ends(draft) if end > good), len(draft))].strip()
    return without_the_bad_part(f"{draft[:good].rstrip()} {bad}", good, action), bad


def may_end_here(text: str) -> bool:
    """Somebody has said something, and it's the hero's turn: there's no better place. Otherwise only a full scene."""
    words = len(text.split())
    return words >= IN_FULL or (words >= ENOUGH_TOLD and text.rstrip()[-1:] in {'"', "”"})


def named(manner: Manner) -> Sequence[str]:
    """What's different about it, for whoever reads the report."""
    return [
        *([f"warmth {manner.warmth}"] if manner.warmth != 1.0 else []),
        *([f"{manner.memory} letters of the story"] if manner.memory else []),
        *(["every sentence looked at"] if manner.watch else []),
    ]
