"""Casting outside fights, by the rules: slots, rituals, saves, concentration and how long it lasts.

A caster casts from the Magic list, or just by saying so ("I cast Knock on the gate"). The game
pays for it and rolls any save, then hands the GM exactly what the spell does. What lasts is kept
on the caster's sheet, helps with later checks, and ends when its time is up.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlmodel import Session, col, func, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, GameEvent, Turn, WorldState
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.skills import SKILL_ABILITIES
from dndllm26.game.spell_effects import LENT
from dndllm26.game.spells import Spell
from dndllm26.game.story_spells import EVERY_SPELL, IN_THE_STORY, READY_MAGIC, STORY
from dndllm26.game.wondrous import Casting, castings
from dndllm26.game.wondrous import spend as spend_item

AT_WORK = "story_magic"  # on the caster's sheet: what they have going
CAST_EVENT = "story_cast"
SCENE_MOVES = 4  # how many of the player's moves a spell of a few minutes lasts
BERRIES = "goodberry"
ABILITIES = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")
CHARMS = frozenset({"charm_person", "friends"})
LIGHTS = frozenset({"light", "daylight", "dancing_lights", "continual_flame"})
CLIMBERS = {
    "spider_climb": r"climb|scal(?:e|ing)|wall|ceiling", "jump": r"jump|leap|vault",
    "fly": r"climb|jump|leap|cross|scal(?:e|ing)", "levitate": r"climb|scal(?:e|ing)",
}  # fmt: skip


@dataclass
class Cast:
    """One casting: who, what, on whom, and what came of it."""

    caster: Character
    key: str
    on: list[Character] = field(default_factory=list)
    ritual: bool = False
    slot: int = 0
    choice: str = ""
    price: str = ""  # "level 2 slot, 1 left", "as a ritual"
    lines: list[str] = field(default_factory=list)
    resisted: bool = False
    item: str = ""  # the magic item that casts it
    dc: int = 0  # the item's own save DC
    shape: str = ""  # what somebody is turned into (story_shapes.py)

    @property
    def spell(self) -> Spell:
        return EVERY_SPELL[self.key]


def _sheet(character: Character) -> dict[str, Any]:
    return json.loads(character.resources_json or "{}")


def _write(character: Character, sheet: dict[str, Any]) -> None:
    character.resources_json = json.dumps(sheet)


def _party(session: Session, campaign_id: int) -> list[Character]:
    return list(session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(col(Character.id))
    ).all())  # fmt: skip


def _hero(party: Sequence[Character]) -> Character | None:
    return next((one for one in party if one.role == "protagonist"), None)


# --- What's at work now ---------------------------------------------------------------------------


def _moves(session: Session, campaign_id: int) -> int:
    return int(session.exec(
        select(func.count(col(Turn.id)))
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "Player")
    ).one())  # fmt: skip


def _now(session: Session, campaign_id: int) -> dict[str, Any]:
    from dndllm26.game.clock import current_time

    day, time = current_time(session, campaign_id)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    return {
        "day": day, "time": time, "place": state.current_location if state else "",
        "move": _moves(session, campaign_id),
    }  # fmt: skip


def _over(entry: dict[str, Any], caster: Character, now: dict[str, Any]) -> bool:
    from dndllm26.game.clock import TIMES

    if entry.get("focus") and caster.current_hp <= 0:
        return True
    same_hour = (entry["day"], entry["time"]) == (now["day"], now["time"])
    span = entry["ends"]
    if span == "ever":
        return False
    if span == "scene":
        return (
            not same_hour or entry["place"] != now["place"]
            or now["move"] - entry["move"] > SCENE_MOVES
        )  # fmt: skip
    if span == "hour":
        return not same_hour
    since = 5 * (now["day"] - entry["day"]) + TIMES.index(now["time"]) - TIMES.index(entry["time"])
    return since >= len(TIMES)


def at_work(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """The spells the party has going, each with its caster."""
    now = _now(session, campaign_id)
    return [
        {**entry, "caster": caster}
        for caster in _party(session, campaign_id)
        for entry in _sheet(caster).get(AT_WORK, [])
        if entry.get("key") in EVERY_SPELL and not _over(entry, caster, now)
    ]


def _is_on(entry: dict[str, Any], character: Character) -> bool:
    return character.id in entry["on"]


def _in_beasts_shape(session: Session, campaign_id: int) -> list[dict[str, str]]:
    from dndllm26.game.story_shapes import worn
    from dndllm26.game.wild_shape import SHAPE, STORY, story_shape

    return [
        {"key": SHAPE, "name": f"Wild Shape: {form.name}", "caster": one.name, "caster_id": str(one.id), "on": "",
         "ends": "for hours" if _sheet(one)[STORY].get("spans", 1) > 1 else "for up to an hour or two", "held": ""}
        for one in _party(session, campaign_id) if (form := story_shape(one)) and not worn(_sheet(one))
    ]  # fmt: skip


def described(session: Session, campaign_id: int) -> list[dict[str, str]]:
    """What the player and the GM are told is still going."""
    names = {one.id: one.name for one in _party(session, campaign_id)}
    ends = {
        "scene": "for a few minutes",
        "hour": "for up to an hour",
        "day": "until a long rest",
        "ever": "until somebody dispels it",
    }
    found = _in_beasts_shape(session, campaign_id)
    for entry in at_work(session, campaign_id):
        on = [names[i] for i in entry["on"] if i in names and i != entry["caster"].id]
        whom = f" on {' and '.join(on) if len(on) < 3 else 'the party'}" if on else ""
        choice = f" ({entry['choice'].title()})" if entry.get("choice") else ""
        found.append({
            "key": entry["key"], "name": EVERY_SPELL[entry["key"]].name + choice,
            "caster": entry["caster"].name, "caster_id": str(entry["caster"].id),
            "on": whom.strip(), "ends": ends[entry["ends"]],
            "held": "yes" if entry.get("focus") else "",
        })  # fmt: skip
    return found


def magic_lines(session: Session, campaign_id: int) -> tuple[str, ...]:
    from dndllm26.game.wild_shape import shape_line

    shapes = [line for one in _party(session, campaign_id) if (line := shape_line(one))]
    return *shapes, *(
        f"{one['name']} ({one['caster']}{' ' + one['on'] if one['on'] else ''}, {one['ends']}): "
        f"{EVERY_SPELL[one['key']].text}"
        for one in described(session, campaign_id)
        if one["key"] in EVERY_SPELL
    )


def _forget(caster: Character, keep) -> list[str]:
    """Drop the entries `keep` says no to. Returns the names of what ended."""
    sheet = _sheet(caster)
    entries = sheet.get(AT_WORK, [])
    gone = [entry for entry in entries if not keep(entry)]
    if gone:
        sheet[AT_WORK] = [entry for entry in entries if keep(entry)]
        _write(caster, sheet)
        from dndllm26.game.story_shapes import LENDS, ends_for

        for entry in gone:
            if entry["key"] in LENDS:
                ends_for(caster, entry["on"])
    return [EVERY_SPELL[entry["key"]].name for entry in gone if entry["key"] in EVERY_SPELL]


def let_go(session: Session, campaign_id: int, caster_id: int, key: str) -> Character:
    """Stop a spell early."""
    caster = session.get(Character, caster_id)
    if caster is None or caster.campaign_id != campaign_id:
        raise NotFoundError("That hero is not in this campaign.")
    if key == "wild_shape":
        from dndllm26.game.wild_shape import unshape

        sheet = _sheet(caster)
        line = unshape(caster, sheet)
        _write(caster, sheet)
        session.add(caster)
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
        session.commit()
        return caster
    ended = _forget(caster, lambda entry: entry["key"] != key)
    if ended:
        session.add(caster)
        session.add(Turn(campaign_id=campaign_id, speaker="System",
                         content=f"{caster.name} lets {ended[0]} end."))  # fmt: skip
        session.commit()
    return caster


# --- What a caster can cast now -------------------------------------------------------------------


def _book_rituals(character: Character) -> list[str]:
    """Ritual Adept: a wizard casts any ritual in the book, prepared or not."""
    from dndllm26.game.spell_lists import magic_of, spellbook

    if magic_of(character) != "Wizard" or character.character_class != "Wizard":
        return []
    return [key for key in spellbook(character) if is_ritual(key)]


def is_ritual(key: str) -> bool:
    return bool(getattr(STORY.get(key), "ritual", False)) or key == "silence"


def castable(character: Character) -> list[str]:
    """Every spell this hero could cast in the story, paid for or not."""
    from dndllm26.game.spell_lists import magic_known

    ready = [
        key
        for key in magic_known(character)
        if key in STORY or key in READY_MAGIC or key in IN_THE_STORY
    ]
    ready += [key for key in castings(character, story=True) if key not in ready]
    more = [key for key in _book_rituals(character) if key not in ready]
    found = [key for key in dict.fromkeys([*ready, *more]) if not EVERY_SPELL[key].reaction]
    return sorted(found, key=lambda key: (EVERY_SPELL[key].level, EVERY_SPELL[key].name))


def item_for(character: Character, key: str) -> Casting | None:
    """The item that would cast this just now. One whose charges come back every dawn, or never run
    out, is used before a spell slot; one that is used up by it, only for want of a slot."""
    from dndllm26.game.spell_lists import magic_known
    from dndllm26.game.treasury import identify

    spark = castings(character, story=True).get(key)
    if spark is None:
        return None
    item = identify(spark.item)
    lasting = not spark.cost or (item is not None and bool(item.regains))
    if lasting and EVERY_SPELL[key].level or key not in magic_known(character):
        return spark
    return None if _own_price(character, key)[0] else spark


def _title(item: str) -> str:
    return item.title().replace(" Of ", " of ").replace(" The ", " the ").replace("'S", "'s")


def _slots(character: Character, sheet: dict[str, Any]) -> dict[str, int]:
    from dndllm26.game.catalog import normalise_resources

    return dict(
        normalise_resources(character.character_class, character.level, sheet)["spell_slots"]
    )


def _price(character: Character, key: str) -> tuple[str, str]:
    """(how a casting would be paid for just now, what to call it); ("", why) if it can't be."""
    if spark := item_for(character, key):
        return "item", f"{_title(spark.item)} · {spark.said[0].lower()}{spark.said[1:]}"
    return _own_price(character, key)


