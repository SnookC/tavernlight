"""A hoard with somebody asleep on it. Where the story shows a dragon's nest full of gold, the gold is
real: a thief carries off what two hands and a few bags will hold, a dragonslayer has all of it.

And a dragon counts its gold. Whoever has been into the nest and left its owner alive hears wings within a
few days: it wants every coin back.
"""

from __future__ import annotations

import json
import random
import re
from collections.abc import Sequence
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, GameEvent, Turn

ROBBED, STIRRED, SLAIN = "lair_robbed", "lair_stirred", "dragon_slain"
REMEMBERED = 60  # days that a hoard without its dragon lies there
WHOLE = 5  # a whole hoard is five times what one goes away with
COMES_WITHIN = 3  # days

_COLOURS = "red|blue|green|black|white|gold|golden|silver|bronze|brass|copper"
_OWNER = re.compile(
    rf"\b(?:(?P<colour>{_COLOURS})[- ])?(?P<beast>dragon(?!'s? (?:tooth|scale|egg)|\s*(?:born|slayer|stone|turtle))|wyrm|drake)s?\b",
    re.I,
)  # fmt: skip
_LAIR = r"(?:nests?|lairs?|dens?|hoards?|eyries?|roosts?|bed of (?:gold|coins)|(?:mounds?|heaps?|piles?|mountains?) of (?:\w+ ){0,2}?(?:gold|coins|treasure|jewels|gems))"
_RICHES = r"(?:gold|golden|treasures?|jewels?|jewel\w*|gems?|gemstones?|coins?|riches|hoard|silver)"
_SHOWN = re.compile(
    rf"\b{_LAIR}\b[^¶]{{0,160}}\b{_RICHES}\b|\b{_RICHES}\b[^¶]{{0,160}}\b{_LAIR}\b", re.I | re.S
)
_PLUNDERS = re.compile(
    rf"\b(?:take|grab|gather|scoop|fill|stuff|load|pack|pocket|collect|shovel|bag|carry|haul|steal|snatch|sweep|"
    rf"help myself|plunder|loot|empty|rob|clear|put|pick up)\w*\b[^.!?]{{0,80}}\b(?:{_RICHES}|everything|as much as)\b|"
    rf"\b(?:plunder|loot|rob|empty|clear out|ransack)\w*\b[^.!?]{{0,40}}\b(?:{_LAIR}|dragon|wyrm)\b", re.I,
)  # fmt: skip
_ONLY_LOOKS = re.compile(
    r"\b(?:only|just) (?:look|watch|count|want to see)\b|\b(?:don't|do not|won't|will not|never|without) (?:\w+ ){0,2}?"
    r"(?:touch\w*|tak\w*)\b|\b(?:would|could|if) (?:i|we)\b", re.I,
)  # fmt: skip


def plunders(action: str) -> bool:
    """The move helps itself to somebody's gold."""
    said = re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'"))
    return (
        bool(_PLUNDERS.search(said))
        and not _ONLY_LOOKS.search(said)
        and not said.rstrip().endswith("?")
    )


def _turns(session: Session, campaign_id: int, many: int) -> list[Turn]:
    """The last turns of the story, the newest first."""
    return list(
        session.exec(
            select(Turn)
            .where(Turn.campaign_id == campaign_id, col(Turn.speaker).in_(["DM", "Player"]))
            .order_by(col(Turn.id).desc())
            .limit(many)
        ).all()
    )


def _level(session: Session, campaign_id: int) -> tuple[int, int]:
    """(the highest level in the party, all their levels together)."""
    levels = session.exec(select(Character.level).where(Character.campaign_id == campaign_id)).all()
    return max(levels, default=1), sum(levels)


def dragon_for(colour: str, levels: int) -> str:
    """The dragon a storyteller means by "a red wyrm": as old as makes sense for whoever meets it."""
    from dndllm26.game.combat import ENEMY_COSTS

    hue = {"golden": "gold"}.get(colour.casefold(), colour.casefold()) or "red"
    old = {"red": ("young_dragon", "adult_dragon")}.get(
        hue, (f"young_{hue}_dragon", f"adult_{hue}_dragon")
    )
    ages = [key for key in (*old, f"ancient_{hue}_dragon") if key in ENEMY_COSTS]
    fits = [key for key in ages if ENEMY_COSTS[key] <= levels * 1.15]
    return fits[-1] if fits else ages[0]


def grown(
    session: Session, campaign_id: int, keys: Sequence[str], names: Sequence[str]
) -> list[str]:
    """ "The red wyrm" fights as the dragon this story means by it, and not as a young one, unless somebody
    has said that it's young."""
    out, levels = [], _level(session, campaign_id)[1]
    for at, key in enumerate(keys):
        name = names[at].casefold() if at < len(names) else ""
        young = re.search(r"\b(?:young|small|little|baby|wyrmling)\b", name)
        if name and key.startswith("young_") and "dragon" in key and not young:
            key = dragon_for(key.removeprefix("young_").removesuffix("dragon").strip("_"), levels)
        out.append(key)
    return out


def lair_here(session: Session, campaign_id: int) -> dict[str, str] | None:
    """Whose gold lies before the party: {who, key}, when the last scenes show a nest or a hoard and a
    dragon that it belongs to."""
    turns = _turns(session, campaign_id, 14)
    told = " ¶ ".join(turn.content for turn in turns if turn.speaker == "DM")
    lately = " ¶ ".join([turn.content for turn in turns if turn.speaker == "DM"][:3])
    if not _SHOWN.search(lately):
        return None
    owners = [found for found in _OWNER.finditer(told)]
    if not owners:
        return None
    named = next((found for found in owners if found["colour"]), owners[0])
    colour = (named["colour"] or "").casefold()
    who = f"the {colour + ' ' if colour else ''}{named['beast'].casefold()}"
    return {"who": who, "key": dragon_for(colour, _level(session, campaign_id)[1])}


