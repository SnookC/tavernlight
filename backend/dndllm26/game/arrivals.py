"""“I go to the undercroft of the corn exchange”, said the monk at the market, and the merchant went on about lantern oil. And a rat catcher came out of
a cellar with a flashlight. Two things that a scene can't get wrong without anybody noticing."""

from __future__ import annotations

from collections.abc import Sequence
import re

from dndllm26.game.stories.doorsteps import steps_in
from dndllm26.game.text import _SENTENCE
from dndllm26.game.types import CampaignContext

_ONLY_GOES = re.compile(
    r"^\W*(?:i |we )?(?:go|head|walk|return|travel|set out|make my way|go back|head back|walk back|hurry|ride)(?: back| over| on| out| straight)? (?:to|for) "
    r"(?P<where>(?:the |a |an |my |our )?[\w'’ -]{3,60}?)\W*$",
    re.I,
)
_NO_PLACE = re.compile(
    r"\b(?:sleep|bed|work|him|her|them|it|talk|see|ask|find|look|help|fight|and|then|meet|check|get|sea|war|town|north|south|east|west)\b",
    re.I,
)
_SMALL = frozenset("the and with over under from near into that this your their his her old new great little last first back street road".split())  # fmt: skip


def _place(action: str) -> str:
    found = _ONLY_GOES.match(action)
    where = found["where"].strip() if found else ""
    return "" if _NO_PLACE.search(where) else where


def stayed_behind(draft: str, action: str) -> str:
    """The place that the hero has gone to, when the scene doesn't say a word of it; else ''."""
    where = _place(action)
    words = {one.casefold().rstrip("s") for one in re.findall(r"[^\W\d_]{4,}", where)} - _SMALL
    told = re.sub(r"[\"“][^\"“”]*[\"”]", " ", draft).casefold()
    return where if words and not any(one in told for one in words) else ""


def gone_hint(where: str) -> str:
    return (
        f"\n\nThe hero has left and is at {where} now. Write the scene that opens there: what the place is like, and who or what is in it. Nobody from the last scene "
        "speaks any more, and nobody holds the hero back."
    )


_NOT_YET_INVENTED = (
    (re.compile(r"\bflash ?light(s?)\b", re.I), r"lantern\1"),
    (re.compile(r"\belectric (?=light|lamp|lantern)", re.I), ""),
    (re.compile(r"\bcan(s?) of (?=stew|beans|soup|food|meat|fish|fruit)", re.I), r"jar\1 of "),
    (re.compile(r"\bcell ?phones?\b", re.I), "pocket watch"),
    (re.compile(r"\bplastic (?=\w)", re.I), "wooden "),
    (re.compile(r"\bball-?point pen\b", re.I), "quill"),
    (re.compile(r"\bpolice officers?\b", re.I), "watchmen"),
    (re.compile(r"\bthe police\b", re.I), "the watch"),
)  # fmt: skip


def in_period(told: str) -> str:
    for what, instead in _NOT_YET_INVENTED:
        told = what.sub(instead, told)
    return told


def without_a_line_from_the_book(told: str, read_aloud: str, before: Sequence[str]) -> str:
    """“Seven courses, seven wines, and only one door between the kitchen and the hall.” That's what the feast begins with, and not what a vagrant in a
    prison ends with. A line that the book gives to be read out stands at the beginning, with the others, and once."""
    lines = {_plain(one) for one in _SENTENCE.split(read_aloud) if len(one.split()) >= 6}
    if not lines:
        return told
    here = [one for one in _SENTENCE.split(told.replace("\n", " ")) if _plain(one) in lines]
    if not here:
        return told
    earlier = _plain(" ".join(before))
    first = _plain(next(iter(_SENTENCE.split(told.strip())), ""))
    for one in here:
        if _plain(one) in earlier or len(here) == 1 and _plain(one) != first:
            left = re.sub(r"[ \t]{2,}", " ", told.replace(one.strip(), "", 1)).strip()
            told = left if len(left.split()) >= 15 else told
    return re.sub(r"\n{3,}", "\n\n", told)


def first_words(context: CampaignContext, action: str) -> str:
    """What a chapter of ours begins with, when this move leads into it: then nobody has to be asked to read it out."""
    there = context.adventure
    if there is None or not there.opens_with or context.world.delve:
        return ""
    return there.opens_with if steps_in(action, there.doorstep, there.places, there.current_title) else ""  # fmt: skip


def goes_on_from(words: str) -> str:
    return (
        f"\n\nThe scene has begun already, with these words, which the player has just read:\n{words}\nGo on right after them, as if you had written them yourself: who is there, what "
        "happens next, what somebody says. Don't tell again what these words have shown, and don't tell how the hero got there."
    )


def _plain(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))
