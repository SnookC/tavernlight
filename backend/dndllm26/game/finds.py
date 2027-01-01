"""Treasure that lies there for the taking. When the hero opens a chest or a coffer that the story
has put in front of them, the game says what is in it: so much gold, a few things of worth, by the
party's level. The GM tells of exactly that, a card shows it, and "I take it all" puts it in the pack.

Left to a small model, a chamber full of chests "brimming with ancient coins" once left a hero's bag as
empty as it was.
"""

from __future__ import annotations

import json
import random
import re
from collections.abc import Iterable, Sequence
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Campaign, Character, GameEvent, Quest, Turn, WorldState
from dndllm26.game.coins import _coin, _shares, purse_for
from dndllm26.game.inventory import apply_inventory_changes, parse_entry

FOUND, TAKEN, AHEAD = "treasure_found", "treasure_taken", "treasure_ahead"
TRAP = "trap_ahead"
AGAIN_AFTER = 30  # days before the same place can hold something again
SMALL_FOR = 7  # days after a chest like that, others hold only what a pocket would
LASTS = 6  # moves the hero can still say that they take it, wherever the story has gone since
CONTAINER = (
    r"(?:chests?|coffers?|strong ?box(?:es)?|lock ?box(?:es)?|caskets?|trunks?|caches?|hoards?|sarcophag(?:us|i|uses)|"
    r"treasures?|treasure (?:room|chamber|chest)|vaults?|urns?)"
)
_OPENS = re.compile(
    rf"\b(?:open|unlock|pry|prise|prize|force|break|smash|lift|search|empty|loot|ransack|rummage|dig|scoop|take|grab|"
    rf"gather)\w*\b[^.!?]{{0,70}}\b{CONTAINER}\b|"
    # Eyes only open what they look into: "I count: one book, one chest, one house, all standing".
    rf"\b(?:check|examine|inspect|look|see|peek|go|count|reach|dive)\w*\b[^.!?]{{0,40}}\b(?:in|into|inside|within|through|what's in)\b"
    rf"[^.!?]{{0,25}}\b{CONTAINER}\b|"
    rf"\b{CONTAINER}\b[^.!?]{{0,40}}\b(?:open|unlock)\w*\b", re.I,
)  # fmt: skip
_OWN = re.compile(rf"\b(?:my|our) (?:own |old |big |little )?{CONTAINER}\b", re.I)
_TAKES = re.compile(
    r"\b(?:take|grab|scoop|gather|pocket|put|pack|stuff|load|keep|collect|loot|carry|haul|bag|stow|sweep|fill|empty|"
    r"clear|pick up|help myself)\w*\b", re.I,
)  # fmt: skip
_ALL = re.compile(
    r"\b(?:all|everything|the rest|the lot|every (?:last|single)|whatever|the (?:whole )?(?:treasure|loot|hoard|cache)|"
    r"as much as|it all|the contents)\b", re.I,
)  # fmt: skip
_NOT = re.compile(
    r"\b(?:don't|do not|not|never|leave|without|only look|just look|put (?:it|them) back)\b", re.I
)
# In a town a strongbox is somebody's. These say that it's nobody's any more.
_NOBODYS = re.compile(
    r"\b(?:hidden|buried|caches?|hoards?|treasures?|abandon\w*|ruin\w*|wreck\w*|tombs?|crypts?|forgotten|ancient|"
    r"long[- ]lost|cobwebs?|smugglers?|pirates?|sunken|undisturbed|centuries)\b", re.I,
)  # fmt: skip
# What a model puts in every chest. A letter, a key or a map is something else: that's the story's.
_FINERY = (
    r"artifacts?|relics?|coins?|loot|riches|valuables|scrolls?|trinkets?|amulets?|rings?|necklaces?|bracelets?|"
    r"brooch(?:es)?|pendants?|crowns?|circlets?|tiaras?|wands?|rods?|staff|orbs?|goblets?|chalices?|statuettes?|"
    r"idols?|figurines?|swords?|daggers?|cloaks?|gems?|jewel\w*|potions?|weapons?|armou?r|silverware"
)
_KINDS = (
    (r"coins?|gold|money|silver", lambda item: _coin(item) is not None),
    (r"gem(?:stone)?s?|jewel(?:s|lery|ry)?|stones", lambda item: "gem" in item),
    (r"scrolls?", lambda item: "scroll" in item),
    (r"potions?|vials?|bottles?|flasks?", lambda item: "potion" in item or "elixir" in item),
)  # fmt: skip


