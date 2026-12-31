"""Magic items to be opened, planted, torn, read or drawn from between fights (2024 rules): the deck
whose cards change a life, a bag of beans, a robe covered in patches, a manual for a golem, and rings
that hold a friend's spell.

`use` does it and returns the line for the story; `choices` says what there is to choose from first.
What a card leaves behind is kept on the hero's sheet under FATED, and works from there.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Quest, WorldState
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.inventory import COIN_VALUES, apply_inventory_changes, parse_entry
from dndllm26.game.treasury import Item, carried, identify
from dndllm26.game.wondrous import STORED, charges_left, lose, spend_charge

FATED = "fated"  # on the sheet: what the cards have done, for good or for a while
RETINUE = "retinue"  # on the sheet: a golem, a knight; whoever serves this hero for good
LUCKY_DAYS = 3
ABILITIES = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")

# --- The mysterious deck --------------------------------------------------------------------------

# card -> its last number on the d100 of the small deck (0: not in it) and of the full one.
CARDS: tuple[tuple[str, int, int], ...] = (
    ("Balance", 0, 5), ("Comet", 0, 10), ("Donjon", 0, 14), ("Euryale", 8, 18), ("Fates", 0, 23),
    ("Flames", 16, 27), ("Fool", 0, 31), ("Gem", 0, 36), ("Jester", 24, 41), ("Key", 32, 46),
    ("Knight", 40, 51), ("Moon", 48, 56), ("Puzzle", 0, 60), ("Rogue", 56, 64), ("Ruin", 64, 68),
    ("Sage", 0, 73), ("Skull", 72, 77), ("Star", 80, 82), ("Sun", 88, 87), ("Talons", 0, 91),
    ("Throne", 96, 96), ("Void", 100, 100),
)  # fmt: skip
GONE = frozenset({"Fool", "Jester"})  # these leave the deck once drawn
LAST = frozenset({"Donjon", "Void"})  # nobody draws after these
KNIGHTS = (
    "Ser Aldith Varr",
    "Ser Osric Penhallow",
    "Ser Maren Tol",
    "Ser Bastian Crowe",
    "Ser Ysolde Wick",
)
PRIME = {"Barbarian": "strength", "Bard": "charisma", "Cleric": "wisdom", "Druid": "wisdom",
         "Fighter": "strength", "Monk": "dexterity", "Paladin": "strength", "Ranger": "dexterity",
         "Rogue": "dexterity", "Sorcerer": "charisma", "Warlock": "charisma", "Wizard": "intelligence"}  # fmt: skip


def _sheet(hero: Character) -> dict[str, Any]:
    return dict(json.loads(hero.resources_json or "{}"))


def _write(hero: Character, sheet: dict[str, Any]) -> None:
    hero.resources_json = json.dumps(sheet)


def fated(hero: Character) -> dict[str, Any]:
    if '"fated"' not in (hero.resources_json or ""):
        return {}
    return dict(_sheet(hero).get(FATED) or {})


def _mark(hero: Character, **facts: Any) -> None:
    sheet = _sheet(hero)
    sheet[FATED] = {**(sheet.get(FATED) or {}), **facts}
    _write(hero, sheet)


def _pack(hero: Character, gained: list[str], lost: list[str] | None = None) -> None:
    hero.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(hero.inventory_json or "[]"), gained, lost or []),
        ensure_ascii=False,
    )


def _day(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


def luck_today(hero: Character) -> str:
    """'jester' for the three days after that card, 'fool' for the three after the other, or ''."""
    held = fated(hero)
    if not (held.get("jester") or held.get("fool")):
        return ""
    from sqlalchemy.orm import object_session

    session = object_session(hero)
    today = _day(session, hero.campaign_id) if session else 0  # type: ignore[arg-type]
    good, bad = today < int(held.get("jester") or 0), today < int(held.get("fool") or 0)
    return "" if good == bad else "jester" if good else "fool"


def _draw(roll: int, full: bool) -> str:
    return next(card for card, small, large in CARDS if roll <= (large if full else small))


def _prime(hero: Character) -> str:
    own = PRIME.get(hero.character_class, "strength")
    if own == "strength" and int(hero.dexterity) > int(hero.strength):
        return "dexterity"
    return own


def _raise(hero: Character, ability: str, by: int, most: int) -> str:
    before = int(getattr(hero, ability))
    after = max(before, min(most, before + by)) if by > 0 else max(1, before + by)
    setattr(hero, ability, after)
    return f"{ability.title()} {before} → {after}"


def draw_cards(
    session: Session, hero: Character, count: int, dice: RandomSource | None
) -> list[str]:
    """Draw this many cards, one after another, and take what comes."""
    sheet = _sheet(hero)
    deck = dict(sheet.get("deck") or {})
    if "full" not in deck:
        deck = {"full": roll_formula("1d100", random_source=dice).total > 75, "gone": []}
    told = []
    while count > 0:
        count -= 1
        while True:
            card = _draw(roll_formula("1d100", random_source=dice).total, bool(deck["full"]))
            if card not in deck["gone"]:
                break
        if card in GONE:
            deck["gone"].append(card)
        if card == "Fool":
            count += 1  # the Fool doesn't count
        told.append(f"{card}. {_EFFECTS[card](session, hero, dice)}")
        if card in LAST:
            break
    sheet = _sheet(hero)
    sheet["deck"] = deck
    _write(hero, sheet)
    _mark(hero, drawn=True)
    return told


def _balance(session: Session, hero: Character, dice: RandomSource | None) -> str:
    up = _prime(hero)
    down = min((one for one in ABILITIES if one not in {up, "constitution"} and int(getattr(hero, one)) > 5),
               key=lambda one: int(getattr(hero, one)), default="")  # fmt: skip
    if not down:
        return "The scales don't move."
    return f"One pan rises and the other falls: {_raise(hero, up, 2, 22)}, {_raise(hero, down, -2, 30)}."


def _comet(session: Session, hero: Character, dice: RandomSource | None) -> str:
    _mark(hero, comet="waiting")
    return "Win your next fight on your own feet, and for a year death will find you hard to keep hold of."


def _elsewhere(session: Session, hero: Character, where: str) -> None:
    state = session.exec(
        select(WorldState).where(WorldState.campaign_id == hero.campaign_id)
    ).first()
    if state is not None:
        state.current_location = where
        session.add(state)


def _quest(session: Session, hero: Character, title: str, objective: str) -> None:
    session.add(
        Quest(campaign_id=hero.campaign_id, title=title, objective=objective, milestone_reward=1)
    )


def _donjon(session: Session, hero: Character, dice: RandomSource | None) -> str:
    _elsewhere(session, hero, "A Sphere of Nothing Between the Worlds")
    _quest(
        session,
        hero,
        "The Donjon",
        "Get out of the sphere, or be found by somebody who is looking.",
    )
    return f"{hero.name} is gone. There is a sphere somewhere between the worlds, and they are in it, and no magic finds it."


def _euryale(session: Session, hero: Character, dice: RandomSource | None) -> str:
    _mark(hero, euryale=True)
    return "The face on the card opens its eyes. A curse: 2 less on every saving throw, until a god or the Fates lift it."


def _fates(session: Session, hero: Character, dice: RandomSource | None) -> str:
    if fated(hero).get("euryale"):
        _mark(hero, euryale=False)
        return "The threads come undone and weave themselves again, without the curse of Euryale in them."
    _mark(hero, fates=int(fated(hero).get("fates") or 0) + 1)
    return (
        "A thread to hold on to: the next thing that would strike you down will not have happened."
    )


def _flames(session: Session, hero: Character, dice: RandomSource | None) -> str:
    _mark(hero, flames=True)
    _quest(
        session,
        hero,
        "The Devil in the Cards",
        "A devil has learned your name and means to ruin you. One of you has to die.",
    )
    return "Far below, something with horns says your name slowly, to get it right. A devil is your enemy now."


def _fool(session: Session, hero: Character, dice: RandomSource | None) -> str:
    _mark(hero, fool=_day(session, hero.campaign_id) + LUCKY_DAYS)
    return "Three days of disadvantage on everything. Draw another."


def _jester(session: Session, hero: Character, dice: RandomSource | None) -> str:
    _mark(hero, jester=_day(session, hero.campaign_id) + LUCKY_DAYS)
    return "Three days of advantage on everything."


def _gem(session: Session, hero: Character, dice: RandomSource | None) -> str:
    _pack(hero, ["star ruby (50)"])
    return "Fifty star rubies rattle onto the floor, 1,000 gp each."


def _key(session: Session, hero: Character, dice: RandomSource | None) -> str:
    from dndllm26.game.hoard import gear_for
    from dndllm26.game.weapons import WEAPON_DICE
    from dndllm26.game.treasury import base_name

    roll = roll_formula("1d10", random_source=dice).total
    for rarity in ("legendary", "very rare", "rare")[0 if roll == 10 else 1 if roll > 6 else 2 :]:
        found = [name for name in gear_for(hero, rarity) if base_name(name) in WEAPON_DICE]
        if found:
            weapon = found[roll_formula(f"1d{len(found)}", random_source=dice).total - 1]
            _pack(hero, [weapon])
            return f"There is a weight at your side that wasn't there: a {weapon}."
    _pack(hero, ["+2 longsword"])
    return "There is a weight at your side that wasn't there: a +2 longsword."


def _knight(session: Session, hero: Character, dice: RandomSource | None) -> str:
    name = KNIGHTS[roll_formula(f"1d{len(KNIGHTS)}", random_source=dice).total - 1]
    enlist(hero, "knight", name)
    return f"{name} steps out of the air, kneels, and swears to follow {hero.name} until death."


def _moon(session: Session, hero: Character, dice: RandomSource | None) -> str:
    wishes = roll_formula("1d3", random_source=dice).total
    _mark(hero, wishes=int(fated(hero).get("wishes") or 0) + wishes)
    return f"{wishes} wish{'es' if wishes > 1 else ''}, to be spoken whenever you like (cast Wish)."


def _puzzle(session: Session, hero: Character, dice: RandomSource | None) -> str:
    down = "wisdom" if _prime(hero) == "intelligence" else "intelligence"
    if _prime(hero) not in {"intelligence", "wisdom"} and int(hero.wisdom) < int(hero.intelligence):
        down = "wisdom"
    less = roll_formula("1d4", random_source=dice).total + 1
    return f"You had it a moment ago. {_raise(hero, down, -less, 30)}, for good."


def _rogue(session: Session, hero: Character, dice: RandomSource | None) -> str:
    _mark(hero, rogue=True)
    return "Somebody you know has just begun to hate you. You don't know who."


def _ruin(session: Session, hero: Character, dice: RandomSource | None) -> str:
    """Coins, gems, businesses and everything owed: gone. Magic items stay."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.gems import gem_worth
    from dndllm26.game.holdings import SOLD, owned
    from dndllm26.game.ventures import SETTLED, at_work

    kept, gold = [], 0
    for entry in json.loads(hero.inventory_json or "[]"):
        parsed = parse_entry(str(entry))
        if parsed and parsed[0] in COIN_VALUES:
            gold += parsed[1] * COIN_VALUES[parsed[0]] // 100
            continue
        if parsed and identify(parsed[0]) is None and (worth := gem_worth(parsed[0], hero.level)):
            gold += worth * parsed[1]
            continue
        kept.append(entry)
    hero.inventory_json = json.dumps(kept, ensure_ascii=False)
    places = [one for one, _bad in owned(session, hero.campaign_id)]
    for one in places:
        add_event(session, hero.campaign_id, SOLD, {"key": one.key})
    for stake in at_work(session, hero.campaign_id):
        add_event(session, hero.campaign_id, SETTLED, {"staked": stake["id"], "roll": 1, "gold": 0})
    lost = [f"{gold:,} gp"] if gold else []
    if places:
        lost.append("the deeds of " + ", ".join(one.title for one in places))
    if not lost:
        return "You had nothing to lose, and lost it."
    return f"It never was yours: {' and '.join(lost)}. Nobody remembers it any other way, and the papers are blank."


