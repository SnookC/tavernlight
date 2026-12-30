"""Haggling in the player's own words. "Make it eighteen thousand and we shake hands" is a Charisma
(Persuasion) check when fifteen was offered; so is putting less on the table than a seller asks. The
further from what was said, the harder it is."""

from __future__ import annotations

import re
from typing import NamedTuple

from dndllm26.game.coins import _WILL_PAY, _numbers_in
from dndllm26.game.inventory import COIN_VALUES
from dndllm26.game.types import CampaignContext

GOLD = COIN_VALUES["gp"]
# How far from the price on the table, and how hard that is to get.
STEPS = ((1.1, 10), (1.25, 15), (1.5, 20), (2.0, 25))


class Bargain(NamedTuple):
    wanted: int  # in copper
    stands: int  # what was offered, or asked, before
    selling: bool
    who: str
    dc: int


_NAMES_A_PRICE = re.compile(
    r"\b(?:make (?:it|that)|(?:i|we)(?:'d| would)? (?:want|need|say|ask|like|take)|(?:how|what) about|let'?s (?:say|call it)|"
    r"call it|give me|for (?:no )?less than|not (?:a (?:coin|copper|gold) )?(?:under|below|less)|my price|i(?:'ll| will)? (?:pay|give|offer|"
    r"go (?:up )?to)|i(?:'m| am) (?:asking|offering)|i (?:offer|can (?:pay|do|give|offer))|raise (?:it|that) to|"
    r"worth (?:at least )?|or (?:nothing|no deal)|and (?:we have a|it'?s a|we'?ve got a) deal|and we shake|"
    r"and (?:it'?s|they'?re|she'?s|he'?s) yours)\b", re.I,
)  # fmt: skip


_ASKS = re.compile(
    r"\b(?:ask\w*|price[ds]?|cost\w*|wants?|demand\w*|charg\w+|fees?|sell\w*|yours|need|take|lowest|"
    r"and (?:i|we)(?:'ll| will)|for (?:it|them|this|that|these|those|the)|apiece|each|a (?:day|night|week|head))\b", re.I,
)  # fmt: skip


def _named(action: str, near: int) -> int:
    """The price the player names, in copper: with its coin, or a bare number of the right size. "42,000 is a
    bit much, I give you 36,000" names the second."""
    from dndllm26.game.paying import _sums

    if sums := _sums(action):
        return max([one for one in sums if one != near] or sums)
    bare = [one * GOLD for one in _numbers_in(action) if near / 5 <= one * GOLD <= near * 5]
    return max([one for one in bare if one != near] or bare, default=0)


def _dc(ratio: float) -> int:
    return next((dc for most, dc in STEPS if ratio <= most + 0.001), 0)


def _asked(context: CampaignContext) -> int:
    """What a seller last asked, in copper: the last two scenes, and not what's offered to the hero."""
    from dndllm26.game.paying import _sums

    for turn in reversed([one for one in context.turns if one.speaker in {"DM", "GM"}][-2:]):
        wants: list[int] = []
        for sentence in re.split(r"(?<=[.!?])[\"”]?\s+", turn.content):
            if _ASKS.search(sentence.replace("’", "'")) and not _WILL_PAY.search(sentence):
                wants += _sums(sentence)
        if wants:
            return wants[-1]
    return 0


def _just_refused(context: CampaignContext) -> bool:
    """They have just said no to this kind of talk."""
    rolls = [one.content for one in context.turns[-4:] if one.speaker == "Roll"]
    return bool(rolls) and "Persuasion" in rolls[-1] and ": failure" in rolls[-1]


def bargain(action: str, context: CampaignContext, *, rolled: bool = False) -> Bargain | None:
    """What the player is holding out for, when it's more than was offered or less than was asked."""
    said = action.replace("’", "'")
    if context.world.just_sold or not _NAMES_A_PRICE.search(said):
        return None
    if not rolled and _just_refused(context):
        return None
    for who, _item, price in context.world.on_the_table:
        wanted = _named(said, price)
        if wanted > price and (dc := _dc(wanted / price)):
            return Bargain(wanted, price, True, who, dc)
    if context.world.on_the_table:
        return None
    price = _asked(context)
    if not price or any(who in action for who, *_rest in context.world.work_on_offer):
        return None
    wanted = _named(said, price)
    if 0 < wanted < price and (dc := _dc(price / wanted)):
        return Bargain(wanted, price, False, "", dc)
    return None


def reason(deal: Bargain) -> str:
    """For the dice box: what the roll is about."""
    from dndllm26.game.market import price_text

    if deal.selling:
        return f"Getting {price_text(deal.wanted)} instead of {price_text(deal.stands)}."
    return f"Paying {price_text(deal.wanted)} instead of {price_text(deal.stands)}."


# "I'll take you there for 500." "You get it when I've seen it, and not before."
_PAYS_LATER = re.compile(
    r"\b(?:i(?:'ll)?(?: will)? pay|you(?:'ll| will)? (?:get|be paid|have)|money|gold|the rest)\b[^.!?]{0,40}\b(?:when|after|once|as soon as|"
    r"only if|not before)\b[^.!?]{0,40}\b(?:i|i've|we|we've|it|it's|you|you've|there|done|see|seen)\b", re.I,
)  # fmt: skip


def bargain_line(action: str, context: CampaignContext, *, won: bool) -> str:
    """For the GM, when the dice have spoken."""
    from dndllm26.game.market import price_text

    if won and _PAYS_LATER.search(action.replace("’", "'")):
        return "They agree to be paid afterwards, as the hero said: no coin changes hands in this scene."
    deal = bargain(action, context, rolled=True)
    if deal is None:
        return ""
    who = deal.who or "The other side"
    if won:
        return (
            f"{who[:1].upper()}{who[1:]} agrees to {price_text(deal.wanted)}, says that sum out loud, and coins and "
            "goods change hands in this scene."
        )
    return (
        f"{who[:1].upper()}{who[1:]} doesn't go along with it: {price_text(deal.stands)} is still what they say, "
        "and nothing changes hands yet."
    )