def wild_companion(character: Character, key: str) -> bool:
    """A druid's familiar: no incense, no ritual, and only until a long rest."""
    return key == "find_familiar" and character.character_class == "Druid" and character.level >= 2


def _own_price(character: Character, key: str) -> tuple[str, str]:
    """The same, from the hero's own magic."""
    from dndllm26.game.catalog import slot_for
    from dndllm26.game.path_magic import freely
    from dndllm26.game.spell_lists import arcana, arcana_left, magic_known

    spell, sheet = EVERY_SPELL[key], _sheet(character)
    if key not in magic_known(character):
        return "", "Ritual only"
    if spell.level == 0:
        return "cantrip", "Cantrip"
    if key in arcana(character):
        ready = spell.level in arcana_left(character)
        return ("arcanum", "Mystic Arcanum") if ready else ("", "Used until a long rest")
    slots = _slots(character, sheet)
    slot = slot_for(slots, str(spell.level))
    if free := freely(character, sheet, key, slot=slot is not None):
        return "free", free[2]
    if slot is None:
        return "", "No spell slot left"
    return "slot", f"Level {slot} slot · {slots[slot]} left"


def _pay(cast: Cast, slot_level: int | None) -> None:
    """Take the price of a casting off the sheet, or say why it can't be cast."""
    from dndllm26.game.catalog import slot_for
    from dndllm26.game.path_magic import freely
    from dndllm26.game.path_pools import spend
    from dndllm26.game.spell_lists import ARCANUM_USED

    character, key, spell = cast.caster, cast.key, cast.spell
    if key not in castable(character):
        raise ConflictError(f"{character.name} doesn't have {spell.name} ready.")
    if character.current_hp <= 0:
        raise ConflictError(f"{character.name} is in no state to cast.")
    cast.slot = spell.level
    if cast.ritual and wild_companion(character, key):
        cast.ritual = False
    if cast.ritual:
        if not is_ritual(key):
            raise ValidationError(f"{spell.name} can't be cast as a ritual.")
        cast.price = "as a ritual, ten minutes longer"
        return
    spark = None if slot_level else item_for(character, key)
    if spark is not None:
        gone = spend_item(character, key, spark)
        cast.item, cast.dc, cast.slot = spark.item, spark.dc, spell.level + spark.extra
        left = f", {spark.left - spark.cost} left" if spark.cost and not spark.stored else ""
        cast.price = f"from the {spark.item}{left}"
        if gone:
            cast.lines.append(gone)
        return
    how, label = _own_price(character, key)
    if not how:
        raise ConflictError(f"{character.name} can't cast {spell.name}: {label.lower()}.")
    if how == "cantrip":
        return
    sheet = _sheet(character)
    if how == "arcanum":
        sheet[ARCANUM_USED] = [*sheet.get(ARCANUM_USED, []), spell.level]
        cast.price = "Mystic Arcanum"
    elif how == "free" and not slot_level:
        pool, count, _said = freely(character, sheet, key, slot=True) or ("", 0, "")
        if pool:
            spend(sheet, character, pool, count)
        cast.price = "without a slot"
    else:
        slots = _slots(character, sheet)
        slot = str(slot_level) if slot_level else slot_for(slots, str(spell.level))
        if slot is None or int(slot) < spell.level or slots.get(slot, 0) <= 0:
            raise ConflictError(f"{character.name} has no such spell slot left.")
        slots[slot] -= 1
        sheet["spell_slots"] = slots
        cast.slot = int(slot)
        cast.price = f"level {slot} slot, {slots[slot]} left"
    _write(character, sheet)