def _hue(key: str) -> str:
    plain = re.sub(r"^(?:young|adult|ancient)_|_?dragon(?:_wyrmling)?$", "", key)
    return plain or "red"


def slain(session: Session, campaign_id: int, owner: dict[str, str]) -> bool:
    """The dragon that this hoard belongs to is dead, by the party's own hand."""
    from dndllm26.game.clock import current_time

    day = current_time(session, campaign_id)[0]
    return any(
        _hue(str(key)) == _hue(owner["key"]) and day - int(one["day"]) <= REMEMBERED
        for one in _events(session, campaign_id, SLAIN)
        for key in one["keys"]
    )


def fell(session: Session, campaign_id: int, keys: Sequence[str], events: list[str]) -> None:
    """The fight is won. A dragon among the fallen leaves a hoard behind that is nobody's now. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import current_time
    from dndllm26.game.monsters import kind_of

    dragons = [key for key in keys if kind_of(key) == "dragon"]
    if not dragons:
        return
    day = current_time(session, campaign_id)[0]
    add_event(session, campaign_id, SLAIN, {"keys": dragons, "day": day})
    hues = {_hue(key) for key in dragons}
    for one in _unsettled(session, campaign_id):
        if _hue(str(one["key"])) in hues:  # it won't come for its gold any more
            add_event(session, campaign_id, STIRRED, {**one, "of": one["id"], "day": 0})
    known = [one for one in _events(session, campaign_id, ROBBED) if _hue(str(one["key"])) in hues]
    if known and day - int(known[-1]["day"]) <= REMEMBERED:
        place = str(known[-1]["place"])
        events.append(f"The rest of its hoard is nobody's now ({place}).")


def owner_of(session: Session, campaign_id: int, place: str) -> dict[str, str] | None:
    """Whose hoard this is: as the last scenes tell it, or because the hero has been here before."""
    from dndllm26.game.places import place_key

    if found := lair_here(session, campaign_id):
        return found
    for one in reversed(_events(session, campaign_id, ROBBED)):
        if place_key(str(one["place"])) == place_key(place):
            return {"who": str(one["who"]), "key": str(one["key"])}
    return None


def hoard(level: int, party: Sequence[Character], dice: random.Random, *, whole: bool) -> list[str]:
    """What there is to take: a chest's worth in the bags of a thief, or the hoard of the rules' tables."""
    from dndllm26.game.coins import purse_for
    from dndllm26.game.hoard import pick_treasure

    gold = purse_for(level, dice, chest=True)
    found = [f"{gold * (WHOLE if whole else 1)} gp", "gemstones"]
    many = dice.randint(1, 6 if level >= 17 else 4 if level >= 11 else 3) if whole else 0
    found += [pick_treasure(party, dice) for _ in range(many)]
    return list(dict.fromkeys(found))


# --- And its owner ----------------------------------------------------------------------------------


def _events(session: Session, campaign_id: int, kind: str) -> list[dict[str, Any]]:
    rows = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == kind)
        .order_by(col(GameEvent.id))
    ).all()
    return [{**json.loads(row.payload_json), "id": int(row.id or 0)} for row in rows]


def robbed(
    session: Session, campaign_id: int, owner: dict[str, str], gold: int, place: str
) -> None:
    """Written down, for the day the owner counts. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import current_time

    if not gold or _unsettled(session, campaign_id):
        return  # a ring or two it won't miss, or it's awake already
    day = current_time(session, campaign_id)[0]
    dice = random.Random(f"{campaign_id}:{day}:{gold}:wings")
    add_event(session, campaign_id, ROBBED, {
        **owner, "gold": gold, "place": place, "day": day, "due": day + dice.randint(1, COMES_WITHIN),
    })  # fmt: skip


def _unsettled(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    done = {one["of"] for one in _events(session, campaign_id, STIRRED)}
    return [one for one in _events(session, campaign_id, ROBBED) if one["id"] not in done]


def it_stirs(session: Session, campaign_id: int, day: int) -> list[str]:
    """A new day: a dragon that has counted its gold is on its way. No commit."""
    from dndllm26.game.campaigns import add_event

    news = []
    for one in _unsettled(session, campaign_id):
        if int(one["due"]) > day:
            continue
        line = (
            f"Wings over the roofs. {one['who'][0].upper()}{one['who'][1:]} has counted its gold, and it is "
            f"{int(one['gold']):,} gp short."
        )
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
        add_event(session, campaign_id, STIRRED, {
            "of": one["id"], "who": one["who"], "key": one["key"], "gold": one["gold"], "place": one["place"],
            "day": day,
        })  # fmt: skip
        news.append(line)
    return news


def comes_today(session: Session, campaign_id: int, day: int) -> str:
    """For the GM, on the day it comes: who, and what it wants."""
    for one in reversed(_events(session, campaign_id, STIRRED)):
        if int(one["day"]) == day:
            who = str(one["who"])
            return (
                f"{who[0].upper()}{who[1:]} comes TODAY for the {int(one['gold']):,} gp that the hero took from its hoard "
                f"({one['place']}). Show it arriving in this scene: the shadow, the wind, people running. It has smelled out "
                "who it was. It is proud and cunning, and it speaks before it burns: every coin back, and something for the "
                "insult. Whether the hero pays, bargains, hides or fights is theirs to say; start no fight by yourself."
            )
    return ""