def _aside(action: str) -> str:
    return re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'"))


_HANDS_OFF = re.compile(
    r"\b(?:don't|do not|won't|will not|never|without|instead of|not) (?:\w+ ){0,2}?(?:touch\w*|open\w*|look\w* (?:in|into|inside))\b|"
    r"\bfrom a (?:safe )?distance\b|\bleave (?:the|it|that|them) (?:\w+ )?(?:shut|closed|alone|be|where)\b", re.I,
)  # fmt: skip


def opens(action: str) -> bool:
    """The move gets into something that may hold treasure."""
    said = _aside(action)
    return (
        bool(_OPENS.search(said)) and not _OWN.search(said) and not _HANDS_OFF.search(said)
        and not said.rstrip().endswith("?")
    )  # fmt: skip


# --- What lies there --------------------------------------------------------------------------------


def contents(
    level: int, party: Sequence[Character], dice: random.Random, *, small: bool
) -> list[str]:
    """What a chest holds: a fifth of a hoard of this tier in gold, and now and then something better."""
    from dndllm26.game.hoard import pick_treasure
    from dndllm26.game.loot import SCROLLS
    from dndllm26.game.scrolls import scroll_name

    found = [f"{purse_for(level, dice, chest=not small)} gp"]
    if small:
        return found
    if dice.random() < 0.4:
        found.append("gemstones")
    chances = (0.6, 0.35) if level >= 11 else (0.5,)
    found += [pick_treasure(party, dice) for chance in chances if dice.random() < chance]
    if dice.random() < 0.4:
        found.append(
            "potion of supreme healing" if level >= 17
            else "potion of superior healing" if level >= 11
            else "potion of greater healing" if level >= 5
            else "healing potion"
        )  # fmt: skip
    if dice.random() < 0.3:
        found.append(scroll_name(dice.choice(list(SCROLLS))))
    return list(dict.fromkeys(found))


def with_a_map(found: list[str], dice: random.Random, gone: set[str]) -> list[str]:
    """Now and then an old map lies under the gold. `gone`: places the party has a map of, or dug up."""
    from dndllm26.game.charts import IN_A_CHEST, some_map

    return [*found, some_map(dice, gone)] if dice.random() < IN_A_CHEST else found


def _party(session: Session, campaign_id: int) -> list[Character]:
    return list(
        session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)  # type: ignore[arg-type]
        ).all()
    )


def _place(session: Session, campaign_id: int) -> str:
    from dndllm26.game.delves.run import room_name

    if room := room_name(session, campaign_id):
        return room  # an old place has more than one chest
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    return state.current_location if state else ""


def _events(session: Session, campaign_id: int, kind: str) -> list[tuple[int, dict[str, Any]]]:
    rows = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == kind)
        .order_by(col(GameEvent.id))
    ).all()
    return [(int(row.id or 0), json.loads(row.payload_json)) for row in rows]


def _told(session: Session, campaign_id: int, scenes: int = 3) -> str:
    return " ".join(
        session.exec(
            select(Turn.content)
            .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
            .order_by(col(Turn.id).desc())
            .limit(scenes)
        ).all()
    )


