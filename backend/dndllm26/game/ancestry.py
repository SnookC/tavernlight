"""What an ancestry brings to the table, beyond scores, speed and darkvision.

- Halfling, Lucky: a natural 1 on the hero's d20 is rolled again, and the new roll stands.
- Half-Orc, Relentless Endurance: dropping to 0 HP leaves them on 1 instead, once a long rest.
- Tiefling, Hellish Resistance: half damage from fire.
- Dwarf, Dwarven Resilience: half damage from poison.
- Dragonborn, Breath Weapon: a fight action (see combat.breath_dice and breath_uses_left).
- On saving throws in the story: Gnome Cunning (Int/Wis/Cha), Dwarven Resilience (poison),
  Fey Ancestry (elves, charm) and Brave (halflings, fear) roll with advantage.
"""

from __future__ import annotations

import json
import re

from sqlmodel import Session

from dndllm26.db.models import Character, Combatant
from dndllm26.game.dice import RandomSource, roll_formula

RESISTANCES: dict[str, frozenset[str]] = {
    "tiefling": frozenset({"fire"}),
    "dwarf": frozenset({"poison"}),
}
TRAITS: dict[str, tuple[str, ...]] = {
    "halfling": (
        "Lucky (a natural 1 on your d20 is rolled again)",
        "Brave (advantage on saving throws against fear)",
    ),
    "half-orc": (
        "Relentless Endurance (drop to 1 HP instead of 0, once a long rest)",
        "Menacing (trained in Intimidation)",
    ),
    "tiefling": ("Hellish Resistance (half damage from fire)",),
    "dwarf": (
        "Dwarven Resilience (half damage from poison, advantage on saving throws against it)",
        "Dwarven Toughness (one more hit point every level)",
    ),
    "elf": (
        "Fey Ancestry (advantage on saving throws against being charmed)",
        "Keen Senses (trained in Perception)",
    ),
    "half-elf": ("Fey Ancestry (advantage on saving throws against being charmed)",),
    "gnome": ("Gnome Cunning (advantage on Intelligence, Wisdom and Charisma saving throws)",),
    "dragonborn": (
        "Breath Weapon (1d10 at every foe, 2d10 from level 5, 3d10 from 11; "
        "as many times as your proficiency bonus between long rests)",
    ),
}
RELENTLESS_FLAG = "relentless_used"


def ancestry_traits(ancestry: str) -> list[str]:
    return list(TRAITS.get((ancestry or "").casefold(), ()))


def resistances(ancestry: str) -> set[str]:
    return set(RESISTANCES.get((ancestry or "").casefold(), frozenset()))


_ELEMENT_WORDS = {
    "fire": re.compile(
        r"\b(?:fire|flames?|burn(?:s|ed|ing|t)?|scald(?:ed)?|brazier|embers?)\b", re.I
    ),
    "poison": re.compile(r"\b(?:poison(?:ed|ous)?|venom(?:ous)?|toxin|toxic)\b", re.I),
}


def resisted_element(ancestry: str, cause: str) -> str | None:
    """The element an ancestry shrugs off half of, if the story's cause names it."""
    for element in sorted(resistances(ancestry)):
        words = _ELEMENT_WORDS.get(element)
        if words and words.search(cause or ""):
            return element
    return None


def stays_up(character: Character) -> bool:
    """Spend a half-orc's Relentless Endurance outside a fight. True if they stay on 1 HP."""
    if (character.ancestry or "").casefold() != "half-orc":
        return False
    resources = json.loads(character.resources_json or "{}")
    if resources.get(RELENTLESS_FLAG):
        return False
    resources[RELENTLESS_FLAG] = True
    character.resources_json = json.dumps(resources)
    character.current_hp = 1
    return True


def kept_d20(formula: str, rolls: list[int]) -> int:
    """The d20 that counts: the higher with advantage, the lower with disadvantage."""
    if formula.startswith("2d20kh1"):
        return max(rolls)
    if formula.startswith("2d20kl1"):
        return min(rolls)
    return rolls[0]


def lucky(
    ancestry: str, formula: str, rolls: list[int], source: RandomSource | None
) -> tuple[list[int], str]:
    """A halfling's d20 roll with any kept 1 rolled again. Returns the rolls and a note."""
    if (ancestry or "").casefold() != "halfling" or not rolls:
        return rolls, ""
    if not formula.startswith(("1d20", "2d20kh1", "2d20kl1")):
        return rolls, ""
    if kept_d20(formula, rolls) != 1:
        return rolls, ""
    again = roll_formula("1d20", random_source=source).rolls[0]
    changed = list(rolls)
    changed[changed.index(1)] = again
    return changed, "Lucky: the 1 is rolled again"


def relentless_endurance(session: Session, target: Combatant, events: list[str]) -> None:
    """A half-orc knocked to 0 HP stays up on 1, once until a long rest."""
    if (
        target.side != "party"
        or target.current_hp > 0
        or target.defeated
        or not target.character_id
    ):
        return  # (no help against a blow that kills outright)
    character = session.get(Character, target.character_id)
    if character is None or (character.ancestry or "").casefold() != "half-orc":
        return
    resources = json.loads(character.resources_json or "{}")
    if resources.get(RELENTLESS_FLAG):
        return
    resources[RELENTLESS_FLAG] = True
    character.resources_json = json.dumps(resources)
    held = json.loads(target.resources_json or "{}")
    held[RELENTLESS_FLAG] = True
    target.resources_json = json.dumps(held)
    target.current_hp = 1
    session.add(character)
    session.add(target)
    events.append(f"{target.name} refuses to fall and stays up with 1 HP (Relentless Endurance).")


_SAVE_WORDS = {
    "dwarf": ("Dwarven Resilience", _ELEMENT_WORDS["poison"]),
    "elf": ("Fey Ancestry", re.compile(r"\b(?:charm(?:s|ed|ing)?|beguil\w*|enthrall\w*)\b", re.I)),
    "halfling": (
        "Brave",
        re.compile(r"\b(?:fear\w*|frighten\w*|terr(?:or|ified|ifying)|dread|panic\w*)\b", re.I),
    ),
}


SAVE_TRAITS = frozenset(
    {"Gnome Cunning", "Dwarven Resilience", "Fey Ancestry", "Brave", "Danger Sense"}
)


def save_advantage(ancestry: str, ability: str, cause: str) -> str | None:
    """The ancestry trait that gives advantage on this saving throw, if any."""
    key = (ancestry or "").casefold()
    if key == "half-elf":
        key = "elf"
    if key == "gnome" and ability in {"intelligence", "wisdom", "charisma"}:
        return "Gnome Cunning"
    found = _SAVE_WORDS.get(key)
    if found and found[1].search(cause or ""):
        return found[0]
    return None


def is_saving_throw(ability: str, skill: str | None) -> bool:
    return "sav" in f"{ability} {skill or ''}".casefold()