def _sage(session: Session, hero: Character, dice: RandomSource | None) -> str:
    _mark(hero, sage=True)
    return (
        "One question, any time this year, asked in meditation, and the answer will be the truth."
    )


def _skull(session: Session, hero: Character, dice: RandomSource | None) -> str:
    return "Cold comes in at the door. A skeleton in black rags lifts its scythe, and looks at nobody else."


def _star(session: Session, hero: Character, dice: RandomSource | None) -> str:
    return f"You are more than you were: {_raise(hero, _prime(hero), 2, 24)}."


def _sun(session: Session, hero: Character, dice: RandomSource | None) -> str:
    from dndllm26.game.hoard import pick_treasure

    found = pick_treasure([hero], dice)
    _pack(hero, [found])
    _mark(hero, sun=True)
    return f"Warmth, and in your hands a {found}. Every dawn from now on brings 10 temporary HP."


def _talons(session: Session, hero: Character, dice: RandomSource | None) -> str:
    gone = [name for name, _count in carried(hero) if identify(name) is not None]
    pack = json.loads(hero.inventory_json or "[]")
    hero.inventory_json = json.dumps(
        [
            entry
            for entry in pack
            if not (parsed := parse_entry(str(entry))) or identify(parsed[0]) is None
        ],
        ensure_ascii=False,
    )
    return (
        f"Claws close in the air, and every magic thing you own is dust: {', '.join(gone)}."
        if gone
        else ("Claws close in the air, on nothing.")
    )