# --- Doing it -------------------------------------------------------------------------------------


def _pack(character: Character, gained: list[str]) -> None:
    from dndllm26.game.inventory import apply_inventory_changes

    character.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(character.inventory_json or "[]"), gained, [])
    )


def _states(character: Character) -> list[str]:
    return [str(one) for one in json.loads(character.conditions_json or "[]")]


def _lay(character: Character, state: str) -> None:
    character.conditions_json = json.dumps(sorted({*_states(character), state}))


def _cure(cast: Cast, ends: Sequence[str], *, one: bool) -> None:
    for friend in cast.on:
        held = [state for state in ends if state in _states(friend)][: 1 if one else None]
        if held:
            friend.conditions_json = json.dumps([s for s in _states(friend) if s not in held])
            cast.lines.append(f"{friend.name} is no longer {' or '.join(held)}.")
            from dndllm26.game.plagues import settle

            if freed := settle(friend):
                cast.lines.append(freed)


def _worth_it(cast: Cast) -> None:
    """Nobody spends a slot on a friend with nothing wrong."""
    if not cast.lines:
        raise ConflictError(f"{_named(cast.on)} has nothing {cast.spell.name} would end.")


def _raise_most(friend: Character, more: int) -> None:
    sheet = _sheet(friend)
    friend.max_hp += more
    friend.current_hp += more
    sheet[LENT] = int(sheet.get(LENT, 0)) + more
    _write(friend, sheet)


def give_back(character: Character) -> None:
    """A long rest ends Aid and a feast: the maximum goes back to what it was."""
    sheet = _sheet(character)
    lent = int(sheet.pop(LENT, 0) or 0)
    if lent:
        character.max_hp = max(1, character.max_hp - lent)
        character.current_hp = min(character.current_hp, character.max_hp)
        _write(character, sheet)


