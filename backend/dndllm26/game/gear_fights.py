"""What worn and carried magic does by itself while blows fall: a shield that catches arrows, gloves
that snatch them, a helm whose light burns the dead, a stone that swallows spells, and the curses.

What each item is comes from treasury.py. As a fight begins, `flags` notes what a hero has working, and
the rest reads those notes off the fighter's sheet.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from sqlmodel import Session

from dndllm26.db.models import Character, Combatant
from dndllm26.game.damage_types import temper
from dndllm26.game.dice import RollResult, roll_formula
from dndllm26.game.edges import conditions_of
from dndllm26.game.magic_items import wears
from dndllm26.game.monsters import kind_of
from dndllm26.game.scores import modifier
from dndllm26.game.spell_states import (
    Roller,
    add_state,
    drop_state,
    key_of,
    sheet_of,
    strike,
    write,
)
from dndllm26.game.treasury import active_items, weapon_in_hand, worn_items
from dndllm26.game.wondrous import charges_left, lose

TRAITS = (
    "ranged_ac",
    "ranged_half",
    "snares",
    "half_weapons",
    "brittle",
    "undead_light",
    "oath",
    "absorbs",
)
SWORN = "sworn"  # the condition on an oathbow's enemy
OATH_TAKEN = "oath_taken"  # on the sheet until a long rest: one enemy a day
FURY_DC = 15
FURY = "berserk"
# Demon armour's makers know their own.
DEMONS = frozenset({"dretch", "quasit", "vrock", "hezrou", "glabrezu", "nalfeshnee", "marilith", "balor",
                    "incubus", "succubus"})  # fmt: skip
# How strong the spells of the foes who cast are, for a stone that takes only so much.
SPELL_LEVEL = {"mage": 3, "cultist": 2, "priest": 3, "oni": 5, "archmage": 5, "lich": 7}


def flags(character: Character) -> dict[str, Any]:
    """The working magic that matters blow by blow."""
    worn = worn_items(character)
    found: dict[str, Any] = {trait: True for trait in TRAITS if wears(character, trait)}
    from dndllm26.game.curios import luck_today

    if luck := luck_today(character):
        found[luck] = True
    if kinds := sorted({kind for item in worn for kind in item.sworn}):
        found["elemental_bane"] = kinds
    for item in active_items(character):
        if item.curse and "missile attraction" in item.name:
            found["draws_fire"] = True
        if item.curse and item.name.startswith("demon "):
            found["demon_marked"] = True
        if item.curse and item.more_hp:
            found["fury"] = item.name
            held = weapon_in_hand(character)
            if held is None or held.name != item.name:
                found["wants_its_axe"] = True
    return found


def _gear(item: Combatant) -> dict[str, Any]:
    return dict(sheet_of(item).get("gear") or {})


def edges_from_gear(actor: Combatant, target: Combatant) -> tuple[list[str], list[str]]:
    """Advantage and disadvantage that magic items bring to an attack."""
    good, bad = [], []
    mine, theirs = _gear(actor), _gear(target)
    if kind_of(key_of(target)) in mine.get("elemental_bane", ()):
        good.append("Elemental Bane")
    if kind_of(key_of(actor)) in theirs.get("elemental_bane", ()):
        bad.append("Elemental Bane")
    if actor.side != "party":
        return good, bad
    states = conditions_of(actor)
    if mine.get("oath") and SWORN in conditions_of(target):
        good.append("Sworn enemy")
    if mine.get("demon_marked") and key_of(target) in DEMONS:
        bad.append("Demon armor")
    if mine.get("wants_its_axe"):
        bad.append("The cursed axe")
    if "candlelit" in states:
        good.append("Candle of Invocation")
    if mine.get("jester"):
        good.append("The Jester")
    if mine.get("fool"):
        bad.append("The Fool")
    return good, bad


def cover(target: Combatant, *, melee: bool) -> int:
    """An arrow-catching shield is 2 AC more against what's shot."""
    return 2 if not melee and _gear(target).get("ranged_ac") else 0


def draws_fire(
    actor: Combatant, target: Combatant, party: Sequence[Combatant], *, melee: bool
) -> Combatant:
    """A shield of missile attraction pulls every shot at a friend beside its bearer onto the bearer."""
    if melee or actor.side != "enemy":
        return target
    return next(
        (one for one in party
         if one is not target and one.lane == target.lane and one.current_hp > 0 and not one.defeated
         and _gear(one).get("draws_fire")),
        target,
    )  # fmt: skip


def lessened(
    session: Session, target: Combatant, damage: int, used: set[int], events: list[str],
    *, melee: bool, roll: Roller = roll_formula,
) -> int:  # fmt: skip
    """What armour, shield and gloves take off a weapon's blow before anything else does."""
    if damage <= 0 or target.side != "party":
        return damage
    gear = _gear(target)
    if "metal_shell" in conditions_of(target):
        events.append(f"It rings off {target.name}'s armor and does nothing (Metal Shell).")
        return 0
    if gear.get("brittle"):  # one kind of weapon in three does half; the other two do double
        soft = roll("1d3").total > 1
        events.append(
            f"{target.name}'s cursed armor {'gives way: twice the damage' if soft else 'turns half of it'}."
        )
        damage = damage * 2 if soft else damage // 2
    elif gear.get("half_weapons") or (gear.get("ranged_half") and not melee):
        damage //= 2
    if damage and gear.get("snares") and not melee and (target.id or 0) not in used:
        character = session.get(Character, target.character_id) if target.character_id else None
        if character is not None:
            used.add(target.id or 0)
            caught = min(damage, max(0, roll("1d10").total + modifier(character, "dexterity")))
            damage -= caught
            events.append(
                f"{target.name} plucks the shot out of the air." if not damage
                else f"{target.name}'s gloves take {caught} off the shot."
            )  # fmt: skip
    return damage


