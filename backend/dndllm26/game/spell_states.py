"""What the lasting states laid by spells do in a fight: to rolls, to armour, and to a foe's turn.

A state is a condition on the fighter. When it needs remembering how it ends (a save each turn, or
at the end of the next turn), the facts sit on the fighter's sheet under HOLDS:
{state: {"dc", "ability", "label", "lasts", "by", "prick"}}.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from typing import Any

from dndllm26.db.models import Combatant
from dndllm26.game.bosses import foe_save_bonus
from dndllm26.game.damage_types import temper
from dndllm26.game.dice import RollResult, roll_formula
from dndllm26.game.edges import conditions_of
from dndllm26.game.monsters import kind_of

Roller = Callable[..., RollResult]
HOLDS = "holds"
KEEN = "keen"
IMAGES = "images"
FROST = "frost"
# Foes in these states do nothing with their turn. The line is what the table hears.
IDLE = {
    "commanded": "{foe} grovels on the ground and loses its turn.",
    "drowsy": "{foe} sways on its feet, half asleep, and loses its turn.",
    "laughing": "{foe} is helpless with laughter and loses its turn.",
    "paralyzed": "{foe} is held fast and can't act.",
    "retching": "{foe} doubles over retching and loses its turn.",
    "swayed": "{foe} sees no reason to fight.",
    "sheep": "{foe} crops the grass.",
    "fleeing": "{foe} cowers as far away as it can get.",
    "busy": "{foe} has its hands full and loses its turn.",
    "choking": "{foe} sneezes and chokes, and can do nothing else.",
    "stunned_long": "{foe} stands stunned and loses its turn.",
    "banished": "",
    "enclosed": "",
}
AWAY = frozenset({"banished", "enclosed"})  # not here at all, or shut in where nothing reaches
OUT_OF_IT = frozenset(
    {"banished", "enclosed", "sheep", "swayed"}
)  # no use hitting while others stand
FRAGILE = frozenset(
    {"swayed", "sheep", "sleeping", "drowsy", "abjured", "entranced"}
)  # a blow ends it
WORSENS = {"drowsy": "sleeping"}  # what a second failed save brings
BREAK_LINES = {
    "paralyzed": "{foe} breaks free of the spell.",
    "blinded": "{foe} can see again.",
    "frightened": "{foe} masters its fear.",
    "fleeing": "{foe} masters its fear.",
    "laughing": "{foe} stops laughing.",
    "drowsy": "{foe} shakes off the drowsiness.",
    "confused": "{foe}'s head clears.",
    "poisoned": "{foe} throws off the poison.",
    "searing": "{foe} beats out the flames.",
    "choking": "{foe} gets its breath back.",
    "stunned_long": "{foe} comes to its senses.",
}
# States that take hold of a mind: machines and the mindless dead have none.
MIND_STATES = frozenset({"maddened", "swayed", "confused", "laughing", "drowsy", "sleeping",
                         "entranced", "commanded", "phantom", "nightmare", "fleeing", "frightened",
                         "challenged", "dancing"})  # fmt: skip
MINDLESS = frozenset({"construct", "ooze", "plant"})
OUTSIDERS = frozenset({"fiend", "celestial", "elemental", "fey", "aberration"})
CASTERS = frozenset({"mage", "priest", "cultist", "lich", "archmage", "oni"})


def sheet_of(item: Combatant) -> dict[str, Any]:
    try:
        return dict(json.loads(item.resources_json or "{}"))
    except (TypeError, ValueError):
        return {}


def write(item: Combatant, sheet: dict[str, Any]) -> None:
    item.resources_json = json.dumps(sheet)


def key_of(item: Combatant) -> str:
    return str(sheet_of(item).get("enemy_key") or "")


def add_state(item: Combatant, state: str) -> None:
    states = json.loads(item.conditions_json or "[]")
    if state not in states:
        item.conditions_json = json.dumps([*states, state])


def drop_state(item: Combatant, state: str) -> None:
    states = json.loads(item.conditions_json or "[]")
    if state in states:
        item.conditions_json = json.dumps([held for held in states if held != state])
    sheet = sheet_of(item)
    if state in sheet.get(HOLDS, {}):
        sheet[HOLDS].pop(state)
        if not sheet[HOLDS]:
            sheet.pop(HOLDS)
        write(item, sheet)


def hold(item: Combatant, state: str, **facts: object) -> None:
    add_state(item, state)
    sheet = sheet_of(item)
    sheet.setdefault(HOLDS, {})[state] = facts
    write(item, sheet)


def holds(item: Combatant) -> dict[str, dict[str, Any]]:
    return dict(sheet_of(item).get(HOLDS, {}))


def away(item: Combatant) -> bool:
    """Banished: neither here to act nor to be struck."""
    return bool(AWAY & conditions_of(item))


def immune_to_state(item: Combatant, state: str) -> bool:
    """Some foes can't be poisoned, charmed or put to sleep."""
    from dndllm26.game.monsters import immune_to

    key = key_of(item)
    kind = kind_of(key)
    if state == "poisoned" or state == "retching":
        return "poison" in immune_to(key)
    if state in {"drowsy", "sleeping"} and (kind == "undead" or "elf" in key or key == "drow"):
        return True
    return state in MIND_STATES and kind in MINDLESS


