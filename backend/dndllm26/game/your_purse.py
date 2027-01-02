"""The hero's money is the player's to spend. A scene may name a price, and there it stops until somebody says yes."""

from __future__ import annotations

import re

_COINS = r"(?:gold|silver|copper|electrum|platinum|coins?|gp|sp|cp|pp)\b"
_HANDS = r"(?:hand|pay|give|toss|slide|pass|press|slip|count out|push|flip|lay down|put down|fork over|part with)"
_PAYS = re.compile(
    rf"\byou (?:[^.!?\"“”]{{0,50}}? and )?(?:\w+ly )?{_HANDS}\b(?! attention)[^.!?\"“”]{{0,45}}?\b{_COINS}", re.I
)  # fmt: skip
_ONLY_IF = re.compile(
    r"\b(?:if|whether|unless|until|till|should|once|before|when|as soon as|for|lets?|see|watch(?:es)?|ask(?:s|ed)?)\s+$", re.I
)  # fmt: skip
_WANTS_IT = re.compile(
    r"\b(?:buy|pay|rent|hire|purchase|order|book|tip|bribe|toss|spend|give|hand|offer|donat\w*|bet|wager|gambl\w*|stake|play|gold|silver|coppers?|coins?|money|purse|[gsc]p|room|bed|meal|"
    r"drinks?|ale|wine|eat|food|supper|dinner|breakfast|deal|agreed?|accept|yes|yeah|aye|sure|ok|okay|fine|done|gladly|of course|all ?right|i'll have|for the night|toll|fare|price|lend|repay|owe)\b", re.I,
)  # fmt: skip
_NODS_FIRST = re.compile(rf"\b(You) (?:\w+ly )?nod,? and (?=(?:\w+ly )?{_HANDS}\b)")
_SMALL = frozenset("with that this from your into about some them they then there what have will just toward back over pieces piece coins".split())  # fmt: skip


def _roots(text: str) -> set[str]:
    return {one[:5] for one in re.findall(r"[a-z]{4,}", text.casefold()) if one not in _SMALL}


def until_you_pay(text: str, action: str) -> str:
    """The scene up to where it would spend money that the player hasn't offered."""
    from dndllm26.game.text import _QUOTE, _SENTENCE

    if _WANTS_IT.search(action):
        return _NODS_FIRST.sub(r"\1 ", text)
    bare = re.sub(_QUOTE, lambda quote: " " * len(quote.group(0)), text)
    for found in _PAYS.finditer(bare):
        if _ONLY_IF.search(bare[: found.start()]):
            continue
        starts = [0, text.rfind("\n", 0, found.start()) + 1]
        starts += [one.end() for one in _SENTENCE.finditer(text) if one.end() <= found.start()]
        begins = max(starts)
        ends = next(
            (one.start() for one in _SENTENCE.finditer(text) if one.start() >= found.end()),
            len(text),
        )
        if _roots(action) & _roots(text[begins:ends]):
            return _NODS_FIRST.sub(r"\1 ", text)  # “I take the horse”, and that's what is paid for
        before = text[:begins].rstrip()
        return before if len(before) >= 60 else text
    return text