def _at_home(session: Session, campaign_id: int, place: str) -> bool:
    """The hero's own strongbox holds the hero's own money."""
    from dndllm26.game.holdings import owned

    name = place.casefold().removeprefix("the ")
    mine = [one.title.casefold().removeprefix("the ") for one, _bad in owned(session, campaign_id)]
    heroes = [member.name.split()[0].casefold() for member in _party(session, campaign_id)]
    return any(title in name for title in mine) or any(f"{one}'s" in name for one in heroes)


def _in_a_lair(
    session: Session, campaign_id: int, day: int, finds: list[dict[str, Any]]
) -> list[str]:
    """A dragon's gold: once for a thief, and the whole hoard for whoever has slain it."""
    from dndllm26.game import lairs
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.places import place_key

    owner = lairs.owner_of(session, campaign_id, _place(session, campaign_id))
    if active_encounter(session, campaign_id) or owner is None:
        return []
    place = place_key(_place(session, campaign_id))
    before = [one for one in finds if one["place"] == place and day - one["day"] < AGAIN_AFTER]
    whole = lairs.slain(session, campaign_id, owner)
    if any(one.get("lair") == "whole" for one in before) or (before and not whole):
        return []
    party = _party(session, campaign_id)
    level = max((member.level for member in party), default=1)
    dice = random.Random(f"{campaign_id}:{place}:{len(finds)}:hoard")
    return lairs.hoard(level, party, dice, whole=whole)


def lies_here(session: Session, campaign_id: int) -> list[str]:
    """What the chest in front of the hero holds, before anybody has opened it: the same every time it's
    asked. Nothing where the story has shown none, where one was opened lately, or where it's somebody's."""
    from dndllm26.game.clock import current_time
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.places import place_key
    from dndllm26.game.progression import settled

    place = _place(session, campaign_id)
    told = _told(session, campaign_id)
    if not re.search(rf"\b{CONTAINER}\b", told, re.I) or active_encounter(session, campaign_id):
        return []
    if settled(session, campaign_id) and not _NOBODYS.search(f"{told} {place}"):
        return []
    if _at_home(session, campaign_id, place):
        return []
    day = current_time(session, campaign_id)[0]
    finds = [one for _id, one in _events(session, campaign_id, FOUND)]
    if any(one["place"] == place_key(place) and day - one["day"] < AGAIN_AFTER for one in finds):
        return []
    party = _party(session, campaign_id)
    level = max((member.level for member in party), default=1)
    dice = random.Random(f"{campaign_id}:{place_key(place)}:{len(finds)}:find")
    small = any(day - one["day"] < SMALL_FOR for one in finds)
    from dndllm26.game.charts import used

    found = contents(level, party, dice, small=small)
    # Dice of its own: what else is in the chest doesn't depend on whether there's a map.
    lot = random.Random(f"{campaign_id}:{place_key(place)}:{len(finds)}:map")
    return found if small else with_a_map(found, lot, used(session, campaign_id))


def look_ahead(session: Session, campaign_id: int, action: str) -> None:
    """As the move comes in: what is in the chest it opens is settled before the GM says a word, so that
    the telling, the card and the pack all have the same. So is a trap in its lock. No commit."""
    from dndllm26.game import traps
    from dndllm26.game.places import place_key

    from dndllm26.game.campaigns import add_event

    from dndllm26.game import lairs
    from dndllm26.game.clock import current_time

    if lairs.plunders(action) or opens(action):
        finds = [one for _id, one in _events(session, campaign_id, FOUND)]
        day = current_time(session, campaign_id)[0]
        if inside := _in_a_lair(session, campaign_id, day, finds):
            owner = lairs.owner_of(session, campaign_id, _place(session, campaign_id))
            dead = owner is not None and lairs.slain(session, campaign_id, owner)
            kind = "whole" if dead else "robbed"
            add_event(session, campaign_id, AHEAD, {"items": inside, "lair": kind, "owner": owner})
            return
    from dndllm26.game.delves import run as delves

    looks = traps.looks_for_one(action)
    if delves.inside(session, campaign_id):
        inside = delves.treasure(session, campaign_id, action)
    else:
        inside = lies_here(session, campaign_id) if looks or opens(action) else []
    if not inside:
        return
    where = place_key(_place(session, campaign_id))
    count = len(_events(session, campaign_id, FOUND))
    if looks:
        told = traps.lies_in_wait(campaign_id, where, count)
    else:
        told = traps.needle(session, campaign_id, action, where, count)
        told = told and f"This has just happened as the hero opened it, tell it: {told}"
        add_event(session, campaign_id, AHEAD, {"items": inside})
    if told:
        add_event(session, campaign_id, TRAP, {"told": told})