# --- Rolls ------------------------------------------------------------------------------------


def attack_shift(actor: Combatant, target: Combatant, roll: Roller = roll_formula) -> int:
    """Dice added to or taken off an attack roll: Bless and Bane, Blade Ward, Synaptic Static."""
    mine, theirs = conditions_of(actor), conditions_of(target)
    shift = 0
    if "blessed" in mine:
        shift += roll("1d4").total
    if "baned" in mine:
        shift -= roll("1d4").total
    if "muddled" in mine:
        shift -= roll("1d6").total
    if "warded" in theirs:
        shift -= roll("1d4").total
    if "sundered" in theirs and (holds(target).get("sundered") or {}).get("by") != actor.id:
        shift += 5
        drop_state(target, "sundered")
    return shift


def keen(item: Combatant) -> tuple[int, str]:
    """A weapon made magical by a spell: (bonus to hit and damage, more dice)."""
    if "keen" not in conditions_of(item):
        return 0, ""
    held = sheet_of(item).get(KEEN) or {}
    return int(held.get("bonus", 1)), str(held.get("die", ""))


def blow_bonus(actor: Combatant, roll: Roller = roll_formula) -> int:
    """What spells add to a weapon hit's damage."""
    mine = conditions_of(actor)
    more = sum(roll("1d4").total for state in ("favored", "enlarged") if state in mine)
    if "elementals" in mine:
        more += roll(str((holds(actor).get("elementals") or {}).get("dice", "2d8"))).total
    bonus, die = keen(actor)
    return more + bonus + (roll(die).total if die else 0)


def blow_weakened(actor: Combatant, damage: int, roll: Roller = roll_formula) -> int:
    if "weakened" in conditions_of(actor) and damage > 0:
        return max(0, damage - roll("1d8").total)
    if "shrunken" in conditions_of(actor) and damage > 0:
        return max(1, damage - roll("1d4").total)
    return damage


def defense(item: Combatant, armor_class: int) -> int:
    """Armour class with the spells on this fighter counted."""
    states = conditions_of(item)
    if "wild_shape" in states:  # a beast's hide in place of armour
        armor_class = int(sheet_of(item).get("wild_ac", armor_class))
    if "mage_armor" in states:
        armor_class = max(armor_class, 13 + item.dexterity_modifier)
    if "barkskin" in states:
        armor_class = max(armor_class, 17)
    if "shielded" in states:
        armor_class += 5
    if "aegis" in states:
        armor_class += 2
    if "bonded" in states:
        armor_class += 1
    if "rodlight" in states:
        armor_class += 1
    if "defending" in states:
        armor_class += 3
    if {"bulwark", "smite_guard"} & states:  # cover doesn't add up
        armor_class += 2
    if "footwork" in states:
        armor_class += int((holds(item).get("footwork") or {}).get("amount", 0))
    if "hasted" in states:
        armor_class += 2
    if "sluggish" in states:
        armor_class -= 2
    return armor_class


def save_shift(item: Combatant, ability: str | None = None, roll: Roller = roll_formula) -> int:
    """What spells do to a foe's saving throw. Mind Sliver's sting is used up by it."""
    states = conditions_of(item)
    shift = 0
    if "baned" in states:
        shift -= roll("1d4").total
    if "rattled" in states:
        shift -= roll("1d4").total
        drop_state(item, "rattled")
    if "sluggish" in states and ability == "dexterity":
        shift -= 2
    return shift


# --- A foe's turn -----------------------------------------------------------------------------


def ongoing_harm(foe: Combatant, events: list[str], roll: Roller = roll_formula) -> bool:
    """Flames, acid and nightmares that bite each turn. True if they drop the foe."""
    kinds = {
        "searing": ("fire",), "corroding": ("acid",), "phantom": ("psychic",),
        "nightmare": ("psychic",), "restrained": ("piercing",),
    }  # fmt: skip
    for state, facts in holds(foe).items():
        dice = str(facts.get("prick") or "")
        if not dice or state not in conditions_of(foe):
            continue
        hurt, _verdict = temper(
            key_of(foe), roll(dice).total, tuple(facts.get("types") or kinds.get(state, ()))
        )
        if hurt <= 0:
            continue
        foe.current_hp = max(0, foe.current_hp - hurt)
        foe.defeated = foe.current_hp == 0
        events.append(
            f"{facts.get('label', 'The spell')} hurts {foe.name} for {hurt}"
            + (" and finishes it." if foe.defeated else ".")
        )
        if state == "corroding":
            drop_state(foe, state)
        if foe.defeated:
            return True
    return False