def _throne(session: Session, hero: Character, dice: RandomSource | None) -> str:
    skills = [str(one) for one in json.loads(hero.skills_json or "[]")]
    if "Persuasion" not in skills:
        hero.skills_json = json.dumps([*skills, "Persuasion"])
    _mark(hero, throne=True)
    _quest(
        session,
        hero,
        "The Keep on the Card",
        "A small keep is yours by right. Whatever lives in it now doesn't agree. Clear it.",
    )
    return "People will listen to you (Persuasion, twice over), and somewhere there is a keep with your name on the deed and something else in the hall."


def _void(session: Session, hero: Character, dice: RandomSource | None) -> str:
    _elsewhere(session, hero, "The Place Where Your Soul Is Kept")
    _quest(
        session,
        hero,
        "The Void",
        "Your body lies where it fell. Your soul is in a thing, in a place, and something guards it. Get it back.",
    )
    return f"{hero.name}'s body falls like a dropped coat. The rest of them opens its eyes somewhere else, under guard."


_EFFECTS: dict[str, Callable[[Session, Character, RandomSource | None], str]] = {
    "Balance": _balance, "Comet": _comet, "Donjon": _donjon, "Euryale": _euryale, "Fates": _fates,
    "Flames": _flames, "Fool": _fool, "Gem": _gem, "Jester": _jester, "Key": _key, "Knight": _knight,
    "Moon": _moon, "Puzzle": _puzzle, "Rogue": _rogue, "Ruin": _ruin, "Sage": _sage, "Skull": _skull,
    "Star": _star, "Sun": _sun, "Talons": _talons, "Throne": _throne, "Void": _void,
}  # fmt: skip