def _ahead(session: Session, campaign_id: int, kind: str = AHEAD) -> dict[str, Any]:
    seen = _events(session, campaign_id, kind)
    told = _events(session, campaign_id, "dm_response") if seen else []
    return seen[-1][1] if seen and (not told or seen[-1][0] > told[-1][0]) else {}


def ahead(session: Session, campaign_id: int) -> list[str]:
    """What the move that is being told now opens."""
    return list(_ahead(session, campaign_id).get("items", []))


def trap_told(session: Session, campaign_id: int) -> str:
    """What the GM must know of the trap in this chest's lock while this move is told."""
    return str(_ahead(session, campaign_id, TRAP).get("told", ""))


def _moves(session: Session, campaign_id: int) -> int:
    return len(_events(session, campaign_id, "player_action"))


def _open(session: Session, campaign_id: int) -> tuple[int, dict[str, Any], list[str]] | None:
    """The find that is at hand, with what is left of it: one in this very place, however long ago it was
    opened (a chest left on a wreck is still there next week), or else the last one, for a few moves."""
    from dndllm26.game.clock import current_time
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.places import place_key

    finds = _events(session, campaign_id, FOUND)
    if not finds or active_encounter(session, campaign_id):
        return None
    gone: dict[int, list[str]] = {}
    for id_, one in _events(session, campaign_id, TAKEN):
        # Before 1.37 what was taken was always of the last find.
        of = one.get("find") or max((at for at, _find in finds if at < id_), default=0)
        gone.setdefault(int(of), []).extend(one["items"])
    here, day = place_key(_place(session, campaign_id)), current_time(session, campaign_id)[0]
    moves = _moves(session, campaign_id)
    in_reach = [
        (at, one) for at, one in reversed(finds)
        if one["place"] == here and day - one["day"] < AGAIN_AFTER
    ]  # fmt: skip
    if moves - finds[-1][1]["move"] <= LASTS:
        in_reach.append(finds[-1])
    for at, one in in_reach:
        if left := [item for item in one["items"] if item not in gone.get(at, [])]:
            return at, one, left
    return None


def open_find(session: Session, campaign_id: int) -> list[str]:
    """What the hero has found and not taken yet, while it's still at hand."""
    found = _open(session, campaign_id)
    return found[2] if found else []


def named(items: Iterable[str], level: int = 1) -> str:
    """ "24,000 gp, gemstones (worth about 5,000 gp), and an amulet of health"."""
    from dndllm26.game.gems import gem_worth

    said = []
    for item in items:
        coin = _coin(item)
        if coin and coin[1]:
            said.append(f"{coin[1]:,} {coin[0]}")
        elif worth := gem_worth(item, level):
            said.append(f"{item} (worth about {worth:,} gp)")
        else:
            said.append(item)
    return said[0] if len(said) == 1 else f"{', '.join(said[:-1])} and {said[-1]}" if said else ""


def find_view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    """The card beside the story: what's here for the taking."""
    from dndllm26.game.gems import gem_worth
    from dndllm26.game.treasury import describe

    items = open_find(session, campaign_id)
    if not items:
        return None
    level = max((member.level for member in _party(session, campaign_id)), default=1)
    return {
        "items": [
            {"item": item, "name": named([item], level).partition(" (worth")[0],
             "note": describe(item) or (f"worth about {worth:,} gp"
                                        if (worth := 0 if _coin(item) else gem_worth(item, level)) else "")}
            for item in items
        ]
    }  # fmt: skip


