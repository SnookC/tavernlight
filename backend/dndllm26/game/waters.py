"""Under water, and over a gap: the 2024 rules for fighting where nobody can breathe, and for jumping.

Down there a blade drags unless it stabs, no arrow flies true, and fire loses half its heat. Whoever
swims by nature or by magic doesn't notice."""

from __future__ import annotations

import json
import re

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, Encounter, WorldState
from dndllm26.game.monsters import MONSTERS, kind_of
from dndllm26.game.types import CharacterSnapshot

WET = "under_water"  # a condition everybody in such a fight has
SLOWED = "slowed_by_water"  # in the fighter's sheet: this one's melee blows drag
_UNDER = re.compile(
    r"\bunder ?water\b|\b(?:under|beneath|below) the (?:\w+ )?(?:waves?|surface|water|sea|lake|river|ocean|ice)\b|"
    r"\b(?:sea|ocean|lake|river)[ -]?(?:floor|bed|bottom)\b|\bbottom of the (?:\w+ )?(?:sea|ocean|lake|river|harbou?r|well)\b|"
    r"\bsubmerged\b", re.I,
)  # fmt: skip
# Everything in the SRD with a Swim Speed, and the sea's own folk.
SWIMMERS = frozenset(
    """aboleth adult_black_dragon adult_bronze_dragon adult_gold_dragon adult_green_dragon adult_white_dragon
    ancient_black_dragon ancient_bronze_dragon ancient_gold_dragon ancient_green_dragon ancient_white_dragon archelon
    black_bear black_dragon_wyrmling bronze_dragon_wyrmling chuul constrictor_snake crab crocodile dragon_turtle
    flying_snake frog giant_constrictor giant_crab giant_crocodile giant_frog giant_octopus giant_seahorse giant_shark
    giant_toad giant_venomous_snake gibbering_mouther gold_dragon_wyrmling green_dragon_wyrmling green_hag
    guardian_naga hippopotamus hunter_shark hydra killer_whale kraken lizardfolk merfolk merrow octopus piranha
    plesiosaurus polar_bear reef_shark sahuagin sea_hag shambling_mound storm_giant swarm_of_piranhas
    swarm_of_venomous_snakes venomous_snake water_elemental white_dragon_wyrmling young_black_dragon
    young_bronze_dragon young_gold_dragon young_green_dragon young_white_dragon""".split()
)
_BITES = frozenset({"beast", "dragon", "monstrosity", "undead"})  # teeth and claws that pierce
_FINS = re.compile(
    r"\b(?:ring of swimming|cloak of the manta ray|ring of water elemental command|gloves of swimming and climbing|"
    r"trident of fish command)\b", re.I,
)  # fmt: skip
_LEAPS = re.compile(
    r"\bi\b[^.!?]{0,50}?\b(?:jump|leap|vault|spring|hop|bound)(?:s|ing)?\b(?! year)|"
    r"\b(?:jump|leap|vault)(?:s|ing)? (?:over|across|up|down|onto|to|the|from|off|for)\b", re.I,
)  # fmt: skip


def under_water(place: str) -> bool:
    return bool(_UNDER.search(place or ""))


def _swims(character: Character) -> bool:
    if character.character_class == "Ranger" and character.level >= 6:
        return True  # Roving
    return bool(_FINS.search(" | ".join(json.loads(character.inventory_json or "[]"))))


def _drags(item: Combatant, character: Character | None) -> bool:
    """Whether this one's own melee blows are slowed down there."""
    from dndllm26.game.damage_types import weapon_type
    from dndllm26.game.weapons import main_weapon

    if character is not None:
        return not _swims(character) and weapon_type(main_weapon(character)[0]) != "piercing"
    key = str(json.loads(item.resources_json or "{}").get("enemy_key") or "")
    if not key:
        return False  # a beast or a spirit at somebody's side
    return key not in SWIMMERS and not (key in MONSTERS and kind_of(key) in _BITES)


def dive(session: Session, encounter: Encounter, everyone: list[Combatant]) -> list[str]:
    """Mark a fight that happens under water, and say so."""
    state = session.exec(
        select(WorldState).where(WorldState.campaign_id == encounter.campaign_id)
    ).first()
    if state is None or not under_water(state.current_location):
        return []
    slow = []
    for item in everyone:
        character = session.get(Character, item.character_id) if item.character_id else None
        sheet = json.loads(item.resources_json or "{}")
        sheet[SLOWED] = _drags(item, character)
        if item.side == "party":
            sheet["path_resist"] = sorted({*sheet.get("path_resist", []), "fire"})
            if sheet[SLOWED]:
                slow.append(item.name)
        item.resources_json = json.dumps(sheet)
        item.conditions_json = json.dumps([*json.loads(item.conditions_json or "[]"), WET])
        session.add(item)
    told = (
        "Under water: melee blows that don't stab have disadvantage, and so does every shot, unless "
        "you swim by nature. Fire does half."
    )
    if slow:
        told += f" That slows {' and '.join(slow)}."
    return [told]


def is_wet(everyone: list[Combatant]) -> bool:
    return any(WET in json.loads(item.conditions_json or "[]") for item in everyone)


def _modifier(score: int) -> int:
    return (score - 10) // 2


def breath(constitution: int) -> str:
    """How long somebody can hold it: 1 + the Constitution modifier in minutes, never under half of one."""
    minutes = 1 + _modifier(constitution)
    if minutes < 1:
        return "30 seconds"
    return f"{minutes} minute{'' if minutes == 1 else 's'}"


def reach(hero: CharacterSnapshot) -> tuple[int, int]:
    """(long jump, high jump) in feet, with a run-up."""
    strength = dict(hero.abilities).get("strength", 10)
    return strength, max(0, 3 + _modifier(strength))


def leap_line(action: str, hero: CharacterSnapshot | None) -> str:
    """For the referee, when somebody jumps: the book says how far, and no die is thrown for that."""
    if hero is None or not _LEAPS.search(re.sub(r"[\"“][^\"”]*[\"”]", "", action)):
        return ""
    far, high = reach(hero)
    return (
        f"JUMPING: with a run-up {hero.name} clears {far} feet and rises {high} feet off the ground; "
        f"from a standstill {far // 2} and {high // 2}. A gap within that is cleared without a roll. "
        "Beyond it, or onto bad ground, it's Strength (Athletics) or Dexterity (Acrobatics)."
    )


def breath_line(action: str, place: str, hero: CharacterSnapshot | None) -> str:
    """For the storyteller, when the hero is under water or on the way there."""
    if hero is None or not (under_water(place) or under_water(action)):
        return ""
    held = breath(dict(hero.abilities).get("constitution", 10))
    return (
        f"UNDER WATER: {hero.name} can hold their breath for {held}, unless magic lets them breathe. "
        "After that every few seconds without air cost a level of exhaustion, which go when they breathe again."
    )
