"""A ship bought with a handshake: somebody on the quay has one for sale, the hero says "she's mine", and she is,
by the same rules as from the chart. Otherwise the story hands over the papers, and there's no ship to sail."""

from __future__ import annotations

import json
import random
import re
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, Quest, Turn
from dndllm26.game.offers import _SUM, _price
from dndllm26.game.paying import _sums
from dndllm26.game.ships.sea import GOODS, HOME, HULL, price

_VESSEL = r"(?:keelboats?|sailing ships?|longships?|warships?|galleys?|airships?|merchantm[ae]n|ships?|vessels?|boats?|brigs?|schooners?|sloops?|cogs?|caravels?|galleons?)"
_FOR_SALE = re.compile(
    r"\b(?:for sale|sell(?:ing)? (?:you |her|it|the|my|this)|(?:i'm |i am )?asking|yours for|part with her|let her go for|buy her|"
    r"i(?:'d| would)? want .{0,20}for her|price)\b", re.I,
)  # fmt: skip
_TAKES_HER = re.compile(
    r"\b(?:i(?:'ll| will)? (?:buy|purchase|take (?:her|it|the)|pay)|buy|purchase|(?:she|it)(?:'s| is) mine|"
    r"(?:it's|it is|we have|you have|that's) a deal|deal|agreed|sold|i accept|shake\b[^.!?]{0,30}\bhands?)\b", re.I,
)  # fmt: skip
_SOMETHING_ELSE = re.compile(
    r"\b(?:passage|tickets?|berth|voyage on|trip|ride|drinks?|round|supper|dinner|meal|cargo (?:for|from)|share (?:in|of)|a look|rent|hire|charter)\b",
    re.I,
)
_A_NAME = re.compile(
    r"\*(?:[Tt]he )?([A-Z][\w'’]+(?: (?:of |the )?[A-Z][\w'’]+){0,3})\*|"
    r"\b(?:called|named|name is|she's|she is) [\"“*]?(?:[Tt]he )?([A-Z][\w'’]+(?: (?:of |the )?[A-Z][\w'’]+){0,3})"
)
# What an earlier scene may have put into the pack: she's a ship now, and it's in her hold.
_ON_PAPER = re.compile(
    r"^(?:an? |the )?(?:(?:full )?(?:load|bundle) of cargo|ship(?:'s)? papers)(?: \(\d+\))?$", re.I
)
SCENES = 4


def _offer(session: Session, campaign_id: int) -> tuple[str, int, bool]:
    """The last few scenes, back to one where a ship is for sale at a price: its text, the price in gp, and
    whether it's the very last one."""
    scenes = session.exec(
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
        .order_by(col(Turn.id).desc())
        .limit(SCENES)
    ).all()
    for number, told in enumerate(one.replace("’", "'") for one in scenes):
        if not (re.search(rf"\b{_VESSEL}\b", told, re.I) and _FOR_SALE.search(told)):
            continue
        if sums := [_price(one[0]) for one in _SUM.finditer(told)]:
            return told, max(sums) // 100, number == 0
    return "", 0, False


def _hull(words: str, gold: int) -> str:
    """What she is: by the word for her, or else by the money."""
    for key, kind in HULL.items():
        if key != "sailing_ship" and re.search(rf"\b{kind.name}s?\b", words, re.I):
            return key
    if re.search(r"\b(?:boat)s?\b", words, re.I) and not re.search(r"\bships?\b", words, re.I):
        return "keelboat"
    return "sailing_ship"