# --- Taking it --------------------------------------------------------------------------------------


def take(
    session: Session, campaign_id: int, items: Sequence[str] | None = None, *, shares: int = 1,
    in_words: bool = False,
) -> str:  # fmt: skip
    """Put what was found in the hero's pack. Returns the line for the story. Commits unless it's part
    of a move."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.progression import playable_campaign

    playable_campaign(session, campaign_id)
    found = _open(session, campaign_id)
    chosen = [item for item in (found[2] if found else []) if items is None or item in items]
    party = _party(session, campaign_id)
    hero = next((member for member in party if member.role == "protagonist"), None)
    if not chosen or hero is None or found is None:
        raise ConflictError("There's nothing left here to take.")
    mine = []
    for item in chosen:
        coin = _coin(item)
        if shares > 1 and coin and coin[1]:
            mine.append(f"{max(1, coin[1] // shares)} {coin[0]}")
        else:
            mine.append(item)
    hero.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(hero.inventory_json or "[]"), mine, []),
        ensure_ascii=False,
    )
    session.add(hero)
    add_event(
        session, campaign_id, TAKEN, {"items": chosen, "told": not in_words, "find": found[0]}
    )
    if found[1].get("lair") == "robbed" and found[1].get("owner"):
        from dndllm26.game.lairs import robbed

        gold = sum(coin[1] or 0 for item in chosen if (coin := _coin(item)))
        robbed(session, campaign_id, found[1]["owner"], gold, _place(session, campaign_id))
    line = f"{hero.name} takes {named(mine, hero.level)}."
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    session.flush()
    _hunt_is_over(session, campaign_id, found[1], [one for one in found[2] if one not in chosen])
    if not in_words:
        session.commit()
    return line


_LOOKS_INTO = re.compile(
    r"^(?:investigate|search|explore|examine|look into|salvage|check out|inspect|loot)\b", re.I
)
_FOR_GOLD = re.compile(r"\b(?:treasure|hoard|gold|riches|cache|chests?)\b", re.I)


def _hunt_is_over(
    session: Session, campaign_id: int, find: dict[str, Any], left: Sequence[str]
) -> None:
    """ "Investigate the wreck", "The Dragon's Treasure": with the gold in the bag, that is done. Jobs and the
    adventure's own quests end when somebody hears of it. No commit."""
    from dndllm26.game.adventure_store import is_story_quest
    from dndllm26.game.jobs import open_jobs
    from dndllm26.game.progression import finish_quest

    campaign = session.get(Campaign, campaign_id)
    if campaign is None or any(_coin(item) for item in left):
        return

    def stems(text: str) -> set[str]:
        return {word[:5] for word in re.findall(r"[a-z]{4,}", text.casefold())}

    here = stems(f"{_place(session, campaign_id)} {find['place']}") - {"hidde", "cache", "treas"}
    owner = {"drago", "wyrm"} if find.get("lair") else set()
    jobs = {str(one["title"]) for one in open_jobs(session, campaign_id)}
    for quest in session.exec(
        select(Quest).where(Quest.campaign_id == campaign_id, Quest.status == "active")
    ).all():
        if quest.title in jobs or is_story_quest(session, campaign_id, quest.title):
            continue
        title, gold = stems(quest.title), _FOR_GOLD.search(quest.title)
        if (here & title and (gold or _LOOKS_INTO.search(quest.title))) or (gold and owner & title):
            finish_quest(session, campaign, quest)