def _done_now(session: Session, cast: Cast, dice: RandomSource | None) -> None:
    """The spells the game carries out by itself."""
    key, over = cast.key, cast.slot - cast.spell.level
    if key == "goodberry":
        _pack(cast.caster, [f"{BERRIES} (10)"])
        cast.lines.append("Ten berries go into the pack. Each heals 1 HP or feeds someone.")
    elif key == "mage_armor":
        from dndllm26.game.armor import worn_armor

        for friend in cast.on:
            if worn_armor(friend):
                raise ConflictError(f"Mage Armor doesn't work over armour: {friend.name} wears it.")
            _lay(friend, "mage_armor")
            cast.lines.append(f"{friend.name}'s AC is at least 13 + Dexterity until a long rest.")
    elif key == "death_ward":
        for friend in cast.on:
            _lay(friend, "death_ward")
            cast.lines.append(f"The first blow that would drop {friend.name} leaves 1 HP.")
    elif key == "false_life":
        from dndllm26.game.elixirs import TEMP_HP
        from dndllm26.game.path_choices import picked

        sheet = _sheet(cast.caster)
        most = 12 if picked(cast.caster, "fiendish_vigor") else 0
        gained = most or roll_formula("2d4", random_source=dice).total + 4 + 5 * over
        sheet[TEMP_HP] = max(int(sheet.get(TEMP_HP, 0) or 0), gained)
        _write(cast.caster, sheet)
        cast.lines.append(f"{cast.caster.name} has {sheet[TEMP_HP]} temporary HP.")
    elif key == "aid":
        more = 5 * (1 + over)
        for friend in cast.on[:3]:
            _raise_most(friend, more)
        cast.lines.append(f"{_named(cast.on[:3])}: {more} more HP until a long rest.")
    elif key == "heroes_feast":
        more = roll_formula("2d10", random_source=dice).total
        for friend in cast.on:
            _raise_most(friend, more)
        cast.lines.append(f"The party eats its fill: {more} more HP each until a long rest.")
    elif key == "prayer_of_healing":
        _pray(cast, over, dice)
    elif key == "lesser_restoration":
        _cure(cast, ("blinded", "deafened", "paralyzed", "poisoned"), one=True)
        _worth_it(cast)
    elif key == "greater_restoration":
        from dndllm26.game.exhaustion import ease_after_long_rest

        _cure(cast, ("charmed", "petrified"), one=False)
        for friend in cast.on:
            sheet, states = _sheet(friend), _states(friend)
            if sheet.get("exhaustion"):
                eased, still = ease_after_long_rest(sheet, states)
                _write(friend, eased)
                friend.conditions_json = json.dumps(still)
                cast.lines.append(f"{friend.name} is less exhausted.")
        _worth_it(cast)
    elif key == "remove_curse":
        from dndllm26.game.attunement import lift_curses

        for friend in cast.on:
            if freed := lift_curses(friend):
                cast.lines.append(f"{friend.name} is free of the {' and the '.join(freed)}.")
    elif key == "enhance_ability":
        cast.lines.append(f"{_named(cast.on)}: advantage on {cast.choice.title()} checks.")
    elif key == "pass_without_trace":
        cast.lines.append("The whole party has 10 more on Stealth checks, and leaves no tracks.")
    elif key in LIGHTS:
        cast.lines.append("The party has light to see by.")
    elif key == "magnificent_mansion":
        cast.lines.append("The door stands open for a day. A long rest inside is safe.")
    elif key in {"animate_dead", "create_undead", "find_steed"}:
        from dndllm26.game.servants import raised_by

        many = raised_by(key, cast.slot, cast.spell.level)
        cast.lines.append(
            "A loyal steed steps out of the air, and stays until it falls."
            if key == "find_steed"
            else f"{many} {'skeleton' if key == 'animate_dead' else 'ghoul'}{'s' if many > 1 else ''} "
            f"rise{'s' if many == 1 else ''} to serve until the next long rest, and fight in every fight."
        )
    elif key in {"raise_dead", "reincarnate", "resurrection", "true_resurrection"}:
        from dndllm26.game.raising import call_back

        cast.lines.append(call_back(session, cast.caster, key, cast.spell.name, dice))
    elif key == "tiny_hut":
        cast.lines.append("A long rest inside it is safe.")
    elif key == "alarm":
        cast.lines.append("Nothing will take the camp by surprise tonight.")
    elif key == "create_food_and_water":
        cast.lines.append("Nobody needs a ration tonight.")
    elif key == "darkvision":
        cast.lines.append(f"{_named(cast.on)} can see in the dark until a long rest.")
    elif key == "glibness":
        cast.lines.append(f"No Charisma check of {cast.caster.name}'s rolls under 15.")


def _pray(cast: Cast, over: int, dice: RandomSource | None) -> None:
    from dndllm26.game.casting import spell_numbers

    flock = [one for one in cast.on if not _sheet(one).get("prayed")][:5]
    if not flock:
        raise ConflictError("Everyone has already had the good of this prayer today.")
    lift = spell_numbers(cast.caster)[2]
    said = []
    for friend in flock:
        healed = roll_formula(f"{2 + over}d8", random_source=dice).total + max(0, lift)
        gained = min(friend.max_hp - friend.current_hp, healed)
        friend.current_hp += gained
        _write(friend, {**_sheet(friend), "prayed": True})
        said.append(f"{friend.name} +{gained} HP")
    cast.lines.append(", ".join(said) + ". It counts as a short rest.")


def _named(people: Sequence[Character]) -> str:
    names = [one.name for one in people]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _resist(cast: Cast, dice: RandomSource | None) -> None:
    """Whoever the spell is aimed at makes their save, a little surer in higher-level company."""
    from dndllm26.game.casting import spell_numbers

    dc = cast.dc or spell_numbers(cast.caster)[1]
    level = cast.caster.level
    sure = 1 if level < 5 else 3 if level < 11 else 5
    natural = roll_formula("1d20", random_source=dice).total
    cast.resisted = natural + sure >= dc
    cast.lines.append(
        f"{cast.spell.save.title()} save: {natural} + {sure} = {natural + sure} against DC {dc}. "
        + ("They resist it." if cast.resisted else "It takes hold.")
    )