def fate_line(hero: Character) -> str:
    """What the cards have left on this hero, for the Game Master."""
    held = fated(hero)
    notes = {
        "euryale": "cursed by the card of Euryale (2 less on saves, counted already)",
        "flames": "a devil is their sworn enemy, and will act on it (the card of the Flames)",
        "rogue": "somebody they know hates them in secret since the card of the Rogue: choose who, and let it show "
        "only slowly",
        "sage": "may ask one question in meditation and get a true answer, once (the card of the Sage)",
        "comet": "",
    }
    told = [note for key, note in notes.items() if note and held.get(key)]
    if held.get("wishes"):
        told.append(
            f"{held['wishes']} wish{'es' if held['wishes'] != 1 else ''} left from the card of the Moon"
        )
    told += [f"served by {one['name']} ({one['creature'].replace('_', ' ')}), who goes where they go"
             for one in retinue(hero)]  # fmt: skip
    return "; ".join(told)


def sunrise(hero: Character) -> list[str]:
    """The card of the Sun: 10 temporary hit points every dawn."""
    if not fated(hero).get("sun"):
        return []
    from dndllm26.game.elixirs import TEMP_HP

    sheet = _sheet(hero)
    sheet[TEMP_HP] = max(int(sheet.get(TEMP_HP, 0) or 0), 10)
    _write(hero, sheet)
    return [f"The sun comes up in {hero.name} too (10 temporary HP)."]


