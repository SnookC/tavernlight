"""Creatures that fight on the party's side without a character sheet: a Beast Master's beast, a
spirit answering a call.

They are fighters like any other, marked with "creature" on their sheet. A beast acts only at its
master's command (path_acts.py); a spirit takes turns of its own. Either is gone, for this fight at
least, when it reaches 0 HP.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

from sqlmodel import Session

from dndllm26.db.models import Character, Combatant, Encounter
from dndllm26.game.casting import spell_numbers
from dndllm26.game.catalog import slot_for
from dndllm26.game.path_choices import picked
from dndllm26.game.scores import modifier
from dndllm26.game.subclasses import subclass_of

BEAST_HP = "beast_hp"  # on the ranger's sheet: what the beast has left, or missing when it's whole


def is_creature(item: Combatant) -> bool:
    return item.side == "party" and item.character_id is None


def sheet_of(item: Combatant) -> dict:
    return json.loads(item.resources_json or "{}")


def beast_facts(character: Character) -> dict[str, object] | None:
    """The numbers of a Beast Master's companion, by the ranger's level (2024 rules)."""
    if subclass_of(character.resources_json) != "beast_master" or character.level < 3:
        return None
    wise = modifier(character, "wisdom")
    sky = picked(character, "beast_of_the_sky")
    return {
        "name": f"{character.name}'s {'hawk' if sky else 'wolf'}",
        "creature": "hawk" if sky else "wolf",
        "most": 4 + 4 * character.level if sky else 5 + 5 * character.level,
        "ac": 13 + wise,
        "attack": spell_numbers(character)[0],
        "damage": f"1d4+{3 + wise}" if sky else f"1d8+{2 + wise}",
        "sky": sky,
    }


def beast_hp(character: Character) -> tuple[int, int] | None:
    """(what the beast has left, its most), or None for heroes without one."""
    facts = beast_facts(character)
    if facts is None:
        return None
    most = int(str(facts["most"]))
    left = json.loads(character.resources_json or "{}").get(BEAST_HP)
    return (most if left is None else max(0, min(most, int(left))), most)


def _join(
    session: Session, encounter: Encounter, master: Combatant, *, name: str, hp: int, most: int,
    ac: int, attack: int, damage: str, sheet: dict,
) -> Combatant:  # fmt: skip
    ally = Combatant(
        encounter_id=encounter.id, name=name, side="party", lane="front",
        initiative=master.initiative, max_hp=most, current_hp=hp, armor_class=ac,
        dexterity_modifier=2, attack_bonus=attack, damage_formula=damage,
        resources_json=json.dumps({**sheet, "of": master.id}),
    )  # fmt: skip
    session.add(ally)
    session.flush()
    return ally


def bring_beast(
    session: Session, encounter: Encounter, character: Character, master: Combatant
) -> Combatant | None:
    """The beast walks into the fight at its master's side, if it's alive."""
    facts, hp = beast_facts(character), beast_hp(character)
    if facts is None or hp is None or hp[0] <= 0:
        return None
    return _join(
        session, encounter, master, name=str(facts["name"]), hp=hp[0], most=hp[1],
        ac=int(str(facts["ac"])), attack=int(str(facts["attack"])), damage=str(facts["damage"]),
        sheet={"creature": facts["creature"], "beast": True},
    )  # fmt: skip


@dataclass(frozen=True)
class Spirit:
    """A summoned creature, as its spell makes it from a slot of this level."""

    name: str
    slot: int
    hp: Callable[[int], int]
    ac: Callable[[int], int]
    damage: Callable[[int], str]
    kind: str  # what its blows deal
    shoots: bool = False  # it strikes the back lane too, from there
    swings: int = 0  # attacks a turn; 0 for half the slot's level, as most spirits have


SPIRITS: dict[str, Spirit] = {
    "fey_spirit": Spirit("Fey Spirit", 3, lambda slot: 30 + 10 * (slot - 3), lambda slot: 12 + slot,
                         lambda slot: f"2d6+{3 + slot}", "psychic"),
    "draconic_spirit": Spirit("Draconic Spirit", 5, lambda slot: 50 + 10 * (slot - 5),
                              lambda slot: 14 + slot, lambda slot: f"1d6+{4 + slot}", "piercing"),
    "aberrant_spirit": Spirit("Aberrant Spirit", 5, lambda slot: 40 + 10 * (slot - 4),
                              lambda slot: 11 + slot, lambda slot: f"1d8+{3 + slot}", "psychic",
                              True),
    # An Illusionist's phantom has half the usual hit points.
    "phantom_beast": Spirit("Phantom Beast", 3, lambda slot: (30 + 10 * (slot - 3)) // 2,
                            lambda slot: 12 + slot, lambda slot: f"2d6+{3 + slot}", "psychic"),
    "steed": Spirit("Otherworldly Steed", 2, lambda slot: 5 + 10 * slot, lambda slot: 10 + slot,
                    lambda slot: f"1d8+{slot}", "radiant", swings=1),
    "insect": Spirit("Giant Insect", 4, lambda slot: 30 + 10 * (slot - 4), lambda slot: 11 + slot,
                     lambda slot: f"1d6+1d4+{3 + slot}", "piercing"),
    # One swarm for all the objects: servants.py gives it as many blows as there are of them.
    "objects": Spirit("Swarm of Objects", 5, lambda slot: 10, lambda slot: 15,
                      lambda slot: f"{1 + max(0, slot - 5)}d4+3", "force"),
}  # fmt: skip


def call_spirit(
    session: Session, encounter: Encounter, character: Character, caller: Combatant, kind: str,
    slot: int = 0,
) -> Combatant:  # fmt: skip
    spirit = SPIRITS[kind]
    slot = max(slot, spirit.slot)
    ally = _join(
        session, encounter, caller, name=spirit.name, hp=spirit.hp(slot), most=spirit.hp(slot),
        ac=spirit.ac(slot), attack=spell_numbers(character)[0], damage=spirit.damage(slot),
        sheet={
            "creature": kind, "swings": spirit.swings or slot // 2, "deals": spirit.kind,
            **({"gear": {"shoots": True}} if spirit.shoots else {}),
        },
    )  # fmt: skip
    if spirit.shoots:
        ally.lane = "back"
    return ally


def call_flumph(session: Session, encounter: Encounter, caller: Combatant) -> Combatant:
    """A small friend from a surge of wild magic."""
    return _join(
        session, encounter, caller, name="Flumph", hp=7, most=7, ac=12, attack=4, damage="1d4+2",
        sheet={"creature": "flumph", "swings": 1, "deals": "acid"},
    )  # fmt: skip


def call_fey(
    session: Session, encounter: Encounter, character: Character, caller: Combatant
) -> Combatant:
    """The fey spirit of Summon Fey."""
    return call_spirit(session, encounter, character, caller, "fey_spirit")


def keep_beasts(session: Session, everyone: list[Combatant]) -> None:
    """After a fight, the beast's wounds stay with it."""
    for item in everyone:
        sheet = sheet_of(item)
        if sheet.get("beast") is not True:
            continue
        master = next((one for one in everyone if one.id == sheet.get("of")), None)
        character = (
            session.get(Character, master.character_id) if master and master.character_id else None
        )
        if master is None or character is None:
            continue
        for holder in (master, character):
            own = json.loads(holder.resources_json or "{}")
            own[BEAST_HP] = max(0, item.current_hp)
            holder.resources_json = json.dumps(own)
            session.add(holder)


def tend_beast(character: Character, sheet: dict) -> str:
    """A short rest: a hurt beast recovers half its hit points, and a fallen one comes back for
    the ranger's lowest spell slot. Returns a line about it, or ''."""
    facts = beast_facts(character)
    if facts is None or sheet.get(BEAST_HP) is None:
        return ""
    most, left = int(str(facts["most"])), int(sheet[BEAST_HP])
    if left >= most:
        return ""
    if left <= 0:
        slot = slot_for(sheet.get("spell_slots", {}), "1")
        if slot is None:
            return ""
        sheet["spell_slots"][slot] -= 1
        sheet.pop(BEAST_HP)
        return f"{facts['name']} is back on its feet (a level {slot} spell slot)."
    sheet[BEAST_HP] = min(most, left + most // 2)
    return f"{facts['name']} licks its wounds: {sheet[BEAST_HP]} of {most} HP."