def _keep(session: Session, campaign_id: int, cast: Cast) -> None:
    """Write down what lasts, letting go of whatever the caster was concentrating on."""
    span = getattr(cast.spell, "span", "") or ("hour" if cast.key in IN_THE_STORY else "")
    if wild_companion(cast.caster, cast.key):
        span = "day"  # a spirit of the wild, and gone after a long rest
    if cast.key in {"dispel_magic", "true_polymorph"} and not cast.shape:
        span = ""  # done, and nothing to keep up
    now = _now(session, campaign_id)
    from dndllm26.game.servants import RAISED, STEED, raised_by

    serving: dict[str, Any] = {}
    if cast.key in {STEED, *RAISED}:
        span = "ever" if cast.key == STEED else "day"
        already = sum(
            int(one.get("count", 0)) for one in _sheet(cast.caster).get(AT_WORK, [])
            if one["key"] == cast.key and cast.key != STEED and not _over(one, cast.caster, now)
        )  # fmt: skip
        serving = {
            "slot": cast.slot, "count": already + raised_by(cast.key, cast.slot, cast.spell.level)
        }  # fmt: skip
    entry = {
        "key": cast.key, "on": [one.id for one in cast.on], "ends": span, **now,
        **serving,
        **({"focus": True} if cast.spell.focus else {}),
        **({"choice": cast.choice} if cast.choice else {}),
    }  # fmt: skip
    if cast.spell.focus:
        if ended := _forget(cast.caster, lambda one: not one.get("focus")):
            cast.lines.append(f"{cast.caster.name} lets go of {ended[0]}.")
    _forget(cast.caster, lambda one: one["key"] != cast.key and not _over(one, cast.caster, now))
    if not span or cast.resisted or cast.key == "misty_step":
        return
    sheet = _sheet(cast.caster)
    sheet[AT_WORK] = [*sheet.get(AT_WORK, []), entry]
    _write(cast.caster, sheet)


def _carry_out(
    session: Session, campaign_id: int, cast: Cast, slot_level: int | None,
    dice: RandomSource | None,
) -> str:  # fmt: skip
    """Pay, act, remember. Returns the line for the story."""
    from dndllm26.game.wild_shape import can_cast, story_shape

    if (beast := story_shape(cast.caster)) and not can_cast(cast.caster, cast.key):
        raise ConflictError(
            f"{cast.caster.name} is a {beast.name.lower()}, and can't cast {cast.spell.name} in that shape."
        )
    from dndllm26.game.materials import use_up

    from_item = not cast.ritual and not slot_level and item_for(cast.caster, cast.key) is not None
    free = from_item or wild_companion(cast.caster, cast.key)
    used = "" if free else use_up(_party(session, campaign_id), cast.key, cast.spell.name)
    _pay(cast, slot_level)
    if cast.item == "amulet of the planes":
        _astray(cast, dice)
    if used:
        cast.price = f"{cast.price}, and {used}" if cast.price else used
    if cast.spell.save and (cast.key in STORY or cast.key == "polymorph") and not cast.shape:
        _resist(cast, dice)
    if cast.shape:
        from dndllm26.game.story_shapes import put_on

        if cast.spell.focus and (ended := _forget(cast.caster, lambda one: not one.get("focus"))):
            cast.lines.append(f"{cast.caster.name} lets go of {ended[0]}.")
        put_on(cast)
    _done_now(session, cast, dice)
    _keep(session, campaign_id, cast)
    for one in {id(one): one for one in (cast.caster, *cast.on)}.values():
        session.add(one)
    whom = [one for one in cast.on if one is not cast.caster]
    aimed = f" on {_named(whom)}" if (_who(cast.key) == "ally" or cast.shape) and whom else ""
    price = f" ({cast.price})" if cast.price else ""
    line = " ".join([f"{cast.caster.name} casts {cast.spell.name}{aimed}{price}.", *cast.lines])
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    session.flush()
    return line


def _astray(cast: Cast, dice: RandomSource | None) -> None:
    """Amulet of the Planes: an Intelligence (Arcana) check, DC 15, or it chooses for you."""
    from dndllm26.game.relics import PLANES
    from dndllm26.game.skills import skill_bonus

    natural = roll_formula("1d20", random_source=dice).total
    lift = skill_bonus(cast.caster, "Arcana")
    said = f"Arcana check: {natural} {lift:+d} = {natural + lift} against DC 15."
    if natural + lift >= 15:
        cast.lines.append(f"{said} The amulet obeys.")
        return
    where = PLANES[roll_formula(f"1d{len(PLANES)}", random_source=dice).total - 1]
    cast.lines.append(
        f"{said} The amulet has ideas of its own, and takes the party to {where} instead."
    )


def _who(key: str) -> str:
    """Who a spell goes on. Some that are for the caster alone in a fight go on a friend before."""
    if key in {"mage_armor", "invisibility"}:
        return "ally"
    return "party" if key == "aid" else EVERY_SPELL[key].who


def _targets(party: list[Character], caster: Character, key: str, target: Character | None):
    if _who(key) == "party":
        return [one for one in party if one.current_hp > 0 or one is caster]
    return [target or caster] if _who(key) == "ally" else [caster]


