"""The special rooms a bastion can have, and what may be asked of the people who work there.

The rooms, their levels, orders, sums and times follow the 2024 Dungeon Master's Guide; the
wording is our own. What a room makes comes out of the lists the rest of the game already uses,
so everything that arrives in the pack works like bought or found gear.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache

from dndllm26.db.models import Character
from dndllm26.game.hoard import treasure_pool
from dndllm26.game.scrolls import SCROLLS, label, scroll_name, spell_level
from dndllm26.game.skills import SKILL_ABILITIES
from dndllm26.game.treasury import identify

FOUNDED_AT = 5
SLOTS = ((17, 6), (13, 5), (9, 4), (5, 2))
WEEK = 7
ARCANE = frozenset({"Bard", "Sorcerer", "Warlock", "Wizard"})
HOLY = frozenset({"Cleric", "Druid", "Paladin", "Ranger"})
# What a crafted magic item takes: its material in gold, and days of work.
CRAFTING = {"common": (50, 7), "uncommon": (200, 10)}
CASTING = {1: (25, 7), 2: (100, 7), 3: (150, 7)}


@dataclass(frozen=True)
class Room:
    key: str
    name: str
    level: int
    order: str  # craft, empower, harvest, recruit, research, trade
    what: str
    always: str = ""  # what it does without being asked
    needs: frozenset[str] = frozenset()
    needs_text: str = ""


@dataclass(frozen=True)
class Choice:
    key: str
    label: str
    cost: int = 0  # gold, paid when the order is given
    days: int = WEEK
    gives: tuple[str, ...] = ()  # what arrives in the pack
    ask: str = ""  # what the player has to add in words


def _room(key: str, name: str, level: int, order: str, what: str, **more: object) -> Room:
    return Room(key, name, level, order, what, **more)  # type: ignore[arg-type]


ROOMS: tuple[Room, ...] = (
    _room("arcane_study", "Arcane Study", 5, "craft",
          "A quiet room for magic. Makes a spellbook or an arcane focus, and from level 9 magic "
          "wands, rings, rods and staffs.", needs=ARCANE, needs_text="a spellcaster with an arcane focus"),
    _room("armory", "Armory", 5, "trade",
          "Stocks arms for your defenders. When the bastion is attacked they fall less often, and "
          "the stock is used up."),
    _room("barrack", "Barrack", 5, "recruit",
          "Sleeps twelve. Four new defenders sign on each time you ask."),
    _room("garden", "Garden", 5, "harvest",
          "Grows flowers to sell, food, herbs or poison."),
    _room("library", "Library", 5, "research",
          "Looks something up. A week later you learn up to three true things about it."),
    _room("sanctuary", "Sanctuary", 5, "craft",
          "A place of prayer or old wood. Makes a holy symbol or a druidic focus.", needs=HOLY,
          needs_text="a spellcaster with a holy symbol or druidic focus"),
    _room("smithy", "Smithy", 5, "craft",
          "Forges weapons and armor at half the price, and from level 9 magic ones."),
    _room("storehouse", "Storehouse", 5, "trade",
          "Buys goods cheaply and sells them at a profit: a tenth more at level 5, a fifth at 9, "
          "half as much again at 13 and double at 17."),
    _room("workshop", "Workshop", 5, "craft",
          "Makes adventuring gear at half the price, and from level 9 wondrous items.",
          always="A short rest here gives you Inspiration, once between long rests."),
    _room("gaming_hall", "Gaming Hall", 9, "trade",
          "Runs the tables for a week. The house wins; how much is up to the dice."),
    _room("greenhouse", "Greenhouse", 9, "harvest",
          "Rare plants under glass. Grows what a potion of greater healing needs."),
    _room("laboratory", "Laboratory", 9, "craft",
          "Brews alchemist's fire, acid and antitoxin at half the price."),
    _room("sacristy", "Sacristy", 9, "craft",
          "Blesses holy water, and makes magic cloaks, amulets and the like.", needs=HOLY,
          needs_text="a spellcaster with a holy symbol or druidic focus",
          always="A short rest here gives back one spell slot of 5th level or lower, once between "
          "long rests."),
    _room("scriptorium", "Scriptorium", 9, "craft",
          "Copies out a spell scroll of 1st, 2nd or 3rd level."),
    _room("stable", "Stable", 9, "trade",
          "Buys horses and sells them on: a fifth more at level 9, half as much again at 13 and "
          "double at 17."),
    _room("teleportation_circle", "Teleportation Circle", 9, "recruit",
          "Invites a friendly spellcaster, who may come and cast one spell for you."),
    _room("theater", "Theater", 9, "empower",
          "Two weeks of rehearsals and a show. If it goes well you carry a theater die, rolled for "
          "you when a check or save just misses."),
    _room("training_area", "Training Area", 9, "empower",
          "A week with a trainer. You are proficient in a skill of your choice for the next seven "
          "days."),
    _room("trophy_room", "Trophy Room", 9, "research",
          "Tells you about a creature or an old story, or turns up a trinket with some magic in it."),
    _room("archive", "Archive", 13, "research",
          "Old maps and forbidden books. You learn the truth behind a legend: a famous person, "
          "place or thing."),
    _room("meditation_chamber", "Meditation Chamber", 13, "empower",
          "Steadies the house and you. The next week at the bastion goes better than it might, and "
          "you have advantage on two kinds of saving throw for seven days."),
    _room("menagerie", "Menagerie", 13, "recruit",
          "Up to four beasts that fight for the bastion like defenders."),
    _room("observatory", "Observatory", 13, "empower",
          "Seven nights at the glass. Something may look back, and leave you a charm.",
          needs=ARCANE | HOLY, needs_text="a spellcaster"),
    _room("pub", "Pub", 13, "research",
          "Your people listen at every table. You learn what is really going on within ten miles."),
    _room("reliquary", "Reliquary", 13, "harvest",
          "Yields a talisman: a diamond fit for the magic that brings back the dead.", needs=HOLY,
          needs_text="a spellcaster with a holy symbol or druidic focus"),
    _room("demiplane", "Demiplane", 17, "empower",
          "A door to a place outside the world. For seven days a long rest at home gives temporary "
          "hit points equal to five times your level.", needs=ARCANE, needs_text="a spellcaster "
          "with an arcane focus"),
    _room("guildhall", "Guildhall", 17, "recruit",
          "A guild that answers to you. Set it to work and it brings in 500 gp a week."),
    _room("sanctum", "Sanctum", 17, "empower",
          "Rites for your sake. For seven days every long rest, wherever you are, gives temporary "
          "hit points equal to your level.", needs=HOLY, needs_text="a spellcaster with a holy "
          "symbol or druidic focus"),
    _room("war_room", "War Room", 17, "recruit",
          "Up to ten lieutenants. Each one makes an attack on the bastion weaker."),
)  # fmt: skip
BY_KEY = {room.key: room for room in ROOMS}
KINDS = (
    "House",
    "Inn",
    "Tower",
    "Keep",
    "Manor",
    "Farm",
    "Temple",
    "Guild house",
    "Ship",
    "Hideout",
)
# Ordinary rooms: gold and days. They earn nothing; they are what makes it a home.
PLAIN_ROOMS = ("Bedroom", "Courtyard", "Dining room", "Kitchen", "Parlor", "Storage", "Bathhouse",
               "Wine cellar", "Treasure vault", "Ballroom")  # fmt: skip
SIZES = {"cramped": (500, 20), "roomy": (1000, 45), "vast": (3000, 125)}
WALLS = (10_000, 60)
BEASTS = {"black bear": 500, "dire wolf": 1000, "lion": 1000, "brown bear": 1000, "owlbear": 3500}
MOST_DEFENDERS, MOST_BEASTS, MOST_LIEUTENANTS = 12, 4, 10


def slots_at(level: int) -> int:
    return next((count for reached, count in SLOTS if level >= reached), 0)


def goods_limit(level: int) -> int:
    return 5000 if level >= 13 else 2000 if level >= 9 else 500


def markup(level: int) -> float:
    """What the storehouse and the stable add when they sell."""
    return 2.0 if level >= 17 else 1.5 if level >= 13 else 1.2 if level >= 9 else 1.1


def theater_die(level: int) -> str:
    return "1d10" if level >= 17 else "1d8" if level >= 13 else "1d6"


def fits(room: Room, hero: Character) -> str:
    """Why this hero can't have the room yet, or ''."""
    if hero.level < room.level:
        return f"From level {room.level}."
    if room.needs and hero.character_class not in room.needs:
        return f"Needs {room.needs_text}."
    return ""