def _meant(action: str, items: Sequence[str]) -> list[str]:
    """Which of the finds a move takes: all of them, or the ones it names."""
    said = _aside(action).casefold()
    if _ALL.search(said) or re.search(rf"\b{CONTAINER}\b", said):
        return list(items)
    out = []
    for item in items:
        nouns = [word for word in re.findall(r"[a-z]{4,}", item.casefold())]
        if any(re.search(rf"\b{re.escape(word)}s?\b", said) for word in nouns) or any(
            is_one(item) and re.search(rf"\b(?:{words})\b", said) for words, is_one in _KINDS
        ):
            out.append(item)
    if len(out) >= 2 and len(re.findall(r"\bthe\b|\bevery\b|,", said)) >= 3:
        return list(items)  # "the coins, the jewels, the amulet and every scroll": the lot
    return out


_OF_THE_FIND = re.compile(
    rf"\b(?:{CONTAINER}|treasure|loot|what (?:i|we) found|the find|the rest of it)\b", re.I
)


def _taking(action: str) -> str:
    """The parts of a move in which something is taken, with what is added to them: "I put the gold in
    my bag. And the gems." Not "Tam Weir gets 1,600 gold: load salt on my barges"."""
    parts, on = [], False
    for part in re.split(r"(?<=[.!?;:])\s+", _aside(action)):
        on = bool(_TAKES.search(part)) or (
            on and re.match(r"(?:and|also|plus|then)\b", part, re.I) is not None
        )
        if on:
            parts.append(part)
    return " ".join(parts)


def _at_hand(session: Session, campaign_id: int) -> bool:
    from dndllm26.game.places import place_key

    found = _open(session, campaign_id)
    return found is not None and place_key(_place(session, campaign_id)) == found[1]["place"]


def take_in_words(session: Session, campaign_id: int, action: str) -> str:
    """ "I put it all in my bag": it's in the bag. Returns what the GM should know. No commit."""
    here = open_find(session, campaign_id)
    said = _taking(action) if here else ""
    if not said or _NOT.search(said):
        return ""
    if not _at_hand(session, campaign_id) and not _OF_THE_FIND.search(said):
        return ""  # in town by now, and loading salt for 1,600 gold: that's another matter
    chosen = _meant(said, here)
    if not chosen and re.search(r"\b(?:it|them)\b", said, re.I):
        chosen = list(here)
    if not chosen:
        return ""
    line = take(session, campaign_id, chosen, shares=_shares(action), in_words=True)
    session.flush()
    return (
        f"{line} It is in the pack now, all of it: no test, no second thoughts, and nothing of it turns out "
        "to be missing. Tell of it in a sentence, and then of what happens next."
    )


# --- In the scene -----------------------------------------------------------------------------------


def find_line(action: str, inside: str, here: str, *, failed: bool = False) -> str:
    """For the GM: what the hero sees as the lid comes up, or what is still lying there."""
    if failed:
        return ""
    from dndllm26.game.lairs import plunders

    if inside and plunders(action) and not opens(action):
        return (
            f"This is what the hero gets of it, exactly, and it is in their bags now: {inside}. Name these once, by these "
            "names and with these sums. If the owner of the hoard is alive, more gold stays behind than they can carry, and a "
            "dragon always knows, to the coin, what it has: let the scene end with a hint of that."
        )
    if inside:  # it's only known while this very move opens it, whatever the thing is called
        return (
            f"The hero gets it open, and this is in it, exactly, and nothing else of worth: {inside}. Name each of "
            "these once, by these names and with these sums. It lies there until the hero says that they take it. "
            "Whoever led them here may ask for a share."
        )
    if here:
        return f"Found here and not taken yet: {here}. Nobody else has touched it."
    return ""


def _is_treasure(item: str, finds: Sequence[str]) -> bool:
    """Whether a line of the scene's finds is only the treasure told again: coins, stones, the amulet."""
    from dndllm26.game.gems import gem_worth
    from dndllm26.game.treasury import identify

    parsed = parse_entry(item)
    name = (parsed[0] if parsed else item).casefold()
    if _coin(item) is not None or gem_worth(name) or identify(name):
        return True
    if re.search(rf"\b(?:{CONTAINER}|{_FINERY})\b", name):
        return True
    words = {word for find in finds for word in re.findall(r"[a-z]{4,}", find.casefold())}
    return bool(words & set(re.findall(r"[a-z]{4,}", name)))