# --- Whoever serves for good ----------------------------------------------------------------------


def retinue(hero: Character) -> list[dict[str, str]]:
    if '"retinue"' not in (hero.resources_json or ""):
        return []
    return [dict(one) for one in _sheet(hero).get(RETINUE) or []]


def enlist(hero: Character, creature: str, name: str) -> None:
    sheet = _sheet(hero)
    sheet[RETINUE] = [*(sheet.get(RETINUE) or []), {"creature": creature, "name": name}]
    _write(hero, sheet)


# --- Beans ----------------------------------------------------------------------------------------


def _plant(session: Session, hero: Character, dice: RandomSource | None) -> tuple[str, list[str]]:
    """(what comes up, the foes among it)."""
    roll = roll_formula("1d100", random_source=dice).total
    odd = roll_formula("1d6", random_source=dice).total % 2 == 1
    if roll == 1:
        return "Toadstools, red and white, by the dozen. Some of them would do you good.", []
    if roll <= 10:
        what = ("water", "beer", "mayonnaise", "tea", "vinegar", "wine", "oil")[
            roll_formula("1d7", random_source=dice).total - 1
        ]
        return (
            f"A geyser of {what} goes thirty feet into the air, and keeps it up for some minutes.",
            [],
        )
    if roll <= 20:
        if odd:
            return "A tree comes up all at once, opens its eyes, and is in a very bad mood.", [
                "treant"
            ]
        return (
            "A tree comes up all at once, opens its eyes, and wishes you good day. A treant, and a kind one.",
            [],
        )
    if roll <= 30:
        return (f"A stone statue of {hero.name} rises out of the ground and begins to insult them. It tells everybody "
                "who comes by what a villain they are, and where to find them."), []  # fmt: skip
    if roll <= 40:
        return "A campfire with green flames, which will burn for a day.", []
    if roll <= 50:
        return (
            "Three purple mushrooms as tall as a man. They scream whenever anything comes near.",
            [],
        )
    if roll <= 60:
        return ("Bright pink toads, half a dozen. Touch one and it turns into something much larger, for a minute, "
                "and goes up in pink smoke."), []  # fmt: skip
    if roll <= 70:
        return "The ground heaves, and what comes up is a bulette, and it is hungry.", ["bulette"]
    if roll <= 80:
        fruit = _fruit(dice)
        _pack(hero, fruit)
        return (
            f"A fruit tree, ripe at once. Some of the fruit is as good as a potion: {', '.join(fruit)}.",
            [],
        )
    if roll <= 90:
        eggs = roll_formula("1d4", random_source=dice).total + 3
        _pack(hero, [f"rainbow egg ({eggs})"])
        return f"A nest of {eggs} eggs in all the colours of the rainbow.", []
    if roll <= 95:
        return (
            "A pyramid bursts out of the earth, sixty feet on a side, with a door in it and somebody dead inside.",
            [],
        )
    return "A beanstalk, as thick as a tower, with its head in the clouds.", []


def _fruit(dice: RandomSource | None) -> list[str]:
    from dndllm26.game.treasury import HARMFUL, POTIONS

    kinds = [
        one.name
        for one in POTIONS
        if one.rarity in {"common", "uncommon", "rare"} and one.name not in HARMFUL
    ]
    count = roll_formula("1d8", random_source=dice).total
    return [
        kinds[roll_formula(f"1d{len(kinds)}", random_source=dice).total - 1]
        for _one in range(count)
    ]