@lru_cache(maxsize=16)
def _magic(kinds: frozenset[str]) -> tuple[Choice, ...]:
    """Common and uncommon magic items of these kinds, to be made."""
    made = []
    for rarity, (cost, days) in CRAFTING.items():
        for name in treasure_pool(rarity):
            item = identify(name)
            if item is not None and item.kind in kinds:
                label_ = f"{item.name[0].upper()}{item.name[1:]} ({rarity})"
                made.append(Choice(f"magic:{item.name}", label_, cost, days, (item.name,)))
    return tuple(sorted(made, key=lambda choice: choice.label.casefold()))


@lru_cache(maxsize=1)
def _smithed() -> tuple[Choice, ...]:
    """Magic arms and armour a smith can make: uncommon ones, by the names the game knows."""
    from dndllm26.game.market import STOCK

    cost, days = CRAFTING["uncommon"]
    named = [f"+1 {name}" for name, _price, shelf, _n in STOCK if shelf == "Weapons"]
    named += ["+1 shield", "mithral chain shirt", "adamantine chain mail", "adamantine plate armor"]
    made = []
    for name in named:
        item = identify(name)
        if item is not None and item.rarity == "uncommon":
            made.append(Choice(f"magic:{name}", f"{name[0].upper()}{name[1:]} (uncommon)",
                               cost, days, (name,)))  # fmt: skip
    return tuple(made)