def light_burns(
    foe: Combatant, everyone: Sequence[Combatant], events: list[str], roll: Roller = roll_formula
) -> bool:
    """A Helm of Brilliance's diamonds burn the undead that come near. True if that ends one."""
    if kind_of(key_of(foe)) != "undead" or foe.lane != "front":
        return False
    bearer = next(
        (
            one
            for one in everyone
            if one.side == "party" and one.current_hp > 0 and _gear(one).get("undead_light")
        ),
        None,
    )
    if bearer is None:
        return False
    hurt, _verdict = temper(key_of(foe), roll("1d6").total, ("radiant",))
    strike(foe, hurt)
    events.append(f"The light of {bearer.name}'s helm burns {foe.name} for {hurt}"
                  + (" and finishes it." if foe.defeated else "."))  # fmt: skip
    return bool(foe.defeated)


# --- The oathbow ------------------------------------------------------------------------------


def swears(
    character: Character, hero: Combatant, target: Combatant, foes: Sequence[Combatant]
) -> str:
    """The first shot at the strongest foe of the day makes it the bow's sworn enemy. Returns the line."""
    held = weapon_in_hand(character)
    sheet = sheet_of(hero)
    if (
        held is None
        or not held.oath
        or sheet.get(OATH_TAKEN)
        or any(SWORN in conditions_of(foe) for foe in foes)
    ):
        return ""
    if any(foe.max_hp > target.max_hp for foe in foes):
        return ""
    add_state(target, SWORN)
    write(hero, {**sheet, OATH_TAKEN: True})
    return f"'Swift death to you who have wronged me.' The oathbow knows {target.name} now."


# --- A stone that swallows spells -------------------------------------------------------------


def swallows(
    session: Session,
    party: Sequence[Combatant],
    events: list[str],
    caster: Combatant,
    used: set[int],
) -> bool:
    """Ioun Stone of Absorption: a reaction, and the foe's spell comes to nothing."""
    level = SPELL_LEVEL.get(key_of(caster))
    if level is None:
        return False
    for one in party:
        if (
            not _gear(one).get("absorbs")
            or (one.id or 0) in used
            or one.current_hp <= 0
            or not one.character_id
        ):
            continue
        character = session.get(Character, one.character_id)
        if character is None:
            continue
        character.resources_json = one.resources_json
        stone = next((item for item in worn_items(character) if item.absorbs >= level), None)
        left = charges_left(character, stone.name) if stone else 0
        if stone is None or left < level:
            continue
        used.add(one.id or 0)
        sheet = json.loads(character.resources_json or "{}")
        sheet["wand_charges"] = {**(sheet.get("wand_charges") or {}), stone.name: left - level}
        character.resources_json = json.dumps(sheet)
        events.append(
            f"{caster.name}'s spell bends in the air and goes into {one.name}'s stone, gone."
        )
        if left - level <= 0:
            lose(character, stone.name)
            events.append("The stone turns gray and drops. It has had its fill.")
        one.resources_json = character.resources_json
        session.add_all([one, character])
        return True
    return False


# --- The berserker's curse --------------------------------------------------------------------


def loses_temper(session: Session, target: Combatant, damage: int, events: list[str]) -> None:
    """Whoever carries the cursed axe and is hurt makes a Wisdom save (DC 15), or goes berserk."""
    from dndllm26.game.combat import _hero_save, _save_total

    if (
        damage <= 0
        or target.current_hp <= 0
        or not _gear(target).get("fury")
        or FURY in conditions_of(target)
    ):
        return
    if _save_total(*_hero_save(session, target, "wisdom", ""), None) >= FURY_DC:
        return
    add_state(target, FURY)
    events.append(f"The axe wakes. {target.name} goes berserk, and friend and foe look the same.")


def lashes_out(
    everyone: Sequence[Combatant], events: list[str], roll: Roller = roll_formula
) -> None:
    """Once a round, somebody berserk swings at whoever is nearest, and it may be a friend."""
    for one in everyone:
        if one.side != "party" or FURY not in conditions_of(one):
            continue
        near = [item for item in everyone if item is not one and item.lane == one.lane and not item.defeated
                and item.current_hp > 0]  # fmt: skip
        if not any(item.side == "enemy" and not item.defeated for item in everyone):
            drop_state(one, FURY)
            continue
        if one.current_hp <= 0 or not near:
            continue
        closest = near[roll(f"1d{len(near)}").total - 1] if len(near) > 1 else near[0]
        if closest.side != "party":
            continue
        shot: RollResult = roll(f"1d20{one.attack_bonus:+d}")
        if shot.total < closest.armor_class:
            events.append(f"{one.name}, berserk, swings at {closest.name} and misses.")
            continue
        hurt = max(1, roll(one.damage_formula).total)
        closest.current_hp = max(0, closest.current_hp - hurt)
        events.append(f"{one.name}, berserk, strikes {closest.name} for {hurt}.")