def cast_now(
    session: Session, campaign_id: int, caster_id: int, key: str, *,
    target_id: int | None = None, ritual: bool = False, slot_level: int | None = None,
    choice: str = "", dice: RandomSource | None = None,
) -> str:  # fmt: skip
    """Cast one of the spells the game carries out itself, from the Magic list."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import _require_idle

    if active_encounter(session, campaign_id):
        raise ConflictError("In a fight, cast from the fight panel.")
    _require_idle(session, campaign_id)
    party = _party(session, campaign_id)
    caster = next((one for one in party if one.id == caster_id), None)
    if caster is None:
        raise NotFoundError("That hero is not in this campaign.")
    if not at_once(key):
        raise ValidationError("Cast that one in the story: say what you want it for.")
    target = next((one for one in party if one.id == target_id), None)
    if target_id is not None and target is None:
        raise NotFoundError("That hero is not in this campaign.")
    if key == "enhance_ability" and choice not in ABILITIES:
        raise ValidationError("Choose the ability to enhance.")
    cast = Cast(caster, key, _targets(party, caster, key, target), ritual, choice=choice)
    line = _carry_out(session, campaign_id, cast, slot_level, dice)
    if key == "prayer_of_healing":
        from dndllm26.game.progression import rest_party

        session.commit()
        rest_party(session, campaign_id, "short", 0)
    session.commit()
    return line


def at_once(key: str) -> bool:
    return key in READY_MAGIC or bool(getattr(STORY.get(key), "now", False))


# --- Casting in the player's own words ------------------------------------------------------------

_CASTING = re.compile(r"\bcast(?:s|ing)?\b", re.I)
_RITUAL = re.compile(r"\britual\b", re.I)
_IN_HASTE = re.compile(r"\b(?:quickly|at once|hurried\w*|spell slot|a slot)\b", re.I)


# What may stand between "cast" and a spell's name. "I cast a glance at the light" casts nothing.
_FILLER = (
    r"(?:\s+(?:the|an?|my|our|his|her|their|another|one|last|quick|spells?|ritual|of|again))*\s+"
)


def _named_spell(text: str) -> tuple[str, int] | None:
    """The spell named straight after 'cast', and where its name ends."""
    best: tuple[int, str] | None = None
    for key, spell in EVERY_SPELL.items():
        name = re.escape(spell.name).replace("'", "['’]?")
        found = re.match(rf"{_FILLER}[\"'“‘]?{name}\b", text, re.I)
        if found and (best is None or found.end() > best[0]):
            best = (found.end(), key)
    return (best[1], best[0]) if best else None


def _who_casts(before: str, party: list[Character]) -> Character | None:
    """The party member last named before 'cast', else the hero."""
    named = [
        (found.start(), one) for one in party
        for found in re.finditer(rf"\b{re.escape(one.name.split()[0])}\b", before, re.I)
    ] + [(found.start(), _hero(party)) for found in re.finditer(r"\bI\b", before)]  # fmt: skip
    return max(named, key=lambda pair: pair[0])[1] if named else _hero(party)


def asked_for(party: list[Character], action: str) -> list[tuple[Character, str, str]]:
    """(caster, spell, the words after its name) for each casting in the player's move."""
    found = []
    for match in _CASTING.finditer(action):
        after = action[match.end() :]
        named = _named_spell(after)
        if named is None or not (named[0] in STORY or named[0] in READY_MAGIC
                                 or named[0] in IN_THE_STORY):  # fmt: skip
            continue
        caster = _who_casts(action[: match.start()], party)
        if caster is not None and named[0] not in {key for _who, key, _rest in found}:
            found.append((caster, named[0], after[named[1] :]))
    return (found or _changes_shape(party, action) or items_used(party, action))[:2]


_AS_A_VERB = re.compile(r"\b(?P<verb>poly-?morph|shape-?change)(?:s|ing)?\b(?P<rest>[^.!?]*)", re.I)


def _changes_shape(party: list[Character], action: str) -> list[tuple[Character, str, str]]:
    """ "I polymorph Brom into a hawk", "I shapechange into a troll", and a wizard's "I turn into a cat"."""
    from dndllm26.game.wild_shape import _BECOMES, _which

    if match := _AS_A_VERB.search(action):
        key = "polymorph" if match["verb"].casefold().startswith("poly") else "shapechange"
        caster = _who_casts(action[: match.start()], party)
        if caster is None or not re.search(r"\b(?:in ?to|on)\b", match["rest"]):
            return []
        if (
            key == "polymorph"
            and key not in castable(caster)
            and "true_polymorph" in castable(caster)
        ):
            key = "true_polymorph"
        return [(caster, key, match["rest"])]
    hero, found = _hero(party), _BECOMES.search(action)
    if (
        hero is None
        or found is None
        or hero.character_class == "Druid"
        or action.rstrip().endswith("?")
    ):
        return []
    what = found["what"] or found["other"] or ""
    if not _which(what) or "polymorph" not in castable(hero):
        return []
    return [(hero, "polymorph", f" myself into a {what}")]


_USES = (
    r"\b(?:us(?:e|es|ing)|activat(?:e|es|ing)|invok(?:e|es|ing)|call(?:s|ing)? on|put(?:s|ting)? on|don(?:s|ning)?|"
    r"gaz(?:e|es|ing) into|look(?:s|ing)? (?:in)?to|look(?:s|ing)? through|peer(?:s|ing)? (?:into|through)|"
    r"press(?:es|ing)?|strik(?:e|es|ing)|ring(?:s|ing)?|click(?:s|ing)?|consult(?:s|ing)?)\b[^.!?]{0,30}?"
)


def items_used(party: list[Character], action: str) -> list[tuple[Character, str, str]]:
    """ "I gaze into the crystal ball", "using my helm of teleportation": the item casts its spell. With
    several to choose from, it has to be named."""
    from dndllm26.game.treasury import carried, identify

    found = []
    for bearer in party:
        ready = castings(bearer, story=True)
        by_item: dict[str, list[str]] = {}
        for key, spark in ready.items():
            by_item.setdefault(spark.item, []).append(key)
        for name, _count in carried(bearer):
            item = identify(name)
            if item is None or item.name not in by_item:
                continue
            used = re.search(rf"{_USES}\b{re.escape(name)}\b", action, re.I)
            if used is None:
                continue
            keys = by_item[item.name]
            named = [
                key
                for key in keys
                if re.search(rf"\b{re.escape(EVERY_SPELL[key].name)}\b", action, re.I)
            ]
            if len(keys) > 1 and not named:
                continue
            found.append((bearer, (named or keys)[0], action[used.end() :]))
    return found


