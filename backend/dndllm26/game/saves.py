"""Saving throws the way the rules have them, for the saves Tavernlight rolls.

- Dexterity saves add proficiency for classes trained in them (rogue, ranger, monk, bard).
- Evasion (rogue and monk, level 7): a made Dex save takes no damage, a failed one half.
- Danger Sense (barbarian, level 2): Dex saves roll twice and keep the better.
- Aura of Protection (a conscious paladin of level 6 or more): the whole party adds the
  paladin's Charisma bonus (at least +1) to its saves.
"""

from __future__ import annotations

import json
from collections.abc import Iterable

from dndllm26.db.models import Character
from dndllm26.game.folk import born_resistances
from dndllm26.game.catalog import CLASSES, proficiency_bonus
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.magic_items import immune, mastery, resisted, save_bonus, wears
from dndllm26.game.scores import modifier

EVASION_CLASSES = frozenset({"Rogue", "Monk"})
EVASION_LEVEL = 7
AURA_LEVEL = 6
DANGER_SENSE_LEVEL = 2


def trained_saves(character: Character) -> set[str]:
    """The saves a hero adds proficiency to: their class's, and any from Resilient."""
    from dndllm26.game.subclasses import subclass_of

    own = {str(name).casefold() for name in json.loads(character.saves_json or "[]")}
    own = own or set(CLASSES.get(character.character_class, {}).get("saves", []))
    if subclass_of(character.resources_json) == "gloom_stalker" and character.level >= 7:
        own = own | {"wisdom"}  # Iron Mind
    if character.character_class == "Monk" and character.level >= 14:
        return {"strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"}
    if character.character_class == "Rogue" and character.level >= 15:
        own = own | {"wisdom", "charisma"}  # Slippery Mind
    return own


def aura_bonus(party: Iterable[Character]) -> int:
    """The best Aura of Protection in the party, or 0."""
    return max(
        (
            max(1, modifier(member, "charisma"))
            for member in party
            if member.character_class == "Paladin"
            and member.level >= AURA_LEVEL
            and member.current_hp > 0
        ),
        default=0,
    )


def story_save(
    character: Character,
    party: Iterable[Character],
    ability: str,
    cause: str = "",
    dice: RandomSource | None = None,
    *,
    lifted: str = "",
) -> tuple[int, str]:
    """A saving throw outside a fight, all counted that a hero's sheet and gear have to say.
    Returns the total and, if two dice were rolled, why (" (advantage: Dwarven Resilience)")."""
    from dndllm26.game.ancestry import save_advantage
    from dndllm26.game.exhaustion import exhaustion_penalty
    from dndllm26.game.magic_items import save_bonus, save_edge

    bonus = (
        modifier(character, ability)
        + save_bonus(character)
        + (proficiency_bonus(character.level) if ability in trained_saves(character) else 0)
        + aura_bonus(party)
        - exhaustion_penalty(character)
    )
    edge = lifted or save_advantage(character.ancestry, ability, cause)
    if not edge and "poison" in cause.casefold():
        edge = save_edge(character, "poison")
    if not edge and ability == "dexterity" and character.character_class == "Barbarian":
        edge = "Danger Sense" if character.level >= DANGER_SENSE_LEVEL else ""
    rolls = [roll_formula("1d20", random_source=dice).total for _die in range(2 if edge else 1)]
    return max(rolls) + bonus, f" (advantage: {edge})" if edge else ""


def _evasion_charges(character: Character) -> int:
    from dndllm26.game.wondrous import charges_left

    ring = wears(character, "evade")
    return charges_left(character, ring) if ring else 0


def _fanatical(character: Character) -> bool:
    """Fanatical Focus: a zealot's rage rerolls a failed save."""
    from dndllm26.game.subclasses import subclass_of

    return subclass_of(character.resources_json) == "zealot" and character.level >= 6


def _jesters_luck(character: Character) -> bool:
    from dndllm26.game.curios import luck_today

    return luck_today(character) == "jester"


def dex_save_profile(character: Character, *, aura: int) -> dict[str, object]:
    trained = "dexterity" in trained_saves(character)
    from dndllm26.game.wild_shape import body_bonus

    body = body_bonus(character, "dexterity")
    bonus = (modifier(character, "dexterity") if body is None else body) + aura
    bonus += save_bonus(character)
    if trained:
        bonus += proficiency_bonus(character.level) + mastery(character)
    from dndllm26.game.exhaustion import exhaustion_penalty

    bonus -= exhaustion_penalty(character)
    return {
        "bonus": bonus,
        "evasion": character.character_class in EVASION_CLASSES
        and character.level >= EVASION_LEVEL,
        "advantage": (
            character.character_class == "Barbarian" and character.level >= DANGER_SENSE_LEVEL
        )
        or _jesters_luck(character),
        "reroll": _fanatical(character),
        **(
            {"resist": sorted(resist)}
            if (resist := born_resistances(character) | resisted(character))
            else {}
        ),
        **({"immune": sorted(proof)} if (proof := immune(character)) else {}),
        **({"crit_proof": True} if wears(character, "crit_proof") else {}),
        **({"evade": evading} if (evading := _evasion_charges(character)) else {}),
    }


def passive_save_features(character: Character) -> list[str]:
    """Always-on save features, named for the GM and the hero sheet."""
    found = []
    if character.character_class == "Barbarian" and character.level >= DANGER_SENSE_LEVEL:
        found.append("Danger Sense (advantage on Dex saves)")
    if character.character_class == "Monk" and character.level >= 6:
        found.append("Empowered Strikes (your blows count as magical)")
    if character.character_class == "Paladin" and character.level >= 10:
        found.append("Aura of Courage (the party can't be frightened while you stand)")
    if character.character_class == "Rogue" and character.level >= 7:
        found.append("Reliable Talent (a d20 below 10 counts as 10 on trained skill checks)")
    if character.character_class == "Barbarian" and character.level >= 7:
        found.append("Feral Instinct (initiative rolled twice, keeping the better)")
    if character.character_class in EVASION_CLASSES and character.level >= EVASION_LEVEL:
        found.append("Evasion (no damage on a made Dex save, half on a failed one)")
    if character.character_class == "Paladin" and character.level >= AURA_LEVEL:
        bonus = max(1, modifier(character, "charisma"))
        found.append(f"Aura of Protection (+{bonus} to the party's saves)")
    return found