def _eat_egg(hero: Character, dice: RandomSource | None) -> str:
    """Constitution, DC 20: a point on the lowest score, or 10d6."""
    from dndllm26.game.magic_items import save_bonus
    from dndllm26.game.saves import trained_saves
    from dndllm26.game.catalog import proficiency_bonus
    from dndllm26.game.scores import modifier

    lift = modifier(hero, "constitution") + save_bonus(hero)
    lift += proficiency_bonus(hero.level) if "constitution" in trained_saves(hero) else 0
    natural = roll_formula("1d20", random_source=dice).total
    said = f"Constitution save: {natural} {lift:+d} = {natural + lift} against DC 20."
    if natural + lift >= 20:
        low = min(ABILITIES, key=lambda one: int(getattr(hero, one)))
        return f"{said} It goes down like sunrise: {_raise(hero, low, 1, 30)}, for good."
    hurt = roll_formula("10d6", random_source=dice).total
    hero.current_hp = max(1, hero.current_hp - hurt)
    return f"{said} It explodes on the way down, for {hurt} ({hero.current_hp} HP left)."


# --- Patches --------------------------------------------------------------------------------------

_PLAIN_PATCHES = ("bullseye lantern", "dagger", "steel mirror", "pole (10 feet)", "rope", "sack")
_PATCHES: tuple[tuple[int, str, tuple[str, ...]], ...] = (
    (8, "a bag of 100 gold pieces", ("100 gp",)),
    (15, "a silver coffer worth 500 gp", ("silver coffer worth 500 gp",)),
    (22, "an iron door, ten feet by ten, which fits itself to any opening", ("iron door",)),
    (30, "ten gems worth 100 gp each", ("amber (10)",)),
    (44, "a wooden ladder 24 feet long", ("ladder",)),
    (51, "a riding horse, saddled", ("riding horse",)),
    (59, "an open pit ten feet across, wherever you put it", ()),
    (68, "four potions of healing", ("healing potion (4)",)),
    (75, "a rowing boat twelve feet long", ("rowboat",)),
    (83, "a spell scroll", ()),
    (90, "two mastiffs, who like you", ("mastiff (2)",)),
    (96, "a window, two feet by four, to put in any wall", ("magic window",)),
    (100, "a portable ram", ("portable ram",)),
)


def _patch(hero: Character, dice: RandomSource | None) -> str:
    if roll_formula("1d22", random_source=dice).total <= 12:  # two of each plain one
        thing = _PLAIN_PATCHES[roll_formula("1d6", random_source=dice).total - 1]
        _pack(hero, [thing.split(" (")[0]])
        return f"The patch comes away and is a {thing}."
    roll = roll_formula("1d100", random_source=dice).total
    _most, what, things = next(row for row in _PATCHES if roll <= row[0])
    gained = list(things)
    if what == "a spell scroll":
        from dndllm26.game.scrolls import SCROLLS, scroll_name, spell_level

        easy = [key for key in SCROLLS if spell_level(key) <= 3]
        gained = [scroll_name(easy[roll_formula(f"1d{len(easy)}", random_source=dice).total - 1])]
        what = f"a {gained[0]}"
    _pack(hero, gained)
    return f"The patch comes away and is {what}."


# --- Golems ---------------------------------------------------------------------------------------

GOLEMS = {
    "clay": (5, 65_000, 30),
    "flesh": (17, 50_000, 60),
    "iron": (18, 100_000, 120),
    "stone": (20, 80_000, 90),
}


def golem_of(hero: Character) -> str:
    """Which golem this manual is about: always the same one."""
    roll = random.Random(f"golem:{hero.campaign_id}:{hero.id}").randint(1, 20)
    return next(kind for kind, (most, _gold, _days) in GOLEMS.items() if roll <= most)