@lru_cache(maxsize=4)
def _gear(shelves: frozenset[str]) -> tuple[Choice, ...]:
    """Market goods made in-house: half the price, a week for every 70 gp of it."""
    from dndllm26.game.market import STOCK

    made = []
    for name, copper, shelf, bundle in STOCK:
        if shelf in shelves and name != "diamond":
            gold = copper / 100
            days = max(WEEK, -(-round(gold) // 10))
            packed = f"{name} ({bundle})" if bundle > 1 else name
            made.append(Choice(f"gear:{name}", packed[0].upper() + packed[1:],
                               max(1, round(gold / 2)), days, (packed,)))  # fmt: skip
    return tuple(made)


@lru_cache(maxsize=1)
def _scrolls() -> tuple[Choice, ...]:
    """Spells of the cleric's and the wizard's lists."""
    from dndllm26.game.spell_lists import class_list

    listed = {*class_list("Cleric"), *class_list("Wizard")}
    return tuple(
        Choice(f"scroll:{spell}", f"{label(spell)} (level {spell_level(spell)})",
               *CASTING[spell_level(spell)], (scroll_name(spell),))
        for spell in sorted(SCROLLS, key=lambda key: (spell_level(key), key))
        if spell_level(spell) in CASTING and spell in listed
    )  # fmt: skip


def choices_for(
    room: Room, hero: Character, state: dict, trained: Sequence[str] = ()
) -> tuple[Choice, ...]:
    """What may be asked of a room right now."""
    level, key = hero.level, room.key
    if key == "arcane_study":
        plain = (Choice("focus", "An arcane focus", 0, 7, ("arcane focus",)),
                 Choice("book", "A blank spellbook", 10, 7, ("blank spellbook",)))  # fmt: skip
        return plain + (_magic(frozenset({"wand", "staff", "ring", "book"})) if level >= 9 else ())
    if key == "armory":
        if state.get("armed"):
            return ()
        each = 50 if any(one["key"] == "smithy" for one in state["special"]) else 100
        return (Choice("stock", "Stock the armory", each * (1 + state["defenders"])),)
    if key == "barrack":
        room_left = MOST_DEFENDERS - state["defenders"]
        return (Choice("defenders", f"{min(4, room_left)} new defenders"),) if room_left > 0 else ()
    if key == "garden":
        return (Choice("flowers", "Flowers and perfume, sold for 50 gp"),
                Choice("food", "Food: 100 days of rations", 0, 7, ("rations (100)",)),
                Choice("herbs", "Herbs: a healing potion", 0, 7, ("healing potion",)),
                Choice("kits", "Herbs: 10 healer's kits", 0, 7, ("healer's kit (10)",)),
                Choice("poison", "Poison garden: 2 antitoxins", 0, 7, ("antitoxin (2)",)))  # fmt: skip
    if key in {"library", "archive"}:
        return (Choice("topic", "Look something up", ask="What do you want to know about?"),)
    if key == "sanctuary":
        focus = "druidic focus" if hero.character_class in {"Druid", "Ranger"} else "holy symbol"
        return (Choice("symbol", f"A {focus}", 0, 7, (focus,)),)
    if key == "smithy":
        magic = _smithed() if level >= 9 else ()
        return _gear(frozenset({"Weapons", "Armour"})) + magic
    if key == "workshop":
        magic = _magic(frozenset({"wondrous"})) if level >= 9 else ()
        return _gear(frozenset({"Supplies"})) + magic
    if key == "storehouse":
        goods = int(state.get("goods", 0))
        if goods:
            return (Choice("sell", f"Sell the goods for {round(goods * markup(level)):,} gp"),)
        most = goods_limit(level)
        return tuple(Choice(f"buy:{sum_}", f"Buy goods for {sum_:,} gp", sum_)
                     for sum_ in dict.fromkeys((most, most // 2, most // 5)))  # fmt: skip
    if key == "stable":
        herd = int(state.get("horses", 0))
        if herd:
            worth = round(herd * 75 * markup(level))
            return (Choice("sell", f"Sell the {herd} horses for {worth:,} gp"),)
        return (Choice("buy:3", "Buy 3 riding horses", 225),)
    if key == "gaming_hall":
        return (Choice("tables", "Open the tables for a week"),)
    if key == "greenhouse":
        return (
            Choice("herbs", "A potion of greater healing", 0, 7, ("potion of greater healing",)),
        )
    if key == "laboratory":
        return (Choice("fire", "Alchemist's fire", 25, 7, ("alchemist's fire",)),
                Choice("acid", "A vial of acid", 13, 7, ("vial of acid",)),
                Choice("antitoxin", "Antitoxin", 25, 7, ("antitoxin",)))  # fmt: skip
    if key == "sacristy":
        return (Choice("water", "Holy water", 0, 7, ("holy water",)),) + _magic(
            frozenset({"wondrous"})
        )
    if key == "scriptorium":
        return _scrolls()
    if key == "teleportation_circle":
        return (Choice("visitor", "Invite a spellcaster"),)
    if key == "theater":
        return (Choice("show", "Put on a show", 0, 14),)
    if key == "training_area":
        known = {skill.casefold() for skill in trained}
        return tuple(Choice(f"skill:{skill}", f"Train in {skill}") for skill in sorted(SKILL_ABILITIES)
                     if skill.casefold() not in known)  # fmt: skip
    if key == "trophy_room":
        return (Choice("topic", "Look up a creature or an old story", ask="Which one?"),
                Choice("trinket", "Search for a trinket"))  # fmt: skip
    if key == "meditation_chamber":
        return (Choice("peace", "A week of stillness"),)
    if key == "menagerie":
        if state.get("beasts", 0) >= MOST_BEASTS:
            return ()
        return tuple(Choice(f"beast:{name}", f"A {name}" if name[0] != "o" else f"An {name}", cost)
                     for name, cost in BEASTS.items())  # fmt: skip
    if key == "observatory":
        return (Choice("stars", "Watch the sky for seven nights"),)
    if key == "pub":
        return (Choice("ears", "Hear what's going on"),)
    if key == "reliquary":
        return (Choice("talisman", "A diamond talisman", 0, 7, ("diamond",)),)
    if key == "demiplane":
        return (Choice("resilience", "Wrap yourself in its magic"),)
    if key == "guildhall":
        return (Choice("work", "Set the guild to work: 500 gp"),)
    if key == "sanctum":
        return (Choice("rites", "Hold the rites"),)
    if key == "war_room":
        if state.get("lieutenants", 0) >= MOST_LIEUTENANTS:
            return ()
        return (Choice("lieutenant", "Recruit a lieutenant"),)
    return ()