def _on_whom(party: list[Character], caster: Character, rest: str) -> Character | None:
    first = [
        (found.start(), one) for one in party
        if (found := re.search(rf"\b{re.escape(one.name.split()[0])}\b", rest, re.I))
    ]  # fmt: skip
    if found := re.search(r"\b(?:me|myself)\b", rest, re.I):
        first.append((found.start(), _hero(party) or caster))
    return min(first, key=lambda pair: pair[0])[1] if first else None


def cast_in_words(
    session: Session, campaign_id: int, request_id: int | None, action: str,
    dice: RandomSource | None = None,
) -> tuple[str, ...]:  # fmt: skip
    """Cast what the player's move says is cast. Returns what the GM has to honour."""
    from dndllm26.game.story_shapes import LENDS, shape_asked, whom

    party = _party(session, campaign_id)
    told, keys = [], []
    for caster, key, rest in asked_for(party, action):
        spell = EVERY_SPELL[key]
        ability = next((one for one in ABILITIES if re.search(rf"\b{one}\b", action, re.I)), "")
        if key == "enhance_ability" and not ability:
            ability = max(ABILITIES, key=lambda one: getattr(caster, one))
        ready = key in castable(caster)
        ritual = ready and is_ritual(key) and (
            bool(_RITUAL.search(action)) or not _IN_HASTE.search(action)
            or not _price(caster, key)[0]
        )  # fmt: skip
        cast = Cast(caster, key, _targets(party, caster, key, _on_whom(party, caster, rest)),
                    ritual, choice=ability if key == "enhance_ability" else "")  # fmt: skip
        if key in LENDS and (shape := shape_asked(session, campaign_id, key, rest)):
            if on := whom(key, caster, party, _on_whom(party, caster, rest), rest):
                cast.shape, cast.on = shape, on
        try:
            with session.begin_nested():
                line = _carry_out(session, campaign_id, cast, None, dice)
        except (ConflictError, ValidationError) as refused:
            session.refresh(caster)
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=refused.message))
            told.append(f"{refused.message} No magic comes.")
            continue
        keys.append(key)
        did = IN_THE_STORY.get(key, spell.text)
        took = " The target resisted it, so it does nothing to them." if cast.resisted else ""
        told.append(f"{line} What it does, exactly: {did}{took}")
    if keys or told:
        from dndllm26.game.campaigns import add_event

        add_event(session, campaign_id, CAST_EVENT, {"spells": keys, "told": told},
                  action_request_id=request_id)  # fmt: skip
    return tuple(told)


def cast_with(session: Session, campaign_id: int, request_ids: Sequence[int]) -> dict[str, list]:
    """What was already cast (and told to the GM) as part of these requests."""
    found: dict[str, list] = {"spells": [], "told": []}
    if not request_ids:
        return found
    for payload in session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == CAST_EVENT,
            col(GameEvent.action_request_id).in_(list(request_ids)),
        )
    ).all():  # fmt: skip
        data = json.loads(payload)
        found["spells"] += data.get("spells", [])
        found["told"] += data.get("told", [])
    return found


# --- How it helps ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Aid:
    edge: str = ""  # a source of advantage
    flat: int = 0
    dice: dict[str, str] = field(default_factory=dict)


def _guide(party: Sequence[Character], going: list[dict[str, Any]]) -> Character | None:
    """A friend (or the hero) who can lay Guidance on this check without dropping another spell."""
    from dndllm26.game.spell_lists import magic_known

    holding = {entry["caster"].id for entry in going if entry.get("focus")}
    return next(
        (one for one in party
         if one.current_hp > 0 and one.id not in holding and "guidance" in magic_known(one)),
        None,
    )  # fmt: skip


def help_on_check(
    session: Session, campaign_id: int, hero: Character, ability: str, skill: str | None,
    action: str,
) -> Aid:  # fmt: skip
    """What the party's magic adds to this ability check."""
    going = at_work(session, campaign_id)
    mine = {entry["key"]: entry for entry in going if _is_on(entry, hero)}
    keys = {entry["key"] for entry in going}
    sneaking, talking = skill == "Stealth", ability == "charisma"
    edge = ""
    if mine.get("enhance_ability", {}).get("choice") == ability:
        edge = "Enhance Ability"
    elif talking and (charm := next(iter(CHARMS & keys), "")):
        edge = EVERY_SPELL[charm].name
    elif sneaking and "invisibility" in mine:
        edge = "Invisibility"
    elif skill in {"Athletics", "Acrobatics"}:
        edge = next((EVERY_SPELL[key].name for key, words in CLIMBERS.items()
                     if key in mine and re.search(rf"\b(?:{words})", action, re.I)), "")  # fmt: skip
    flat = 10 if sneaking and "pass_without_trace" in keys else 0
    # Guidance is spoken aloud with a touch: no good while hiding, or while winning someone over.
    guided = not sneaking and not talking and _guide(_party(session, campaign_id), going)
    return Aid(edge, flat, {"Guidance": "1d4"} if guided else {})


def party_stealth(session: Session, campaign_id: int) -> int:
    going = {entry["key"] for entry in at_work(session, campaign_id)}
    return 10 if "pass_without_trace" in going else 0