def _build(session: Session, hero: Character, dice: RandomSource | None) -> str:
    from dndllm26.game.catalog import magic_class, spell_slots
    from dndllm26.game.clock import sleep_until_morning
    from dndllm26.game.holdings import pay
    from dndllm26.game.market import purse_copper
    from dndllm26.game.progression import _safe_to_rest, rest_party
    from dndllm26.game.subclasses import subclass_of

    slots = spell_slots(
        magic_class(hero.character_class, subclass_of(hero.resources_json)), hero.level
    )
    if int(slots.get("5", 0)) < 2:
        hurt = roll_formula("6d6", random_source=dice).total
        hero.current_hp = max(1, hero.current_hp - hurt)
        return (f"The page looks back. {hero.name} takes {hurt} psychic damage: the book is for casters with two level 5 "
                "spell slots, and for nobody else.")  # fmt: skip
    kind = golem_of(hero)
    _most, gold, days = GOLEMS[kind]
    if purse_copper(hero) < gold * 100:
        raise ConflictError(f"The materials for a {kind} golem cost {gold:,} gp.")
    if not _safe_to_rest(session, hero.campaign_id):
        raise ConflictError(
            f"{days} days of work need a safe roof: an inn, a temple, a home, a town."
        )
    pay(hero, gold)
    lose(hero, "manual of golems")
    enlist(hero, f"{kind}_golem", f"{hero.name}'s {kind} golem")
    session.add(hero)
    session.flush()
    rest_party(session, hero.campaign_id, "long", 0, downtime=True, in_a_move=True, nights=days)
    for _night in range(days - 1):
        sleep_until_morning(session, hero.campaign_id)
    return (f"{days} days and {gold:,} gp later, the book burns with a flame nobody lit. {hero.name} rubs the ashes into the "
            f"thing on the table, and the {kind} golem opens its eyes. It obeys.")  # fmt: skip


# --- Spells put by --------------------------------------------------------------------------------


def _put_by(hero: Character, item: Item) -> list[dict[str, Any]]:
    return [one for one in _sheet(hero).get(STORED) or [] if one.get("in") == item.name]


def room_left(hero: Character, item: Item) -> int:
    return item.stores - sum(int(one["level"]) for one in _put_by(hero, item))


def storable(hero: Character, item: Item) -> list[tuple[str, int]]:
    """(spell, slot) for each spell this hero could cast into it now."""
    from dndllm26.game.catalog import normalise_resources, slot_for
    from dndllm26.game.spell_lists import magic_known
    from dndllm26.game.story_spells import EVERY_SPELL

    room = room_left(hero, item)
    slots = normalise_resources(hero.character_class, hero.level, _sheet(hero))["spell_slots"]
    held = {one["spell"] for one in _put_by(hero, item)}
    found = []
    for key in magic_known(hero):
        spell = EVERY_SPELL[key]
        if (
            not 1 <= spell.level <= item.stores
            or spell.reaction
            or spell.does == "smite"
            or key in held
        ):
            continue
        slot = slot_for(slots, str(spell.level))
        if slot is not None and int(slot) <= room:
            found.append((key, int(slot)))
    return sorted(found, key=lambda pair: (pair[1], EVERY_SPELL[pair[0]].name))


def _store(hero: Character, item: Item, choice: str) -> str:
    from dndllm26.game.casting import spell_numbers
    from dndllm26.game.catalog import normalise_resources
    from dndllm26.game.story_spells import EVERY_SPELL

    slot = dict(storable(hero, item)).get(choice)
    if slot is None:
        raise ValidationError("Choose a spell there is a slot for, and room for.")
    sheet = normalise_resources(hero.character_class, hero.level, _sheet(hero))
    sheet["spell_slots"][str(slot)] -= 1
    attack, dc, _mod = spell_numbers(hero)
    sheet[STORED] = [
        *(sheet.get(STORED) or []),
        {"spell": choice, "level": slot, "dc": dc, "attack": attack, "in": item.name},
    ]
    _write(hero, sheet)
    left = room_left(hero, item)
    return (f"{hero.name} casts {EVERY_SPELL[choice].name} into the {item.name} (a level {slot} slot). It stays there until "
            f"it's called on. Room for {left} more level{'s' if left != 1 else ''}.")  # fmt: skip


# --- The buttons ----------------------------------------------------------------------------------


