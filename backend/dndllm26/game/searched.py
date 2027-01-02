"""The little key under the garden stone was found three times in one evening. What has been found there has been found."""

from __future__ import annotations

from collections.abc import Sequence
import re

from sqlmodel import Session, col, select

from dndllm26.db.models import Turn
from dndllm26.game.text import _SENTENCE

LATELY = 200  # lines of the story
MOST = 14

_HUNTS = re.compile(
    r"\b(?:look(?:s|ing)? (?:for|under|behind|inside|through)|search\w*|examin\w*|inspect\w*|investigat\w*|rummag\w*|check\w*|ransack\w*|go through|comb\w*|explore\w*)\b", re.I
)  # fmt: skip
_COMES_UP = re.compile(
    r"\byou (?:\w+ly )?(?:find|notice|spot|discover|uncover|pull (?:out|up)|retrieve|unearth|come (?:across|upon)|dig up|fish out)\b|\breveal(?:s|ing)\b|\bcatches your eye\b|\btucked (?:behind|under|into|inside|between)\b|\bhidden (?:beneath|behind|under|inside|among)\b",
    re.I,
)  # fmt: skip
_NOT_A_PLACE = frozenset(
    "search searching look looking examine inspect investigate rummage check checking explore through around under behind inside into with from that this there here more again clues clue anything something hidden carefully quickly "
    "closely thoroughly area place everything what which them their your find missed some other another signs sign tracks".split()
)


def _where(action: str) -> frozenset[str]:
    """What is being gone through: “the garden”, “the worn stones”."""
    said = re.sub(r"[\"“][^\"“”]*[\"”]", " ", action)
    said = re.sub(
        r"\b(for) (?:[A-Z][\w’']*\s?)+", r"\1 ", said
    ).casefold()  # somebody is looked for, and may be anywhere
    return frozenset(one.rstrip("s") for one in re.findall(r"[a-z]{4,}", said) if one not in _NOT_A_PLACE)  # fmt: skip


def gone_through(session: Session, campaign_id: int) -> tuple[tuple[str, str], ...]:
    """(the move, what came up), newest first."""
    lines = session.exec(
        select(Turn.speaker, Turn.content).where(Turn.campaign_id == campaign_id, col(Turn.speaker).in_(["Player", "DM"]))
        .order_by(col(Turn.id).desc()).limit(LATELY)
    ).all()  # fmt: skip
    found = []
    for (who, told), (before, move) in zip(lines, lines[1:], strict=False):
        if who != "DM" or before != "Player" or not _HUNTS.search(move) or not _where(move):
            continue
        plain = re.sub(r"[\"“][^\"“”]*[\"”]", " ", told.replace("\n", " "))
        up = [one.strip() for one in _SENTENCE.split(plain) if _COMES_UP.search(one)]
        if up:
            found.append((move, " ".join(up[:2])[:260]))
        if len(found) == MOST:
            break
    return tuple(found)


def found_there_line(action: str, before: Sequence[tuple[str, str]]) -> str:
    """For the storyteller, when a place is gone through again."""
    where = _where(action)
    if not where or not _HUNTS.search(action):
        return ""
    had = [told for move, told in before if where & _where(move)]
    if not had:
        return ""
    return (
        f"The hero has gone through this before, and this came up then: {' '.join(had[:3])} All of that has been found, and nobody finds it again, nor another like it. Now there's something of "
        "another kind to be seen here, or there's nothing more, and the scene says so in one sentence and goes on."
    )