def least_on(session: Session, campaign_id: int, hero: Character, ability: str) -> int:
    """Glibness: the least the d20 counts as."""
    if ability.casefold() != "charisma" and SKILL_ABILITIES.get(ability) != "charisma":
        return 0
    return 15 if any(
        entry["key"] == "glibness" and _is_on(entry, hero)
        for entry in at_work(session, campaign_id)
    ) else 0  # fmt: skip


def working(session: Session, campaign_id: int, *keys: str) -> bool:
    return any(entry["key"] in keys for entry in at_work(session, campaign_id))


def has_light(session: Session, campaign_id: int) -> bool:
    return working(session, campaign_id, *LIGHTS)


def sees_by_magic(session: Session, campaign_id: int) -> set[int]:
    return {
        one for entry in at_work(session, campaign_id) if entry["key"] == "darkvision"
        for one in entry["on"]
    }  # fmt: skip


def catch_a_fall(
    session: Session, campaign_id: int, party: Sequence[Character], who: Character | None = None
) -> str:  # fmt: skip
    """Feather Fall, cast by itself by whoever can. Returns the line, or ""."""
    from dndllm26.game.spell_lists import magic_known

    from dndllm26.game.treasury import active_items

    if who is not None and any(
        item.name == "ring of feather falling" for item in active_items(who)
    ):
        return f"{who.name}'s ring of feather falling lets them drift down unhurt."
    for caster in party:
        if caster.current_hp <= 0 or "feather_fall" not in magic_known(caster):
            continue
        how, _label = _price(caster, "feather_fall")
        if how:
            cast = Cast(caster, "feather_fall")
            sheet = _sheet(caster)
            slots = _slots(caster, sheet)
            from dndllm26.game.catalog import slot_for

            slot = slot_for(slots, "1")
            if slot is None:
                continue
            slots[slot] -= 1
            sheet["spell_slots"] = slots
            _write(caster, sheet)
            session.add(caster)
            return (f"{cast.caster.name} casts Feather Fall (level {slot} slot, {slots[slot]} "
                    "left): the fall does no harm.")  # fmt: skip
    return ""


# --- Into a fight, and at rest --------------------------------------------------------------------

_IN_A_FIGHT = {"invisibility": "invisible", "fly": "flying"}


def into_the_fight(session: Session, campaign_id: int, fighters: Sequence[Any]) -> list[str]:
    """What the party had going as the fight begins: invisibility and flight come along, held as in
    any fight. Anything else that took concentration is let go."""
    from dndllm26.game.borrowed import FROM_PARENT
    from dndllm26.game.spell_states import add_state, sheet_of, write
    from dndllm26.game.story_shapes import LENDS, worn

    by_hero = {item.character_id: item for item in fighters if item.character_id}
    said = []
    for entry in at_work(session, campaign_id):
        caster = by_hero.get(entry["caster"].id)
        if not entry.get("focus") or caster is None:
            continue
        name, state = EVERY_SPELL[entry["key"]].name, _IN_A_FIGHT.get(entry["key"])
        friends = [by_hero[one] for one in entry["on"] if one in by_hero]
        if entry["key"] in LENDS and any(worn(sheet_of(one)) for one in friends):
            write(caster, {**sheet_of(caster), "concentrating": {
                "label": name, "condition": "polymorphed", "targets": [one.id for one in friends],
                "spell": FROM_PARENT[entry["key"]]}})  # fmt: skip
            continue
        if state and friends:
            for friend in friends:
                add_state(friend, state)
            write(caster, {**sheet_of(caster), "concentrating": {
                "label": name, "condition": state, "targets": [one.id for one in friends],
                "spell": entry["key"]}})  # fmt: skip
        else:
            said.append(f"{caster.name} lets go of {name} as the fight begins.")
    for item in fighters:
        sheet = sheet_of(item)
        if any(entry.get("focus") for entry in sheet.get(AT_WORK, [])):
            sheet[AT_WORK] = [entry for entry in sheet[AT_WORK] if not entry.get("focus")]
            write(item, sheet)
    return said


def eaten_at_rest(character: Character) -> None:
    """Goodberries lose their magic by the next morning."""
    from dndllm26.game.inventory import parse_entry

    pack = json.loads(character.inventory_json or "[]")
    kept = [one for one in pack if (parse_entry(str(one)) or ("", 0))[0] != BERRIES]
    if len(kept) != len(pack):
        character.inventory_json = json.dumps(kept)


# --- The Magic list -------------------------------------------------------------------------------


def magic_menu(character: Character) -> list[dict[str, Any]]:
    """The hero's spells for the story, with what each would cost right now."""
    from sqlalchemy.orm import object_session

    from dndllm26.game.materials import MATERIALS, affords
    from dndllm26.game.spell_lists import tags

    session = object_session(character)
    party = _party(session, character.campaign_id) if session else [character]  # type: ignore[arg-type]
    menu = []
    for key in castable(character):
        spell = EVERY_SPELL[key]
        how, label = _price(character, key)
        menu.append({
            "key": key, "name": spell.name, "level": spell.level,
            "text": IN_THE_STORY.get(key, spell.text), "tags": [tag for tag in tags(key) if tag != "for the story"],
            "cost": label
            + (f" · {MATERIALS[key][1]}, {MATERIALS[key][0]:,} gp"
               if key in MATERIALS and how != "item" and not wild_companion(character, key) else ""),
            "ready": bool(how) and (how == "item" or wild_companion(character, key) or affords(party, key)),
            "ritual": is_ritual(key) and not wild_companion(character, key),
            "now": at_once(key), "who": _who(key),
            "choices": list(ABILITIES) if key == "enhance_ability" else [],
        })  # fmt: skip
    return menu
