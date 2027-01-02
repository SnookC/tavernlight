"""The journal that the hero hands over and never had. A storyteller says yes to it, reads out of it, and the mystery is
solved with a thing that the player made up. At a table, somebody asks: "Where did you get that?" """

from __future__ import annotations

from collections.abc import Sequence
import re

from dndllm26.game.goods import CONTENTS

# Only what matters to a story. Whoever pulls out a handkerchief has one.
_MATTERS = (
    r"journals?|diary|ledgers?|logbook|letters?|maps?|keys?|amulets?|necklaces?|pendants?|medallions?|talismans?|rings?|potions?|elixirs?|antidotes?|"
    r"vials?|scrolls?|gems?|jewels?|rub(?:y|ies)|diamonds?|emeralds?|crowns?|badges?|seals?|documents?|deeds?|contracts?|permits?|writs?|warrants?|"
    r"holy water|orbs?|artifacts?|relics?|idols?|statuettes?|crystals?|runestones?|tomes?|grimoires?|blueprints?|lanterns?|ropes?|grappling hooks?|bombs?|explosives?|poisons?"
)
_BRINGS_OUT = re.compile(
    rf"\b(?:hand(?:s|ing)?(?: over)?|give|giving|pull(?:s|ing)? (?:out|from)|take out|taking out|bring out|produce|present|show|offer|slip|hold (?:up|out)|unroll|unfold|throw|drink|pour\w*|sprinkl\w*|splash\w*|wav(?:e|ing)|swing\w*|brandish\w*|with|"
    rf"use|light|read from|point at)\b[^.!?;]{{0,40}}?\b(?P<how>a|an|my|the|some|this|these|his|her|their)\s+(?P<what>(?:(?!(?:a|an|my|the|some|this|these|his|her|their|and|to|with)\b)[\w’'-]+\s+){{0,3}}?(?P<thing>{_MATTERS})(?: of (?:the |holy )?[\w’'-]+)?)\b",
    re.I,
)
_ASKS = re.compile(r"\b(?:ask\w*|look\w* for|search\w*|find|buy|want|need|tell me|where)\b", re.I)


def _words(text: str) -> set[str]:
    return {one.rstrip("s") for one in re.findall(r"[a-z]{3,}", text.casefold().replace("’", "'"))}


def _all_of_it(pack: Sequence[str]) -> list[str]:
    """With what is in an explorer's pack: nobody lists the rope."""
    return [
        *pack,
        *(inside for one in pack for inside in CONTENTS.get(one.casefold().replace("’", "'"), ())),
    ]


def not_in_the_pack(action: str, pack: Sequence[str], told: Sequence[str]) -> str:
    """What the move brings out of nowhere: "a tattered journal", or ''. `told` are the last scenes: what was found or held
    out in one of them may be in the hero's hand without being on the list."""
    done = re.sub(r"[\"“][^\"”]*[\"”]", " ", action)
    found = _BRINGS_OUT.search(done if done.strip(" .,") else action)
    if found is None or _ASKS.search(done[: found.start()]):
        return ""
    thing = next(iter(_words(found["thing"])), "")
    if found["what"].casefold() == "ring" and found["how"].casefold() == "a":
        return ""  # "I give the bell a ring."
    if thing in _words(" ".join(_all_of_it(pack))) or thing in _words(" ".join(told)):
        return ""
    how = found["how"].casefold()
    return f"{'the' if how in {'the', 'my', 'this', 'these', 'his', 'her', 'their'} else how} {found['what']}"


def empty_hands_line(action: str, pack: Sequence[str], told: Sequence[str]) -> str:
    what = not_in_the_pack(action, pack, told)
    if not what:
        return ""
    return (
        f"The hero doesn't have {what}, and never did. They reach for it, and there's nothing there: say so at once, lightly, as a good referee "
        "does. Nobody gets it, reads it or is taken in by it. What else they said or did in this move still happens."
    )