def idle_turn(foe: Combatant, events: list[str]) -> bool:
    """True when a spell costs the foe its whole turn."""
    states = conditions_of(foe)
    idle = next((state for state in IDLE if state in states), None)
    if idle is None:
        return False
    if IDLE[idle]:
        events.append(IDLE[idle].format(foe=foe.name))
    if idle in {"commanded", "retching", "busy"}:
        drop_state(foe, idle)
    return True


def maddened_turn(
    foe: Combatant, everyone: Sequence[Combatant], events: list[str], roll: Roller = roll_formula
) -> bool:
    """Crown of Madness and Dominate Person: the foe strikes its own side."""
    if "maddened" not in conditions_of(foe):
        return False
    victim = next(
        (item for item in everyone
         if item is not foe and item.side == "enemy" and not item.defeated and not away(item)),
        None,
    )  # fmt: skip
    if victim is None:
        events.append(f"{foe.name} stands with empty eyes and does nothing.")
        return True
    hurt = max(1, roll(foe.damage_formula).total)
    if roll("1d20").total + foe.attack_bonus < victim.armor_class:
        events.append(f"{foe.name} turns on {victim.name}, and misses.")
        return True
    strike(victim, hurt)
    events.append(
        f"{foe.name} turns on {victim.name} for {hurt} damage"
        + (", and drops it." if victim.defeated else ".")
    )
    return True


def strike(foe: Combatant, damage: int) -> None:
    """Take damage off a foe; a blow wakes sleepers and breaks gentler spells."""
    foe.current_hp = max(0, foe.current_hp - damage)
    foe.defeated = foe.current_hp == 0
    if damage > 0:
        for state in FRAGILE & conditions_of(foe):
            drop_state(foe, state)


def shake_off(foe: Combatant, events: list[str], roll: Roller = roll_formula) -> None:
    """At the end of its turn a foe saves again against whatever has hold of it."""
    for state, facts in holds(foe).items():
        if state not in conditions_of(foe) or foe.defeated:
            continue
        if facts.get("fresh"):  # laid on it after its turn: it hasn't had one under it yet
            sheet = sheet_of(foe)
            sheet[HOLDS][state].pop("fresh")
            write(foe, sheet)
            continue
        if facts.get("lasts") != "save":
            continue
        ability = str(facts.get("ability") or "wisdom")
        total = roll("1d20").total + foe_save_bonus(foe, ability) + save_shift(foe, ability, roll)
        made = total >= int(facts.get("dc", 13))
        if state == "petrifying":
            _petrify(foe, facts, made, events)
        elif made:
            drop_state(foe, state)
            events.append(
                BREAK_LINES.get(state, "{foe} shakes off {spell}.").format(
                    foe=foe.name, spell=facts.get("label", "the spell")
                )
            )
        elif state in WORSENS:
            drop_state(foe, state)
            add_state(foe, WORSENS[state])
            events.append(f"{foe.name} falls fast asleep.")


def _petrify(foe: Combatant, facts: dict[str, Any], made: bool, events: list[str]) -> None:
    """Three saves made shake off Flesh to Stone; three failed (the first one counts) end it."""
    tally = "made" if made else "failed"
    sheet = sheet_of(foe)
    mine = sheet[HOLDS]["petrifying"]
    mine[tally] = int(facts.get(tally, 0 if made else 1)) + 1
    write(foe, sheet)
    if mine.get("made", 0) >= 3:
        drop_state(foe, "petrifying")
        events.append(f"The stone falls away from {foe.name}.")
    elif mine.get("failed", 0) >= 3:
        foe.defeated = True
        foe.current_hp = 0
        events.append(f"{foe.name} turns to stone.")
    else:
        events.append(
            f"{foe.name} strains against the creeping stone."
            if made
            else f"The stone creeps higher up {foe.name}."
        )


def next_turn(everyone: Sequence[Combatant]) -> None:
    """The caster's turn has come round again: states that last until then are over."""
    for item in everyone:
        for state, facts in holds(item).items():
            if facts.get("lasts") != "turn":
                continue
            if facts.get("old"):
                drop_state(item, state)
            else:
                sheet = sheet_of(item)
                sheet[HOLDS][state]["old"] = True
                write(item, sheet)