def button(hero: Character, item: Item) -> dict[str, object]:
    """What the hero card shows for an item that is used between fights: {} if it can't be now."""
    from dndllm26.game.attunement import attuned

    if not item.use:
        return {}
    names = {one for one in attuned(hero) if (found := identify(one)) and found.name == item.name}
    if item.attune and not names:
        return {}
    if item.name == "mysterious deck":
        if fated(hero).get("drawn"):
            return {}
        return {"use": item.use, "choices": [{"key": str(n), "label": f"{word} card{'s' if n > 1 else ''}"}
                                             for n, word in ((1, "One"), (2, "Two"), (3, "Three"))],
                "ask": "Say how many first. There's no taking it back."}  # fmt: skip
    if item.name == "manual of golems":
        kind = golem_of(hero)
        _most, gold, days = GOLEMS[kind]
        return {"use": f"Build the {kind} golem", "ask": f"{days} days and {gold:,} gp"}
    if item.stores:
        spells = storable(hero, item)
        if not spells:
            return {}
        from dndllm26.game.story_spells import EVERY_SPELL

        return {"use": item.use, "choices": [
            {"key": key, "label": f"{EVERY_SPELL[key].name} (level {slot} slot)"} for key, slot in spells
        ]}  # fmt: skip
    if item.charges and not charges_left(hero, item.name):
        return {}
    if item.name == "periapt of health" and hero.current_hp >= hero.max_hp:
        return {}
    return {"use": item.use}


def use(
    session: Session, hero: Character, item: Item, choice: str = "", dice: RandomSource | None = None
) -> tuple[str, list[str]]:  # fmt: skip
    """Do it. Returns the line for the story, and any foes that come of it."""
    if not button(hero, item):
        raise ConflictError(f"The {item.name} does nothing for {hero.name} just now.")
    name = item.name
    if name == "mysterious deck":
        count = int(choice) if choice in {"1", "2", "3"} else 1
        told = draw_cards(session, hero, count, dice)
        foes = ["avatar_of_death"] if any(line.startswith("Skull.") for line in told) else []
        word = {1: "a card", 2: "two cards", 3: "three cards"}[count]
        return f"{hero.name} draws {word}. {' '.join(told)}", foes
    if name == "bag of beans":
        spent = spend_charge(hero, name)
        line, foes = _plant(session, hero, dice)
        return f"{hero.name} plants a bean, and waters it. {line} {spent}".strip(), foes
    if name == "robe of useful items":
        line = _patch(hero, dice)
        spent = "" if charges_left(hero, name) > 1 else " It was the last. The robe is only a robe."
        spend_charge(hero, name)
        return f"{line}{spent}", []
    if name == "manual of golems":
        return _build(session, hero, dice), []
    if name == "rainbow egg":
        lose(hero, name)
        return f"{hero.name} eats a rainbow egg. {_eat_egg(hero, dice)}", []
    if name == "periapt of health":
        healed = min(hero.max_hp - hero.current_hp, roll_formula("2d4+2", random_source=dice).total)
        hero.current_hp += healed
        spend_charge(hero, name)
        return f"{hero.name} holds the periapt until it's warm (+{healed} HP).", []
    if name == "charm of vitality":
        from dndllm26.game.exhaustion import clear_exhaustion

        clear_exhaustion(hero)
        states = json.loads(hero.conditions_json or "[]")
        hero.conditions_json = json.dumps([one for one in states if one != "poisoned"])
        hero.current_hp = hero.max_hp
        lose(hero, name)
        return (
            f"{hero.name} calls on the charm of vitality, and is as good as new: {hero.max_hp} HP, and no weariness at all.",
            [],
        )
    if name == "charm of heroism":
        from dndllm26.game.elixirs import take_effect

        sheet = _sheet(hero)
        take_effect(sheet, identify("potion of heroism"))
        _write(hero, sheet)
        lose(hero, name)
        return (
            f"{hero.name} calls on the charm of heroism: 10 temporary HP, and an hour of being the one they sing about.",
            [],
        )
    if item.stores:
        return _store(hero, item, choice), []
    raise ValidationError("There's nothing to be done with that.")