def buy_in_words(session: Session, campaign_id: int, said: str) -> tuple[str, int]:
    """Returns the line for the GM and what was paid, or ("", 0). No commit."""
    from dndllm26.game.market import purse_copper
    from dndllm26.game.ships.voyage import at_a_harbour, becomes_hers, hero_of, read

    from dndllm26.game.deals import _UNSURE

    yes = [
        one for one in re.split(r"(?<=[.!?])\s+", said)
        if _TAKES_HER.search(one) and not one.rstrip().endswith("?") and not _UNSURE.search(one) and not _SOMETHING_ELSE.search(one)
    ]  # fmt: skip
    if not yes:
        return "", 0
    if read(session, campaign_id) is not None or not at_a_harbour(session, campaign_id):
        return "", 0
    told, asked, just_now = _offer(session, campaign_id)
    if not told:
        return "", 0
    named = next((one for found in _A_NAME.finditer(told) for one in found.groups() if one), "")
    about_her = re.search(rf"\b(?:{_VESSEL}|her|she(?:'s)?)\b", said, re.I)
    if not (about_her or named and named.casefold() in said.casefold() or just_now):
        return "", 0
    gold = max((one // 100 for one in _sums(said)), default=0) or asked
    hero = hero_of(session, campaign_id)
    if hero is None or hero.current_hp <= 0:
        return "", 0
    hull = _hull(f"{said} {told}", gold)
    kind = HULL[hull]
    if gold < asked:
        return "", 0  # less than was asked: that takes talking
    if gold < kind.price:
        return (
            f"No ship changes hands: a {kind.name} costs {kind.price:,} gp wherever ships are sold, and the harbour master won't "
            f"stamp papers that say {gold:,} gp. Something is wrong with this sale, and the harbour master says so. No coin is paid."
        ), 0  # fmt: skip
    if purse_copper(hero) < gold * 100:
        return "", 0  # an empty purse has a line of its own
    pack = [str(item) for item in json.loads(hero.inventory_json or "[]")]
    hero.inventory_json = json.dumps(
        [one for one in pack if not _ON_PAPER.search(one)], ensure_ascii=False
    )
    line = becomes_hers(session, campaign_id, hero, hull, named, gold)
    if re.search(r"\b(?:cargo|goods|hold|load(?:ed)?)\b", told, re.I):
        line += _thrown_in(session, campaign_id, hero, gold - kind.price)
    _no_more_talk(session, campaign_id, named)
    return line, gold


def _thrown_in(session: Session, campaign_id: int, hero: Character, gold: int) -> str:
    """ "And a full load of cargo": as much as was paid over the price of the ship."""
    from dndllm26.game.ships.voyage import _day, _deal, _put, _tier, _tons, read

    state: dict[str, Any] | None = read(session, campaign_id)
    if state is None:
        return ""
    day = _day(session, campaign_id)
    dice = random.Random(f"thrown in:{campaign_id}:{day}")
    room, loaded = HULL[state["hull"]].tons, []
    for good in dice.sample(GOODS, len(GOODS)):
        each = price(campaign_id, HOME, day // 7, good.key)
        count = min(gold // each, room, good.most * _tier(hero))
        if count < 1 or len(loaded) == 3:
            continue
        gold, room = gold - each * count, room - count
        state["cargo"].append({"good": good.key, "count": count, "paid": each * count})
        _deal(
            state, day // 7, "bought", good.key, count
        )  # and nobody on this quay buys it back this week
        loaded.append(f"{_tons(count)} of {good.name}")
    if not loaded:
        return ""
    _put(session, campaign_id, state)
    listed = loaded[0] if len(loaded) == 1 else f"{', '.join(loaded[:-1])} and {loaded[-1]}"
    note = f"In her hold: {listed[0].lower()}{listed[1:]}."
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=note))
    return f" {note}"


def _no_more_talk(session: Session, campaign_id: int, name: str) -> None:
    """The quest to buy a ship is over."""
    for quest in session.exec(
        select(Quest).where(Quest.campaign_id == campaign_id, Quest.status == "active")
    ).all():
        title = quest.title.casefold()
        if re.search(rf"\b{_VESSEL}\b", title) and re.search(
            r"\b(?:deal|buy|purchase|sale|acquire|get)\b", title
        ):
            quest.status = "complete"
            session.add(quest)
