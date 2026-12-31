"""What a hero's Weapon Attack deals: the weapon in their pack plus their attack ability.

The first weapon in the pack is the one they fight with. Fighters, rogues and other martial
heroes add their attack ability (Strength or Dexterity); spellcasters swing with the better of
the two. Monks may use their martial arts die instead when it is bigger. A hero with no weapon
fights with whatever is at hand (1d4).
"""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character
from dndllm26.game.inventory import parse_entry
from dndllm26.game.scores import modifier as score_modifier
from dndllm26.game.scores import score
from dndllm26.game.treasury import base_name

WEAPON_DICE: dict[str, str] = {
    "dagger": "1d4", "club": "1d4", "sling": "1d4", "dart": "1d4", "whip": "1d4",
    "sickle": "1d4", "light hammer": "1d4",
    "handaxe": "1d6", "javelin": "1d6", "mace": "1d6", "quarterstaff": "1d6", "spear": "1d6",
    "shortsword": "1d6", "scimitar": "1d6", "shortbow": "1d6", "hand crossbow": "1d6",
    "light crossbow": "1d8", "longsword": "1d8", "rapier": "1d8", "battleaxe": "1d8",
    "warhammer": "1d8", "flail": "1d8", "morningstar": "1d8", "war pick": "1d8",
    "trident": "1d8", "longbow": "1d8", "greatclub": "1d8",
    "heavy crossbow": "1d10", "glaive": "1d10", "halberd": "1d10", "pike": "1d10",
    "lance": "1d10",
    "greataxe": "1d12", "greatsword": "2d6", "maul": "2d6",
    "pistol": "1d10", "musket": "1d12",
}  # fmt: skip
BARE_HANDS = "1d4"
MIND_BLADE = "psychic blade"  # a Soulknife's weapon: made of thought, so it's never in the pack
BLADE = "blade_in_hand"  # on the sheet: False when a Soulknife fights with a weapon instead
TWO_HANDED_NAMES = frozenset(
    {"greataxe", "greatsword", "maul", "glaive", "halberd", "pike", "greatclub", "lance",
     "heavy crossbow", "light crossbow", "longbow", "shortbow", "musket"}
)  # fmt: skip
RANGED = frozenset(
    {"shortbow", "longbow", "light crossbow", "heavy crossbow", "hand crossbow", "sling", "dart",
     "pistol", "musket"}
)  # fmt: skip


VERSATILE: dict[str, str] = {
    "longsword": "1d10", "battleaxe": "1d10", "warhammer": "1d10",
    "quarterstaff": "1d8", "spear": "1d8", "trident": "1d10", "war pick": "1d10",
}  # fmt: skip


def can_make_blades(character: Character) -> bool:
    from dndllm26.game.subclasses import subclass_of

    return character.level >= 3 and subclass_of(character.resources_json) == "soulknife"


def holds_blade(character: Character) -> bool:
    """A Soulknife fighting with a blade of thought rather than a weapon from the pack."""
    return can_make_blades(character) and bool(
        json.loads(character.resources_json or "{}").get(BLADE, True)
    )


def main_weapon(character: Character) -> tuple[str, str]:
    """The weapon the hero fights with and its dice; ('', '1d4') with none. A versatile weapon
    (longsword, spear...) is held in two hands, for its bigger die, unless the hero carries a shield."""
    if holds_blade(character):
        return MIND_BLADE, "1d6"
    pack = json.loads(character.inventory_json or "[]")
    up = aloft(character)
    for entry in pack:
        parsed = parse_entry(entry)
        if not parsed or parsed[0].casefold() == up:
            continue
        name = base_name(parsed[0])
        if name in WEAPON_DICE:
            if name in VERSATILE and not _has_shield(pack):
                return name, VERSATILE[name]
            return name, WEAPON_DICE[name]
    from dndllm26.game.fighting_styles import knows_style

    if knows_style(character.resources_json, "unarmed_fighting"):
        return "", "1d6" if _has_shield(pack) else "1d8"
    return "", BARE_HANDS