_YOU_TAKE = re.compile(
    r"\byou (?:\w+ ){0,3}?(?:gather|take|grab|pocket|scoop|collect|stuff|pack|slip|secure|haul|carry|load|stow|fill)\w*\b"
    r"[^.!?]{0,60}\b(?:treasures?|everything|it all|all of it|contents|wealth|riches|loot|hoard|gold and)\b", re.I,
)  # fmt: skip


def _taken_by_the_scene(
    session: Session, campaign_id: int, gained: list[str], told: str
) -> list[str]:
    """The story puts treasure in the pack by itself, after a fight, say: then it's the treasure that
    lies here, and not a second one. Returns what else the scene gives. No commit."""
    here = open_find(session, campaign_id)
    coins = {coin for item in here if (coin := _coin(item))}

    def from_here(item: str) -> bool:
        coin = _coin(item)
        return (coin[1] is None or coin in coins) if coin else _is_treasure(item, here)

    given = [item for item in gained if from_here(item)] if here else []
    if not given:
        return gained
    chosen = list(here) if _YOU_TAKE.search(told) else _meant(" and ".join(given), here)
    if any(_coin(item) for item in given):
        chosen += [item for item in here if _coin(item) and item not in chosen]
    if chosen:
        take(session, campaign_id, chosen, in_words=True)
        session.flush()
    return [item for item in gained if item not in given]


def lay_open(session: Session, campaign_id: int, items: Sequence[str], **more: Any) -> None:
    """It lies open here, for the taking. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import current_time
    from dndllm26.game.places import place_key

    add_event(session, campaign_id, FOUND, {
        "items": list(items), "place": place_key(_place(session, campaign_id)),
        "day": current_time(session, campaign_id)[0], "move": _moves(session, campaign_id), **more,
    })  # fmt: skip
    session.flush()


def settle(
    session: Session, campaign_id: int, said: str, gained: Sequence[str], *, failed: bool, told: str = "",
) -> list[str]:  # fmt: skip
    """After a scene: a chest that was opened is written down, and what the scene says of its gold
    again isn't counted twice. Returns what the scene still gives. No commit."""
    kept = list(gained)
    taken = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == TAKEN)
        .order_by(col(GameEvent.id).desc())
    ).first()
    if taken is not None and not (facts := json.loads(taken.payload_json)).get("told"):
        taken.payload_json = json.dumps({**facts, "told": True})
        session.add(taken)
        kept = [item for item in kept if not _is_treasure(item, facts["items"])]
    lying = _ahead(session, campaign_id)
    inside = list(lying.get("items", []))
    if not failed and not inside:
        kept = _taken_by_the_scene(session, campaign_id, kept, told)
    if failed or not inside:
        return kept
    whose = {"lair": lying["lair"], "owner": lying["owner"]} if lying.get("lair") else {}
    lay_open(session, campaign_id, inside, **whose)
    kept = [item for item in kept if not _is_treasure(item, inside)]
    aside = _aside(said)
    level = max((member.level for member in _party(session, campaign_id)), default=1)
    from dndllm26.game import lairs

    helps_himself = bool(lying.get("lair")) and lairs.plunders(said)
    if helps_himself or (_TAKES.search(aside) and not _NOT.search(aside) and _ALL.search(aside)):
        take(session, campaign_id, shares=_shares(said), in_words=True)
        session.flush()
    else:
        session.add(Turn(
            campaign_id=campaign_id, speaker="System",
            content=f"Here for the taking: {named(inside, level)}. Say what you take, or use the card.",
        ))  # fmt: skip
    return kept