def main_entry(character: Character) -> str:
    """The pack's own name for the weapon in hand ('+1 rapier'), or ''."""
    if holds_blade(character):
        return MIND_BLADE
    up = aloft(character)
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(entry)
        if parsed and base_name(parsed[0]) in WEAPON_DICE and parsed[0].casefold() != up:
            return parsed[0]
    return ""


def aloft(character: Character) -> str:
    """The dancing sword that is fighting by itself just now, and so isn't in the hand; or ''."""
    from dndllm26.game.treasury import aloft_now

    return aloft_now(character)


def weapon_in_hand(session: Session, campaign_id: int) -> str:
    """What the storyteller should see the hero swing: not an arrow when it's a rapier."""
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    return main_entry(hero) if hero else ""


def _has_shield(pack: list) -> bool:
    from dndllm26.game.armor import is_shield

    return any((parsed := parse_entry(str(entry))) and is_shield(parsed[0]) for entry in pack)


LIGHT = frozenset(
    {
        "dagger",
        "club",
        "handaxe",
        "light hammer",
        "sickle",
        "shortsword",
        "scimitar",
        "hand crossbow",
    }
)


def offhand_weapon(character: Character) -> tuple[str, str] | None:
    """A second light weapon for the off hand, when the main one is light too. A Dual Wielder's can
    be any one-handed melee weapon."""
    from dndllm26.game.feats import has_feat

    main, _dice = main_weapon(character)
    if main == MIND_BLADE:
        return MIND_BLADE, "1d4"
    second = LIGHT
    master = has_feat(character, "dual_wielder")
    if master:
        second = frozenset(WEAPON_DICE) - RANGED - TWO_HANDED_NAMES
    if main not in LIGHT:
        return None
    from dndllm26.game.masteries import weapon_mastery

    mastery = weapon_mastery(character)
    if mastery and mastery[1] == "nick" and not master:
        return None  # Nick already makes the off-hand swing part of the attack
    seen_main = False
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(entry)
        if not parsed:
            continue
        name = base_name(parsed[0])
        if name not in second:
            continue
        if name == main and not seen_main:
            seen_main = True
            if parsed[1] < 2:
                continue
        return name, WEAPON_DICE[name]
    return None


def offhand_formula(character: Character) -> str:
    """The off-hand weapon's dice: no ability bonus, though a penalty still counts. A second
    psychic blade is an attack of its own, with the bonus."""
    weapon = offhand_weapon(character)
    dice = weapon[1] if weapon else BARE_HANDS
    modifier = score_modifier(character, weapon_ability(character, weapon[0] if weapon else ""))
    from dndllm26.game.fighting_styles import knows_style

    if modifier < 0 or (
        modifier
        and (
            (weapon and weapon[0] == MIND_BLADE)
            or knows_style(character.resources_json, "two_weapon_fighting")
        )
    ):
        return f"{dice}{modifier:+d}"
    return dice


def is_ranged(character: Character) -> bool:
    """True when the weapon the hero fights with shoots or is thrown from afar."""
    return main_weapon(character)[0] in RANGED


def martial_arts_die(level: int) -> str:
    return "1d12" if level >= 17 else "1d10" if level >= 11 else "1d8" if level >= 5 else "1d6"


def _average(dice: str) -> float:
    count, sides = (int(part) for part in dice.split("d"))
    return count * (sides + 1) / 2


THROWN = frozenset({"dagger", "dart", "handaxe", "javelin", "light hammer", "spear", "trident"})
FINESSE = frozenset({"dagger", "dart", "rapier", "scimitar", "shortsword", "whip", MIND_BLADE})
MONK_WEAPONS = frozenset(
    {"club", "dagger", "handaxe", "javelin", "light hammer", "mace", "quarterstaff", "sickle",
     "spear", "dart", "sling", "shortsword"}
)  # fmt: skip


SIMPLE = frozenset(
    {"club", "dagger", "greatclub", "handaxe", "javelin", "light hammer", "mace", "quarterstaff",
     "sickle", "spear", "dart", "light crossbow", "shortbow", "sling"}
)  # fmt: skip
FULLY_TRAINED = frozenset({"Fighter", "Paladin", "Barbarian", "Ranger"})


def proficient(character: Character) -> bool:
    """Trained with the main weapon (2024): warriors with all; rogues with simple weapons and
    martial ones that are finesse or light; monks with simple and light martial weapons."""
    return proficient_with(character, main_weapon(character)[0])


def untrained_weapons(character: Character) -> list[str]:
    """Weapons in the pack this hero would swing without their proficiency bonus."""
    names = []
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(entry)
        if parsed:
            name = base_name(parsed[0])
            if name in WEAPON_DICE and not proficient_with(character, name) and name not in names:
                names.append(name)
    return names


def _all_weapons(character: Character) -> bool:
    from dndllm26.game.feats import has_feat

    return has_feat(character, "martial_weapon_training")


def proficient_with(character: Character, name: str) -> bool:
    klass = character.character_class
    if not name or name in SIMPLE or klass in FULLY_TRAINED or _all_weapons(character):
        return True
    if klass == "Rogue":
        return name in FINESSE or name in LIGHT or name == "hand crossbow"
    if klass == "Monk":
        return name in LIGHT
    from dndllm26.game.subclasses import subclass_of

    # Other casters know simple weapons; some of them learn the rest.
    from dndllm26.game.path_choices import picks

    # Each choice is asked by name: Weapon Master's own list of weapons asks this very question.
    return subclass_of(character.resources_json) in {"war", "valor"} or any(
        order in picks(character, choice)
        for choice, order in (
            ("divine_order", "protector"),
            ("primal_order", "warden"),
            ("invocations", "pact_of_the_blade"),
        )
    )


def weapon_ability(character: Character, weapon: str | None = None) -> str:
    """Strength or Dexterity, as the weapon decides: bows use Dexterity, finesse weapons (and a
    monk's weapons and fists) the better of the two, other melee weapons Strength."""
    name = main_weapon(character)[0] if weapon is None else weapon
    better = (
        "dexterity" if score(character, "dexterity") > score(character, "strength") else "strength"
    )
    if name in RANGED and name not in FINESSE:
        return "dexterity"
    if name and character.character_class == "Warlock" and pact_blade(character):
        return "charisma"
    if name in FINESSE or (
        character.character_class == "Monk" and (not name or name in MONK_WEAPONS)
    ):
        return better
    return "strength"


def pact_blade(character: Character) -> bool:
    from dndllm26.game.path_choices import picked

    return picked(character, "pact_of_the_blade")


def hero_damage(character: Character, bonus: int = 0) -> str:
    """'1d8+3': weapon dice plus attack ability (and any magic or style bonus)."""
    _name, dice = main_weapon(character)
    if character.character_class == "Monk":
        art = martial_arts_die(character.level)
        if _average(art) > _average(dice):
            dice = art
    modifier = score_modifier(character, weapon_ability(character))
    total = max(0, modifier) + bonus
    return f"{dice}+{total}" if total > 0 else dice


def wield(session: Session, campaign_id: int, character_id: int, item: str) -> Character:
    """Fight with this weapon from now on: move it to the front of the pack."""
    from dndllm26.game.combat import active_encounter

    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise NotFoundError("That hero is not in this party.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Change weapons between fights.")
    pack = list(json.loads(character.inventory_json or "[]"))
    wanted = item.casefold().strip()
    if can_make_blades(character):
        sheet = json.loads(character.resources_json or "{}")
        sheet[BLADE] = wanted == MIND_BLADE
        character.resources_json = json.dumps(sheet)
        if wanted == MIND_BLADE:
            session.add(character)
            session.commit()
            return character
    index = next(
        (
            position
            for position, entry in enumerate(pack)
            if (parsed := parse_entry(entry)) and parsed[0] == wanted
        ),
        None,
    )
    if index is None:
        raise ValidationError(f"{character.name} isn't carrying that.")
    if base_name(wanted) not in WEAPON_DICE:
        raise ValidationError("That isn't a weapon.")
    pack.insert(0, pack.pop(index))
    character.inventory_json = json.dumps(pack)
    session.add(character)
    session.commit()
    return character
